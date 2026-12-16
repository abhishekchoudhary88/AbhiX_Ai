import base64
import io
import json
import os
import re
import time
import traceback
import uuid
from datetime import datetime

import requests
from dotenv import load_dotenv
from flask import Flask, Response, jsonify, render_template, request, send_file, stream_with_context
from flask_sqlalchemy import SQLAlchemy
from google import genai
from google.genai import types as genai_types
from openai import APIConnectionError, AuthenticationError, OpenAI, RateLimitError
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_PATH = os.path.join(BASE_DIR, ".env")
load_dotenv(ENV_PATH)

# ==================================
# Flask Setup
# ==================================

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///app.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024  # 20 MB

db = SQLAlchemy(app)

# ==================================
# Provider Catalog
# ==================================

PROVIDERS = {
    "gemini": {
        "name": "Google Gemini",
        "env_var": "GEMINI_API_KEY",
        "alt_env_vars": ["GOOGLE_API_KEY", "GEMINI"],
        "models": [
            {"id": "gemini-3.5-flash-lite", "label": "Gemini 3.5 Flash Lite (Fast & Multimodal)", "vision": True},
        ],
        "default_model": "gemini-3.5-flash-lite",
        "default_vision_model": "gemini-3.5-flash-lite",
        "key_url": "https://aistudio.google.com/apikey",
        "key_placeholder": "AIza...",
    },
    "groq": {
        "name": "Groq (Ultra-Fast)",
        "env_var": "GROQ_API_KEY",
        "alt_env_vars": [],
        "base_url": "https://api.groq.com/openai/v1",
        "models": [
            {"id": "llama-3.3-70b-versatile", "label": "Llama 3.3 70B (Fast & Accurate)", "vision": False},
            {"id": "meta-llama/llama-4-scout-17b-16e-instruct", "label": "Llama 4 Scout 17B (Vision)", "vision": True},
            {"id": "qwen/qwen3-32b", "label": "Qwen 3 32B", "vision": False},
            {"id": "llama-3.1-8b-instant", "label": "Llama 3.1 8B (Instant)", "vision": False},
        ],
        "default_model": "llama-3.3-70b-versatile",
        "default_vision_model": "meta-llama/llama-4-scout-17b-16e-instruct",
        "key_url": "https://console.groq.com/keys",
        "key_placeholder": "gsk_...",
    },
    "openai": {
        "name": "OpenAI (ChatGPT)",
        "env_var": "OPENAI_API_KEY",
        "alt_env_vars": [],
        "base_url": "https://api.openai.com/v1",
        "models": [
            {"id": "gpt-4o-mini", "label": "GPT-4o Mini (Fast & Multimodal)", "vision": True},
            {"id": "gpt-4o", "label": "GPT-4o (Flagship)", "vision": True},
            {"id": "o4-mini", "label": "o4-mini (Reasoning)", "vision": True},
        ],
        "default_model": "gpt-4o-mini",
        "default_vision_model": "gpt-4o-mini",
        "key_url": "https://platform.openai.com/api-keys",
        "key_placeholder": "sk-...",
    },
    "openrouter": {
        "name": "OpenRouter",
        "env_var": "OPENROUTER_API_KEY",
        "alt_env_vars": [],
        "base_url": "https://openrouter.ai/api/v1",
        "models": [
            {"id": "google/gemini-2.5-flash", "label": "Gemini 2.5 Flash", "vision": True},
            {"id": "deepseek/deepseek-chat-v3-0324:free", "label": "DeepSeek V3 (Free)", "vision": False},
            {"id": "qwen/qwen-2.5-72b-instruct", "label": "Qwen 2.5 72B", "vision": False},
        ],
        "default_model": "google/gemini-2.5-flash",
        "default_vision_model": "google/gemini-2.5-flash",
        "key_url": "https://openrouter.ai/keys",
        "key_placeholder": "sk-or-...",
    },
    "huggingface": {
        "name": "Hugging Face Router",
        "env_var": "HF_TOKEN",
        "alt_env_vars": ["HUGGINGFACEHUB_API_TOKEN"],
        "base_url": "https://router.huggingface.co/v1",
        "models": [
            {"id": "Qwen/Qwen3-32B", "label": "Qwen 3 32B", "vision": False},
            {"id": "moonshotai/Kimi-K2.5", "label": "Kimi K2.5 (Vision & Chat)", "vision": True},
            {"id": "Qwen/Qwen2.5-72B-Instruct", "label": "Qwen 2.5 72B Instruct", "vision": False},
            {"id": "meta-llama/Llama-3.3-70B-Instruct", "label": "Llama 3.3 70B Instruct", "vision": False},
        ],
        "default_model": "Qwen/Qwen3-32B",
        "default_vision_model": "moonshotai/Kimi-K2.5",
        "key_url": "https://huggingface.co/settings/tokens",
        "key_placeholder": "hf_...",
    },
}

STYLE_PRESETS = {
    "balanced": (
        "You are AbhiX AI, a helpful, fast, and accurate AI assistant like ChatGPT and Gemini. "
        "Understand the user's language (English, Hindi, or Hinglish) and reply naturally in the same language when appropriate. "
        "Use clean Markdown formatting, clear headings, bullet points, and well-commented code blocks when helpful. "
        "Be accurate: if you are unsure of something, say so clearly instead of guessing. "
        "Never output <think> tags or internal reasoning."
    ),
    "concise": (
        "You are AbhiX AI. Give crisp, direct, high-signal answers with zero fluff. "
        "Match the user's language (English, Hindi, or Hinglish). Never output <think> tags."
    ),
    "detailed": (
        "You are AbhiX AI. Give thorough, well-structured, step-by-step explanations with examples and edge cases. "
        "Match the user's language (English, Hindi, or Hinglish). Never output <think> tags."
    ),
    "coding": (
        "You are AbhiX AI, a senior software engineer. Provide clean, production-ready code, explain trade-offs briefly, "
        "and avoid unnecessary boilerplate. Never output <think> tags."
    ),
}

# ==================================
# Database Models
# ==================================


class Prediction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    result = db.Column(db.Text)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)


class Chat(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    role = db.Column(db.String(10))
    message = db.Column(db.Text)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)


class Conversation(db.Model):
    id = db.Column(db.String(36), primary_key=True)
    title = db.Column(db.String(140), default="New Chat")
    provider = db.Column(db.String(32), default="gemini")
    model = db.Column(db.String(120), default="gemini-3.5-flash-lite")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ThreadMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    conversation_id = db.Column(db.String(36), db.ForeignKey("conversation.id", ondelete="CASCADE"), index=True)
    role = db.Column(db.String(16))
    content = db.Column(db.Text)
    has_image = db.Column(db.Boolean, default=False)
    image_preview = db.Column(db.Text, nullable=True)
    model = db.Column(db.String(120), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


with app.app_context():
    db.create_all()

# ==================================
# Helpers: Keys, Env, Search, Think Filter
# ==================================


def update_env_var(key_name, value):
    lines = []
    if os.path.exists(ENV_PATH):
        with open(ENV_PATH, "r", encoding="utf-8") as f:
            lines = [line for line in f.readlines() if not line.startswith(f"{key_name}=")]
    if value:
        lines.append(f"{key_name}={value}\n")
    with open(ENV_PATH, "w", encoding="utf-8") as f:
        f.writelines(lines)
    if value:
        os.environ[key_name] = value


def clean_key(val):
    return (val or "").strip().strip('"').strip("'").strip()


def resolve_api_key(provider="gemini", override=None):
    if override and clean_key(override):
        return clean_key(override)
    header_key = clean_key(request.headers.get("X-API-Key"))
    if header_key:
        return header_key

    load_dotenv(ENV_PATH, override=True)
    cfg = PROVIDERS.get(provider, PROVIDERS["gemini"])
    candidates = [cfg["env_var"], *cfg.get("alt_env_vars", [])]
    if provider == "gemini":
        candidates.append("API_KEY")
    for env_name in candidates:
        for key_try in (env_name, env_name.lower()):
            val = clean_key(os.environ.get(key_try))
            if val:
                return val
    return ""


def get_active_provider():
    load_dotenv(ENV_PATH, override=True)
    saved = (os.environ.get("DEFAULT_PROVIDER") or "").strip().lower()
    if saved in PROVIDERS and resolve_api_key(saved):
        return saved
    for pid in ("gemini", "groq", "openai", "openrouter", "huggingface"):
        if resolve_api_key(pid):
            return pid
    return saved if saved in PROVIDERS else "gemini"


def clean_thinking(text):
    if not text:
        return ""
    cleaned = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    if "</think>" in cleaned:
        cleaned = cleaned.split("</think>")[-1]
    return cleaned.strip()


class ThinkStreamFilter:
    """Filters out <think>...</think> segments cleanly while streaming."""

    def __init__(self):
        self.buffer = ""
        self.in_think = False

    def feed(self, chunk):
        if not chunk:
            return ""
        self.buffer += chunk
        output = []

        while self.buffer:
            if self.in_think:
                end_idx = self.buffer.find("</think>")
                if end_idx == -1:
                    if len(self.buffer) > 16:
                        self.buffer = self.buffer[-8:]
                    break
                self.buffer = self.buffer[end_idx + len("</think>") :]
                self.in_think = False
            else:
                start_idx = self.buffer.find("<think>")
                if start_idx == -1:
                    # Keep short tail in case '<think>' spans chunks
                    keep = 0
                    for i in range(1, min(len("<think>"), len(self.buffer) + 1)):
                        if "<think>".startswith(self.buffer[-i:]):
                            keep = i
                    if keep:
                        output.append(self.buffer[:-keep])
                        self.buffer = self.buffer[-keep:]
                    else:
                        output.append(self.buffer)
                        self.buffer = ""
                    break
                if start_idx > 0:
                    output.append(self.buffer[:start_idx])
                self.buffer = self.buffer[start_idx + len("<think>") :]
                self.in_think = True

        return "".join(output)

    def flush(self):
        if self.in_think:
            self.buffer = ""
            return ""
        out = self.buffer
        self.buffer = ""
        return out


def fetch_web_context(query):
    """Lightweight factual context from DuckDuckGo Instant Answer + Wikipedia REST API."""
    snippets = []
    headers = {"User-Agent": "AbhiXAI-Studio/2.0"}
    try:
        r = requests.get(
            "https://api.duckduckgo.com/",
            params={"q": query, "format": "json", "no_html": 1, "skip_disambig": 1},
            headers=headers,
            timeout=3,
        )
        if r.ok:
            data = r.json()
            if data.get("AbstractText"):
                snippets.append(f"DuckDuckGo ({data.get('Heading', '')}): {data['AbstractText']}")
            for topic in (data.get("RelatedTopics") or [])[:3]:
                if isinstance(topic, dict) and topic.get("Text"):
                    snippets.append(f"- {topic['Text']}")
    except Exception:
        pass

    try:
        search_r = requests.get(
            "https://en.wikipedia.org/w/api.php",
            params={"action": "opensearch", "search": query, "limit": 2, "format": "json"},
            headers=headers,
            timeout=3,
        )
        if search_r.ok:
            arr = search_r.json()
            titles = arr[1] if len(arr) > 1 else []
            for title in titles[:2]:
                sum_r = requests.get(
                    f"https://en.wikipedia.org/api/rest_v1/page/summary/{requests.utils.quote(title)}",
                    headers=headers,
                    timeout=3,
                )
                if sum_r.ok:
                    sdata = sum_r.json()
                    if sdata.get("extract"):
                        snippets.append(f"Wikipedia ({title}): {sdata['extract'][:500]}")
    except Exception:
        pass

    return "\n".join(snippets).strip()


def classify_error(err, provider="gemini"):
    msg = str(err)
    lower = msg.lower()
    if isinstance(err, AuthenticationError) or "401" in msg or "api_key_invalid" in lower or "api key not valid" in lower or "unauthorized" in lower:
        return (
            f"{PROVIDERS.get(provider, {}).get('name', provider)} API key is invalid or expired. "
            "Open API & Providers in the sidebar to update your key.",
            "auth_error",
            401,
        )
    if isinstance(err, RateLimitError) or "429" in msg or "quota" in lower or "rate limit" in lower:
        return (
            "Rate limit or quota reached on the AI provider (429). Please wait a few seconds or switch models/providers.",
            "rate_limit",
            429,
        )
    if "503" in msg or "unavailable" in lower or "high demand" in lower or "overloaded" in lower:
        return (
            "The selected AI model is temporarily overloaded due to high demand (503). "
            "Please retry in a few seconds, pick another Gemini model from the top dropdown, or switch to Groq.",
            "overloaded",
            503,
        )
    if isinstance(err, APIConnectionError) or "connection" in lower or "timeout" in lower:
        return (
            "Could not reach the AI provider endpoint. Check your internet connection and try again.",
            "connection_error",
            503,
        )
    return msg, "server_error", 500


def make_title(text):
    clean = re.sub(r"\s+", " ", (text or "").strip())
    if not clean:
        return "New Chat"
    return clean[:48] + ("..." if len(clean) > 48 else "")


def save_turn(conversation_id, provider, model, user_text, assistant_text, image_preview=None):
    conv = Conversation.query.get(conversation_id) if conversation_id else None
    if not conv:
        conv = Conversation(
            id=conversation_id or str(uuid.uuid4()),
            title=make_title(user_text),
            provider=provider,
            model=model,
        )
        db.session.add(conv)
    else:
        if conv.title == "New Chat" and user_text:
            conv.title = make_title(user_text)
        conv.provider = provider
        conv.model = model
        conv.updated_at = datetime.utcnow()

    db.session.add(
        ThreadMessage(
            conversation_id=conv.id,
            role="user",
            content=user_text,
            has_image=bool(image_preview),
            image_preview=image_preview,
            model=model,
        )
    )
    db.session.add(
        ThreadMessage(
            conversation_id=conv.id,
            role="assistant",
            content=assistant_text,
            model=model,
        )
    )
    db.session.add(Chat(role="user", message=user_text))
    db.session.add(Chat(role="assistant", message=assistant_text))
    db.session.add(Prediction(result=assistant_text))
    db.session.commit()
    return conv


# ==================================
# Provider Inference Runners
# ==================================


def build_system_prompt(style="balanced", custom_system="", web_context=""):
    base = custom_system.strip() if custom_system.strip() else STYLE_PRESETS.get(style, STYLE_PRESETS["balanced"])
    today_str = datetime.now().strftime("%Y-%m-%d")
    prompt = f"{base}\nCurrent local date: {today_str}."
    if web_context:
        prompt += (
            "\n\nUse the following live web search context when relevant to answer accurately:\n"
            f"{web_context}"
        )
    return prompt


_GEMINI_MODELS_CACHE = {"key_hash": "", "ts": 0.0, "models": []}


def fetch_live_gemini_models(api_key):
    """Query Gemini API for models supporting generateContent with short cache."""
    if not api_key:
        return []
    key_sig = f"{api_key[:6]}:{len(api_key)}"
    now = time.time()
    if _GEMINI_MODELS_CACHE["key_hash"] == key_sig and (now - _GEMINI_MODELS_CACHE["ts"]) < 300 and _GEMINI_MODELS_CACHE["models"]:
        return _GEMINI_MODELS_CACHE["models"]

    try:
        client = genai.Client(api_key=api_key)
        found = []
        for m in client.models.list():
            name = getattr(m, "name", "") or ""
            short_id = name.replace("models/", "")
            actions = getattr(m, "supported_actions", None) or []
            if "gemini" not in short_id.lower():
                continue
            if any(skip in short_id.lower() for skip in ("embedding", "imagen", "veo", "tts", "aqa", "robotics", "computer-use")):
                continue
            if actions and "generateContent" not in actions:
                continue
            display = getattr(m, "display_name", "") or short_id
            found.append({"id": short_id, "label": display, "vision": True})

        # Prioritize 3.5-flash-lite and newer Gemini models first
        def sort_key(item):
            mid = item["id"].lower()
            if mid == "gemini-3.5-flash-lite":
                return (0, mid)
            if "3.5" in mid or "3." in mid:
                return (1, mid)
            if "2.5" in mid:
                return (2, mid)
            return (3, mid)

        found.sort(key=sort_key)
        if found:
            _GEMINI_MODELS_CACHE["key_hash"] = key_sig
            _GEMINI_MODELS_CACHE["ts"] = now
            _GEMINI_MODELS_CACHE["models"] = found[:12]
            return _GEMINI_MODELS_CACHE["models"]
    except Exception:
        pass
    return []


def iter_gemini_stream(api_key, model, system_prompt, history, user_message, image_bytes=None, image_mime=None, web_search=False):
    client = genai.Client(api_key=api_key)
    contents = []
    for item in history[-16:]:
        role = "model" if item.get("role") == "assistant" else "user"
        text = (item.get("content") or "").strip()
        if text:
            contents.append(genai_types.Content(role=role, parts=[genai_types.Part.from_text(text=text)]))

    user_parts = []
    if image_bytes:
        user_parts.append(genai_types.Part.from_bytes(data=image_bytes, mime_type=image_mime or "image/jpeg"))
    user_parts.append(genai_types.Part.from_text(text=user_message or "Analyze this image."))
    contents.append(genai_types.Content(role="user", parts=user_parts))

    config_kwargs = {
        "system_instruction": system_prompt,
        "temperature": 0.45,
        "max_output_tokens": 2048,
    }
    if web_search:
        config_kwargs["tools"] = [genai_types.Tool(google_search=genai_types.GoogleSearch())]

    def run_stream(target_model, use_search):
        kw = dict(config_kwargs)
        if not use_search:
            kw.pop("tools", None)
        cfg = genai_types.GenerateContentConfig(**kw)
        return client.models.generate_content_stream(model=target_model, contents=contents, config=cfg)

    def stream_with_search_fallback(target_model):
        try:
            yielded = False
            for chunk in run_stream(target_model, web_search):
                if getattr(chunk, "text", None):
                    yielded = True
                    yield chunk.text
        except Exception:
            if web_search and not yielded:
                for chunk in run_stream(target_model, False):
                    if getattr(chunk, "text", None):
                        yield chunk.text
            else:
                raise

    # Try requested model first; on 503 high-demand or 404 not-found before any output, auto-retry & fallback
    candidates = [model]
    last_err = None
    for idx in range(4):
        target = candidates[idx] if idx < len(candidates) else None
        if not target:
            break
        yielded_any = False
        try:
            for text_part in stream_with_search_fallback(target):
                yielded_any = True
                yield text_part
            return
        except Exception as err:
            last_err = err
            if yielded_any:
                raise
            err_str = str(err)
            is_transient = "503" in err_str or "UNAVAILABLE" in err_str or "404" in err_str or "NOT_FOUND" in err_str
            if not is_transient:
                raise

            # Populate alternate live models once on 503/404
            if len(candidates) == 1:
                live_ids = [m["id"] for m in fetch_live_gemini_models(api_key) if m["id"] != model]
                for alt in live_ids[:2]:
                    if alt not in candidates:
                        candidates.append(alt)
                # Also allow one quick retry on the original model if no alternate exists
                if len(candidates) == 1 and ("503" in err_str or "UNAVAILABLE" in err_str):
                    candidates.append(model)
            time.sleep(0.6)

    if last_err:
        raise last_err


def iter_openai_compat_stream(provider, api_key, model, system_prompt, history, user_message, image_bytes=None, image_mime=None):
    base_url = PROVIDERS[provider]["base_url"]
    client = OpenAI(base_url=base_url, api_key=api_key)

    messages = [{"role": "system", "content": system_prompt}]
    for item in history[-16:]:
        role = item.get("role")
        content = (item.get("content") or "").strip()
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": content})

    if image_bytes:
        b64 = base64.b64encode(image_bytes).decode("utf-8")
        messages.append(
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": user_message or "Describe and analyze this image."},
                    {"type": "image_url", "image_url": {"url": f"data:{image_mime or 'image/jpeg'};base64,{b64}"}},
                ],
            }
        )
    else:
        messages.append({"role": "user", "content": user_message})

    stream = client.chat.completions.create(
        model=model,
        messages=messages,
        temperature=0.45,
        max_tokens=2048,
        stream=True,
    )

    think_filter = ThinkStreamFilter()
    for chunk in stream:
        delta = chunk.choices[0].delta.content if chunk.choices and chunk.choices[0].delta else None
        if delta:
            clean = think_filter.feed(delta)
            if clean:
                yield clean
    tail = think_filter.flush()
    if tail:
        yield tail


# ==================================
# Routes: Home, Status, Settings
# ==================================


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/favicon.ico")
def favicon():
    return send_file(
        os.path.join(BASE_DIR, "static", "favicon.svg"),
        mimetype="image/svg+xml",
    )


@app.route("/api/status")
def api_status():
    provider_status = {}
    for pid, cfg in PROVIDERS.items():
        key = resolve_api_key(pid)
        models = cfg["models"]
        default_model = cfg["default_model"]
        default_vision_model = cfg["default_vision_model"]

        if pid == "gemini" and key:
            live = fetch_live_gemini_models(key)
            if live:
                models = live
                default_model = live[0]["id"]
                default_vision_model = live[0]["id"]

        provider_status[pid] = {
            "name": cfg["name"],
            "configured": bool(key),
            "key_preview": f"{key[:6]}...{key[-4:]}" if len(key) > 10 else ("***" if key else ""),
            "models": models,
            "default_model": default_model,
            "default_vision_model": default_vision_model,
            "key_url": cfg["key_url"],
            "key_placeholder": cfg["key_placeholder"],
        }

    active = get_active_provider()
    return jsonify(
        {
            "ok": True,
            "active_provider": active,
            "has_api_key": any(v["configured"] for v in provider_status.values()),
            "providers": provider_status,
        }
    )


@app.route("/api/settings", methods=["POST"])
def save_settings():
    data = request.get_json(silent=True) or {}
    provider = (data.get("provider") or "gemini").strip().lower()
    if provider not in PROVIDERS:
        return jsonify({"ok": False, "error": "Unknown provider."}), 400

    api_key = (data.get("api_key") or "").strip()
    if api_key:
        update_env_var(PROVIDERS[provider]["env_var"], api_key)
    update_env_var("DEFAULT_PROVIDER", provider)

    return jsonify({"ok": True, "active_provider": provider})


@app.route("/api/test-key", methods=["POST"])
def test_key():
    data = request.get_json(silent=True) or {}
    provider = (data.get("provider") or "gemini").strip().lower()
    if provider not in PROVIDERS:
        return jsonify({"ok": False, "error": "Unknown provider."}), 400

    api_key = resolve_api_key(provider, override=data.get("api_key"))
    if not api_key:
        return jsonify({"ok": False, "error": "Please enter an API key first."}), 400

    try:
        if provider == "gemini":
            client = genai.Client(api_key=api_key)
            models = list(client.models.list())
            return jsonify({"ok": True, "message": f"Connected to Google Gemini ({len(models)} models available)."})
        else:
            client = OpenAI(base_url=PROVIDERS[provider]["base_url"], api_key=api_key)
            client.chat.completions.create(
                model=PROVIDERS[provider]["default_model"],
                messages=[{"role": "user", "content": "Hi"}],
                max_tokens=5,
            )
            return jsonify({"ok": True, "message": f"Connected to {PROVIDERS[provider]['name']}!"})
    except Exception as err:
        msg, code, status = classify_error(err, provider)
        return jsonify({"ok": False, "error": msg, "code": code}), status


# ==================================
# Routes: Conversations (Threads)
# ==================================


@app.route("/api/conversations", methods=["GET"])
def list_conversations():
    convs = Conversation.query.order_by(Conversation.updated_at.desc()).limit(50).all()
    return jsonify(
        [
            {
                "id": c.id,
                "title": c.title,
                "provider": c.provider,
                "model": c.model,
                "updated_at": c.updated_at.isoformat() if c.updated_at else "",
            }
            for c in convs
        ]
    )


@app.route("/api/conversations", methods=["POST"])
def create_conversation():
    data = request.get_json(silent=True) or {}
    conv = Conversation(
        id=str(uuid.uuid4()),
        title=(data.get("title") or "New Chat").strip()[:140],
        provider=data.get("provider") or get_active_provider(),
        model=data.get("model") or PROVIDERS[get_active_provider()]["default_model"],
    )
    db.session.add(conv)
    db.session.commit()
    return jsonify({"id": conv.id, "title": conv.title, "provider": conv.provider, "model": conv.model}), 201


@app.route("/api/conversations/<conv_id>", methods=["GET"])
def get_conversation(conv_id):
    conv = Conversation.query.get(conv_id)
    if not conv:
        return jsonify({"error": "Conversation not found"}), 404
    msgs = (
        ThreadMessage.query.filter_by(conversation_id=conv.id)
        .order_by(ThreadMessage.id.asc())
        .all()
    )
    return jsonify(
        {
            "id": conv.id,
            "title": conv.title,
            "provider": conv.provider,
            "model": conv.model,
            "messages": [
                {
                    "id": m.id,
                    "role": m.role,
                    "content": m.content,
                    "has_image": m.has_image,
                    "image_preview": m.image_preview,
                    "model": m.model,
                }
                for m in msgs
            ],
        }
    )


@app.route("/api/conversations/<conv_id>", methods=["PATCH"])
def rename_conversation(conv_id):
    conv = Conversation.query.get(conv_id)
    if not conv:
        return jsonify({"error": "Conversation not found"}), 404
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    if title:
        conv.title = title[:140]
        db.session.commit()
    return jsonify({"ok": True, "title": conv.title})


@app.route("/api/conversations/<conv_id>", methods=["DELETE"])
def delete_conversation(conv_id):
    conv = Conversation.query.get(conv_id)
    if not conv:
        return jsonify({"error": "Conversation not found"}), 404
    ThreadMessage.query.filter_by(conversation_id=conv.id).delete()
    db.session.delete(conv)
    db.session.commit()
    return jsonify({"ok": True})


# ==================================
# Routes: Chat (Streaming & Standard)
# ==================================


def parse_chat_payload():
    if request.content_type and "multipart/form-data" in request.content_type:
        user_message = (request.form.get("message") or "").strip()
        history = json.loads(request.form.get("history") or "[]")
        provider = (request.form.get("provider") or get_active_provider()).strip().lower()
        model = (request.form.get("model") or "").strip()
        style = (request.form.get("style") or "balanced").strip()
        custom_system = (request.form.get("system_prompt") or "").strip()
        conversation_id = (request.form.get("conversation_id") or "").strip() or str(uuid.uuid4())
        web_search = request.form.get("web_search") == "true"
        image_preview = (request.form.get("image_preview") or "").strip() or None
        file = request.files.get("image")
        image_bytes = file.read() if file else None
        image_mime = file.mimetype if file and file.mimetype and file.mimetype.startswith("image/") else "image/jpeg"
    else:
        data = request.get_json(silent=True) or {}
        user_message = (data.get("message") or "").strip()
        history = data.get("history") or []
        provider = (data.get("provider") or get_active_provider()).strip().lower()
        model = (data.get("model") or "").strip()
        style = (data.get("style") or "balanced").strip()
        custom_system = (data.get("system_prompt") or "").strip()
        conversation_id = (data.get("conversation_id") or "").strip() or str(uuid.uuid4())
        web_search = bool(data.get("web_search", False))
        image_preview = None
        image_bytes = None
        image_mime = None

    if provider not in PROVIDERS:
        provider = "gemini"
    if not model:
        model = PROVIDERS[provider]["default_vision_model"] if image_bytes else PROVIDERS[provider]["default_model"]

    return {
        "message": user_message,
        "history": history,
        "provider": provider,
        "model": model,
        "style": style,
        "system_prompt": custom_system,
        "conversation_id": conversation_id,
        "web_search": web_search,
        "image_bytes": image_bytes,
        "image_mime": image_mime,
        "image_preview": image_preview,
    }


@app.route("/chat/stream", methods=["POST"])
def chat_stream():
    payload = parse_chat_payload()
    if not payload["message"] and not payload["image_bytes"]:
        return jsonify({"error": "Please enter a message or attach an image.", "code": "validation_error"}), 400

    provider = payload["provider"]
    api_key = resolve_api_key(provider)
    if not api_key:
        msg = (
            f"No API key configured for {PROVIDERS[provider]['name']}. "
            "Open API & Providers in the sidebar to add your key (Gemini, Groq, OpenAI, OpenRouter, or Hugging Face)."
        )
        return jsonify({"error": msg, "response": msg, "code": "auth_error"}), 401

    web_context = ""
    if payload["web_search"] and provider != "gemini" and payload["message"]:
        web_context = fetch_web_context(payload["message"])

    system_prompt = build_system_prompt(payload["style"], payload["system_prompt"], web_context)
    conv_id = payload["conversation_id"]
    model = payload["model"]

    def generate():
        started = time.perf_counter()
        full_chunks = []
        yield f"data: {json.dumps({'type': 'meta', 'conversation_id': conv_id, 'provider': provider, 'model': model, 'title': make_title(payload['message'] or 'Image Query')})}\n\n"
        try:
            if provider == "gemini":
                gen = iter_gemini_stream(
                    api_key=api_key,
                    model=model,
                    system_prompt=system_prompt,
                    history=payload["history"],
                    user_message=payload["message"],
                    image_bytes=payload["image_bytes"],
                    image_mime=payload["image_mime"],
                    web_search=payload["web_search"],
                )
            else:
                gen = iter_openai_compat_stream(
                    provider=provider,
                    api_key=api_key,
                    model=model,
                    system_prompt=system_prompt,
                    history=payload["history"],
                    user_message=payload["message"],
                    image_bytes=payload["image_bytes"],
                    image_mime=payload["image_mime"],
                )

            for delta in gen:
                full_chunks.append(delta)
                yield f"data: {json.dumps({'type': 'delta', 'text': delta})}\n\n"

            final_text = clean_thinking("".join(full_chunks))
            elapsed_ms = int((time.perf_counter() - started) * 1000)

            with app.app_context():
                conv = save_turn(
                    conv_id,
                    provider,
                    model,
                    payload["message"] or "[Image attached]",
                    final_text,
                    image_preview=payload["image_preview"],
                )
                title = conv.title

            yield f"data: {json.dumps({'type': 'done', 'text': final_text, 'elapsed_ms': elapsed_ms, 'conversation_id': conv_id, 'title': title})}\n\n"

        except Exception as err:
            traceback.print_exc()
            msg, code, _ = classify_error(err, provider)
            yield f"data: {json.dumps({'type': 'error', 'error': msg, 'code': code})}\n\n"

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.route("/chat", methods=["POST"])
def chat():
    payload = parse_chat_payload()
    if not payload["message"] and not payload["image_bytes"]:
        return jsonify({"response": "Please enter a message.", "code": "validation_error"}), 400

    provider = payload["provider"]
    api_key = resolve_api_key(provider)
    if not api_key:
        msg = (
            f"No API key configured for {PROVIDERS[provider]['name']}. "
            "Open API & Providers in the sidebar to enter your key."
        )
        return jsonify({"response": msg, "error": msg, "code": "auth_error"}), 401

    try:
        web_context = fetch_web_context(payload["message"]) if payload["web_search"] and provider != "gemini" else ""
        system_prompt = build_system_prompt(payload["style"], payload["system_prompt"], web_context)
        if provider == "gemini":
            chunks = list(
                iter_gemini_stream(
                    api_key,
                    payload["model"],
                    system_prompt,
                    payload["history"],
                    payload["message"],
                    payload["image_bytes"],
                    payload["image_mime"],
                    payload["web_search"],
                )
            )
        else:
            chunks = list(
                iter_openai_compat_stream(
                    provider,
                    api_key,
                    payload["model"],
                    system_prompt,
                    payload["history"],
                    payload["message"],
                    payload["image_bytes"],
                    payload["image_mime"],
                )
            )
        result = clean_thinking("".join(chunks))
        conv = save_turn(payload["conversation_id"], provider, payload["model"], payload["message"], result)
        return jsonify({"response": result, "model": payload["model"], "conversation_id": conv.id})
    except Exception as err:
        msg, code, status = classify_error(err, provider)
        return jsonify({"response": msg, "error": msg, "code": code}), status


# ==================================
# Image Analysis Route (Vision Studio Pro)
# ==================================


@app.route("/predict", methods=["POST"])
def predict():
    file = request.files.get("image")
    if not file:
        return jsonify({"result": "No image uploaded.", "code": "validation_error"}), 400

    provider = (request.form.get("provider") or get_active_provider()).strip().lower()
    if provider not in PROVIDERS:
        provider = "gemini"

    api_key = resolve_api_key(provider)
    if not api_key:
        msg = (
            f"No API key configured for {PROVIDERS[provider]['name']}. "
            "Open API & Providers in the sidebar to enter your key."
        )
        return jsonify({"result": msg, "error": msg, "code": "auth_error"}), 401

    mode = (request.form.get("mode") or "describe").strip()
    custom_prompt = (request.form.get("custom_prompt") or "").strip()
    model = (request.form.get("model") or PROVIDERS[provider]["default_vision_model"]).strip()

    image_bytes = file.read()
    if not image_bytes:
        return jsonify({"result": "Uploaded image is empty.", "code": "validation_error"}), 400

    mime_type = file.mimetype or "image/jpeg"
    if not mime_type.startswith("image/"):
        mime_type = "image/jpeg"

    prompt_map = {
        "describe": "Describe this image in clear, structured detail including subjects, setting, colors, lighting, and context.",
        "caption": "Generate 3 engaging captions for this image (short, descriptive, and social-media ready).",
        "objects": "List all visible objects, elements, and details in this image as a clean bulleted list.",
        "ocr": "Extract and transcribe all readable text visible in this image accurately, preserving layout where helpful.",
        "ui_review": "Analyze this interface/screenshot and provide clear UX, visual hierarchy, and improvement feedback.",
    }

    if mode == "custom" and custom_prompt:
        prompt = custom_prompt
    elif custom_prompt:
        prompt = f"{prompt_map.get(mode, prompt_map['describe'])}\n\nAdditional instruction: {custom_prompt}"
    else:
        prompt = prompt_map.get(mode, prompt_map["describe"])

    try:
        if provider == "gemini":
            chunks = list(
                iter_gemini_stream(
                    api_key=api_key,
                    model=model,
                    system_prompt="You are Vision Studio Pro, an expert visual intelligence assistant.",
                    history=[],
                    user_message=prompt,
                    image_bytes=image_bytes,
                    image_mime=mime_type,
                )
            )
        else:
            chunks = list(
                iter_openai_compat_stream(
                    provider=provider,
                    api_key=api_key,
                    model=model,
                    system_prompt="You are Vision Studio Pro, an expert visual intelligence assistant.",
                    history=[],
                    user_message=prompt,
                    image_bytes=image_bytes,
                    image_mime=mime_type,
                )
            )
        result = clean_thinking("".join(chunks))
        db.session.add(Prediction(result=result))
        db.session.commit()
        return jsonify({"result": result, "mode": mode, "model": model, "provider": provider})
    except Exception as err:
        msg, code, status = classify_error(err, provider)
        return jsonify({"result": msg, "error": msg, "code": code}), status


# ==================================
# History & PDF Report
# ==================================


@app.route("/history", methods=["GET"])
def history():
    records = Prediction.query.order_by(Prediction.id.desc()).limit(30).all()
    history_data = [
        {
            "id": r.id,
            "result": r.result or "",
            "timestamp": r.timestamp.strftime("%d %b, %H:%M") if r.timestamp else "",
        }
        for r in records
        if (r.result or "").strip()
    ]
    return jsonify(history_data)


@app.route("/history/<int:item_id>", methods=["DELETE"])
def delete_history_item(item_id):
    record = Prediction.query.get(item_id)
    if not record:
        return jsonify({"ok": False, "error": "Record not found"}), 404
    db.session.delete(record)
    db.session.commit()
    return jsonify({"ok": True})


@app.route("/history", methods=["DELETE"])
def clear_all_history():
    Prediction.query.delete()
    Chat.query.delete()
    db.session.commit()
    return jsonify({"ok": True})


@app.route("/report", methods=["POST"])
def report():
    data = request.get_json(silent=True) or {}
    text = (data.get("text") or request.form.get("text") or "").strip()
    title = (data.get("title") or "AbhiX AI - Neural Studio Pro Report").strip()

    if not text:
        return jsonify({"error": "No content provided for PDF export."}), 400

    buffer = io.BytesIO()
    width, height = A4
    margin = 48
    max_width = width - (margin * 2)

    c = canvas.Canvas(buffer, pagesize=A4)
    c.setTitle(title)

    c.setFont("Helvetica-Bold", 15)
    c.drawString(margin, height - margin, title[:80])
    c.setFont("Helvetica", 9)
    c.drawString(margin, height - margin - 16, f"Generated on {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    c.line(margin, height - margin - 24, width - margin, height - margin - 24)

    y = height - margin - 48
    c.setFont("Helvetica", 10.5)

    for paragraph in text.splitlines():
        safe_para = paragraph.encode("latin-1", "replace").decode("latin-1")
        wrapped_lines = simpleSplit(safe_para, "Helvetica", 10.5, max_width) or [""]
        for line in wrapped_lines:
            if y < margin + 20:
                c.showPage()
                c.setFont("Helvetica", 10.5)
                y = height - margin
            c.drawString(margin, y, line)
            y -= 15
        y -= 4

    c.save()
    buffer.seek(0)

    return send_file(
        buffer,
        mimetype="application/pdf",
        as_attachment=True,
        download_name="AbhiX_AI_Report.pdf",
    )


if __name__ == "__main__":
    app.run(debug=True, use_reloader=False)
