import base64
import io
import os
import re
import time
from datetime import datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
    IST_TZ = ZoneInfo("Asia/Kolkata")
except Exception:
    IST_TZ = timezone(timedelta(hours=5, minutes=30))

import requests
import streamlit as st
from dotenv import load_dotenv
from google import genai
from google.genai import types as genai_types
from openai import OpenAI
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, "KIMI_MODEL_2.5", "backend", ".env"))
FAVICON_PATH = os.path.join(BASE_DIR, "KIMI_MODEL_2.5", "backend", "static", "favicon.svg")

st.set_page_config(
    page_title="AbhiX AI — Neural Studio Pro",
    page_icon=FAVICON_PATH if os.path.exists(FAVICON_PATH) else "⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ==================================
# Providers & Styles Catalog
# ==================================

PROVIDERS = {
    "gemini": {
        "name": "Google Gemini",
        "env_var": "GEMINI_API_KEY",
        "alt_env_vars": ["GOOGLE_API_KEY", "GEMINI"],
        "models": ["gemini-3.5-flash-lite", "gemini-2.5-flash", "gemini-2.0-flash"],
        "key_url": "https://aistudio.google.com/apikey",
        "placeholder": "AIza...",
    },
    "groq": {
        "name": "Groq (Ultra-Fast)",
        "env_var": "GROQ_API_KEY",
        "alt_env_vars": [],
        "base_url": "https://api.groq.com/openai/v1",
        "models": [
            "llama-3.3-70b-versatile",
            "meta-llama/llama-4-scout-17b-16e-instruct",
            "qwen/qwen3-32b",
            "llama-3.1-8b-instant",
        ],
        "key_url": "https://console.groq.com/keys",
        "placeholder": "gsk_...",
    },
    "openai": {
        "name": "OpenAI (ChatGPT)",
        "env_var": "OPENAI_API_KEY",
        "alt_env_vars": [],
        "base_url": "https://api.openai.com/v1",
        "models": ["gpt-4o-mini", "gpt-4o", "o4-mini"],
        "key_url": "https://platform.openai.com/api-keys",
        "placeholder": "sk-...",
    },
    "openrouter": {
        "name": "OpenRouter",
        "env_var": "OPENROUTER_API_KEY",
        "alt_env_vars": [],
        "base_url": "https://openrouter.ai/api/v1",
        "models": [
            "google/gemini-2.5-flash",
            "deepseek/deepseek-chat-v3-0324:free",
            "qwen/qwen-2.5-72b-instruct",
        ],
        "key_url": "https://openrouter.ai/keys",
        "placeholder": "sk-or-...",
    },
    "huggingface": {
        "name": "Hugging Face Router",
        "env_var": "HF_TOKEN",
        "alt_env_vars": ["HUGGINGFACEHUB_API_TOKEN"],
        "base_url": "https://router.huggingface.co/v1",
        "models": [
            "Qwen/Qwen3-32B",
            "moonshotai/Kimi-K2.5",
            "Qwen/Qwen2.5-72B-Instruct",
            "meta-llama/Llama-3.3-70B-Instruct",
        ],
        "key_url": "https://huggingface.co/settings/tokens",
        "placeholder": "hf_...",
    },
}

STYLE_PRESETS = {
    "Balanced": (
        "You are AbhiX AI, a helpful, fast, and accurate AI assistant like ChatGPT and Gemini. "
        "Understand English, Hindi, or Hinglish naturally and reply in clean Markdown. "
        "Never output <think> tags."
    ),
    "Fast & Concise": (
        "You are AbhiX AI. Give crisp, direct, high-signal answers with zero fluff. Never output <think> tags."
    ),
    "Deep & Detailed": (
        "You are AbhiX AI. Give thorough, step-by-step explanations with examples. Never output <think> tags."
    ),
    "Coding Pro": (
        "You are AbhiX AI, a senior software engineer. Provide clean, production-ready code with concise notes. "
        "Never output <think> tags."
    ),
}

# ==================================
# 3D Animated Glassmorphism CSS
# ==================================

st.markdown(
    """
    <style>
    .stApp {
        background:
            radial-gradient(ellipse 65% 55% at 12% 0%, rgba(6, 182, 212, 0.16), transparent 60%),
            radial-gradient(ellipse 60% 55% at 90% 100%, rgba(124, 58, 237, 0.18), transparent 60%),
            #090d16;
    }
    .abhix-hero {
        background: rgba(15, 23, 42, 0.68);
        border: 1px solid rgba(148, 163, 184, 0.2);
        border-radius: 22px;
        padding: 22px 26px;
        margin-bottom: 18px;
        backdrop-filter: blur(18px);
        box-shadow: 0 18px 40px rgba(2, 6, 23, 0.45);
        display: flex;
        align-items: center;
        gap: 18px;
    }
    .abhix-orb {
        width: 60px;
        height: 60px;
        border-radius: 18px;
        background: linear-gradient(135deg, #06b6d4, #6366f1, #7c3aed);
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 26px;
        color: #fff;
        flex-shrink: 0;
        box-shadow: 0 0 28px rgba(99, 102, 241, 0.6);
        animation: abhixFloat 4s ease-in-out infinite;
    }
    .abhix-title {
        font-size: 1.55rem;
        font-weight: 800;
        margin: 0;
        background: linear-gradient(110deg, #f1f5f9 15%, #38bdf8 50%, #a78bfa 80%, #f1f5f9 95%);
        background-size: 220% auto;
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        animation: abhixShine 6s linear infinite;
    }
    .abhix-sub {
        margin: 4px 0 0;
        color: #94a3b8;
        font-size: 0.92rem;
    }
    @keyframes abhixFloat {
        0%, 100% { transform: perspective(500px) translateY(0) rotateY(0deg); }
        50% { transform: perspective(500px) translateY(-5px) rotateY(14deg); }
    }
    @keyframes abhixShine {
        0% { background-position: 0% center; }
        100% { background-position: 220% center; }
    }
    div[data-testid="stChatMessage"] {
        background: rgba(15, 23, 42, 0.62);
        border: 1px solid rgba(148, 163, 184, 0.14);
        border-radius: 16px;
        padding: 12px 16px;
        backdrop-filter: blur(12px);
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ==================================
# Helpers
# ==================================


def _clean_secret(val):
    return str(val or "").strip().strip('"').strip("'").strip()


def get_secret_or_env(provider_id):
    cfg = PROVIDERS[provider_id]
    candidates = [cfg["env_var"], *cfg.get("alt_env_vars", [])]
    if provider_id == "gemini":
        candidates.append("API_KEY")

    for name in candidates:
        for key_try in (name, name.lower()):
            try:
                if key_try in st.secrets and _clean_secret(st.secrets[key_try]):
                    return _clean_secret(st.secrets[key_try])
                # Also check 1-level nested TOML sections (e.g., [gemini] api_key = "...")
                for sec_val in st.secrets.values():
                    if isinstance(sec_val, dict) and key_try in sec_val and _clean_secret(sec_val[key_try]):
                        return _clean_secret(sec_val[key_try])
            except Exception:
                pass
            val = _clean_secret(os.environ.get(key_try))
            if val:
                return val
    return ""


@st.cache_data(ttl=300, show_spinner=False)
def list_live_gemini_models(api_key):
    if not api_key:
        return PROVIDERS["gemini"]["models"]
    excluded = (
        "banana",
        "image",
        "imagen",
        "veo",
        "tts",
        "audio",
        "embedding",
        "aqa",
        "robotics",
        "computer-use",
        "lyria",
        "deep-research",
        "live",
        "tuning",
    )
    try:
        client = genai.Client(api_key=api_key)
        found = []
        seen = set()
        for m in client.models.list():
            sid = (getattr(m, "name", "") or "").replace("models/", "").strip()
            disp = (getattr(m, "display_name", "") or sid).strip()
            actions = getattr(m, "supported_actions", None) or []
            low = sid.lower()
            if "gemini" not in low:
                continue
            if any(x in low or x in disp.lower() for x in excluded):
                continue
            if low.endswith(("-latest", "-001", "-002", "-exp")):
                continue
            if actions and "generateContent" not in actions:
                continue
            if low in seen:
                continue
            seen.add(low)
            found.append(sid)

        def sort_key(mid):
            low = mid.lower()
            if low == "gemini-3.5-flash-lite":
                return (0, low)
            if "3.5" in low or "3." in low:
                return (1, low)
            if "2.5" in low:
                return (2, low)
            return (3, low)

        found.sort(key=sort_key)
        return found[:8] if found else PROVIDERS["gemini"]["models"]
    except Exception:
        return PROVIDERS["gemini"]["models"]


def clean_thinking(text):
    if not text:
        return ""
    cleaned = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    if "</think>" in cleaned:
        cleaned = cleaned.split("</think>")[-1]
    return cleaned.strip()


def fetch_web_context(query):
    snippets = []
    headers = {"User-Agent": "AbhiXAI-Streamlit/2.0"}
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
                snippets.append(f"DuckDuckGo: {data['AbstractText']}")
    except Exception:
        pass
    try:
        sr = requests.get(
            "https://en.wikipedia.org/w/api.php",
            params={"action": "opensearch", "search": query, "limit": 2, "format": "json"},
            headers=headers,
            timeout=3,
        )
        if sr.ok:
            arr = sr.json()
            for title in (arr[1] if len(arr) > 1 else [])[:2]:
                sum_r = requests.get(
                    f"https://en.wikipedia.org/api/rest_v1/page/summary/{requests.utils.quote(title)}",
                    headers=headers,
                    timeout=3,
                )
                if sum_r.ok and sum_r.json().get("extract"):
                    snippets.append(f"Wikipedia ({title}): {sum_r.json()['extract'][:500]}")
    except Exception:
        pass
    return "\n".join(snippets).strip()


def build_pdf_bytes(text, title="AbhiX AI — Report"):
    buf = io.BytesIO()
    width, height = A4
    margin = 48
    max_width = width - (margin * 2)
    c = canvas.Canvas(buf, pagesize=A4)
    c.setTitle(title)
    c.setFont("Helvetica-Bold", 15)
    c.drawString(margin, height - margin, title[:80])
    c.setFont("Helvetica", 9)
    c.drawString(margin, height - margin - 16, f"Generated on {datetime.now(IST_TZ).strftime('%Y-%m-%d %I:%M %p IST')}")
    c.line(margin, height - margin - 24, width - margin, height - margin - 24)
    y = height - margin - 48
    c.setFont("Helvetica", 10.5)
    for para in text.splitlines():
        safe = para.encode("latin-1", "replace").decode("latin-1")
        for line in simpleSplit(safe, "Helvetica", 10.5, max_width) or [""]:
            if y < margin + 20:
                c.showPage()
                c.setFont("Helvetica", 10.5)
                y = height - margin
            c.drawString(margin, y, line)
            y -= 15
        y -= 4
    c.save()
    buf.seek(0)
    return buf.getvalue()


def stream_ai_response(provider, api_key, model, system_prompt, history, prompt, image_bytes=None, image_mime=None, web_search=False):
    if provider == "gemini":
        client = genai.Client(api_key=api_key)
        contents = []
        for m in history[-14:]:
            role = "model" if m["role"] == "assistant" else "user"
            if m.get("content"):
                contents.append(genai_types.Content(role=role, parts=[genai_types.Part.from_text(text=m["content"])]))
        user_parts = []
        if image_bytes:
            user_parts.append(genai_types.Part.from_bytes(data=image_bytes, mime_type=image_mime or "image/jpeg"))
        user_parts.append(genai_types.Part.from_text(text=prompt or "Analyze this image."))
        contents.append(genai_types.Content(role="user", parts=user_parts))

        def run_one(target_model, use_search):
            kw = {"system_instruction": system_prompt, "temperature": 0.45, "max_output_tokens": 2048}
            if use_search:
                kw["tools"] = [genai_types.Tool(google_search=genai_types.GoogleSearch())]
            cfg = genai_types.GenerateContentConfig(**kw)
            return client.models.generate_content_stream(model=target_model, contents=contents, config=cfg)

        candidates = [model] + [m for m in list_live_gemini_models(api_key) if m != model][:2]
        last_err = None
        for target in candidates:
            yielded = False
            try:
                try:
                    for ch in run_one(target, web_search):
                        if getattr(ch, "text", None):
                            yielded = True
                            yield ch.text
                    return
                except Exception:
                    if web_search and not yielded:
                        for ch in run_one(target, False):
                            if getattr(ch, "text", None):
                                yielded = True
                                yield ch.text
                        return
                    raise
            except Exception as err:
                last_err = err
                if yielded:
                    raise
                es = str(err)
                if not ("503" in es or "UNAVAILABLE" in es or "404" in es or "NOT_FOUND" in es):
                    raise
                time.sleep(0.6)
        if last_err:
            raise last_err
    else:
        client = OpenAI(base_url=PROVIDERS[provider]["base_url"], api_key=api_key)
        messages = [{"role": "system", "content": system_prompt}]
        for m in history[-14:]:
            if m["role"] in ("user", "assistant") and m.get("content"):
                messages.append({"role": m["role"], "content": m["content"]})
        if image_bytes:
            b64 = base64.b64encode(image_bytes).decode("utf-8")
            messages.append(
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt or "Analyze this image."},
                        {"type": "image_url", "image_url": {"url": f"data:{image_mime or 'image/jpeg'};base64,{b64}"}},
                    ],
                }
            )
        else:
            messages.append({"role": "user", "content": prompt})

        stream = client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=0.45,
            max_tokens=2048,
            stream=True,
        )
        for ch in stream:
            delta = ch.choices[0].delta.content if ch.choices and ch.choices[0].delta else None
            if delta:
                yield delta


# ==================================
# Session State & Sidebar
# ==================================

if "messages" not in st.session_state:
    st.session_state.messages = []
if "vision_result" not in st.session_state:
    st.session_state.vision_result = ""

with st.sidebar:
    st.markdown("### ⚡ AbhiX AI Controls")
    provider_id = st.selectbox(
        "AI Provider",
        options=list(PROVIDERS.keys()),
        format_func=lambda k: PROVIDERS[k]["name"],
        index=0,
    )
    provider_cfg = PROVIDERS[provider_id]

    active_key = get_secret_or_env(provider_id)
    st.caption(f"Status: **{'Available' if active_key else 'Not configured'}**")

    if provider_id == "gemini" and active_key:
        model_options = list_live_gemini_models(active_key)
    else:
        model_options = provider_cfg["models"]

    selected_model = st.selectbox("Model", options=model_options, index=0)
    style_name = st.selectbox("Response Style", options=list(STYLE_PRESETS.keys()), index=0)
    web_search = st.toggle("🌐 Live Web Search", value=False)
    custom_sys = st.text_area("Custom System Prompt (Optional)", height=70, placeholder="e.g., Always reply in Hinglish...")

    st.divider()
    col_a, col_b = st.columns(2)
    with col_a:
        if st.button("➕ New Chat", use_container_width=True):
            st.session_state.messages = []
            st.rerun()
    with col_b:
        if st.session_state.messages:
            txt_export = "\n\n".join(
                f"{'You' if m['role'] == 'user' else 'AbhiX AI'}:\n{m['content']}" for m in st.session_state.messages
            )
            st.download_button(
                "📄 PDF",
                data=build_pdf_bytes(txt_export, "AbhiX AI — Chat Transcript"),
                file_name="AbhiX_AI_Chat.pdf",
                mime="application/pdf",
                use_container_width=True,
            )

    if active_key:
        st.success(f"{provider_cfg['name']}: Available")
    else:
        st.info(f"{provider_cfg['name']}: Not configured on server")

# ==================================
# Header Banner
# ==================================

st.markdown(
    """
    <div class="abhix-hero">
        <div class="abhix-orb">✦</div>
        <div>
            <h1 class="abhix-title">AbhiX AI — Neural Studio Pro</h1>
            <p class="abhix-sub">Fast streaming chatbot · Multi-provider · Multimodal Vision · Live Web Search</p>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

chat_tab, vision_tab = st.tabs(["💬 Chat Assistant", "🖼️ Vision Studio Pro"])

# ==================================
# TAB 1: CHAT ASSISTANT
# ==================================

with chat_tab:
    if not st.session_state.messages:
        st.caption("Try a quick prompt or ask anything below:")
        q1, q2, q3 = st.columns(3)
        quick_prompt = None
        if q1.button("💡 Explain Quantum Computing in Hinglish", use_container_width=True):
            quick_prompt = "Explain quantum computing in simple Hinglish with a real-life example."
        if q2.button("🐍 Write FastAPI CRUD Code", use_container_width=True):
            quick_prompt = "Write a clean Python FastAPI CRUD endpoint with Pydantic validation."
        if q3.button("🥗 7-Day Indian Veg Meal Plan", use_container_width=True):
            quick_prompt = "Create a 7-day high-protein Indian vegetarian meal plan."
    else:
        quick_prompt = None

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            if msg.get("image_bytes"):
                st.image(msg["image_bytes"], width=240)
            st.markdown(msg["content"])

    with st.expander("📎 Attach an image to your next chat message (optional)", expanded=False):
        chat_img = st.file_uploader("Upload image for chat", type=["png", "jpg", "jpeg", "webp"], key="chat_img_uploader")

    user_prompt = st.chat_input("Kuch bhi pucho... Ask AbhiX AI anything") or quick_prompt

    if user_prompt:
        if not active_key:
            st.error(f"Please add your {provider_cfg['name']} API key in the sidebar first.")
        else:
            img_bytes = chat_img.getvalue() if chat_img else None
            img_mime = chat_img.type if chat_img else None

            st.session_state.messages.append({"role": "user", "content": user_prompt, "image_bytes": img_bytes})
            with st.chat_message("user"):
                if img_bytes:
                    st.image(img_bytes, width=240)
                st.markdown(user_prompt)

            web_ctx = fetch_web_context(user_prompt) if (web_search and provider_id != "gemini") else ""
            base_sys = custom_sys.strip() if custom_sys.strip() else STYLE_PRESETS[style_name]
            sys_prompt = f"{base_sys}\nCurrent local date: {datetime.now().strftime('%Y-%m-%d')}."
            if web_ctx:
                sys_prompt += f"\n\nLive Web Context:\n{web_ctx}"

            with st.chat_message("assistant"):
                try:
                    raw_text = st.write_stream(
                        stream_ai_response(
                            provider=provider_id,
                            api_key=active_key,
                            model=selected_model,
                            system_prompt=sys_prompt,
                            history=st.session_state.messages[:-1],
                            prompt=user_prompt,
                            image_bytes=img_bytes,
                            image_mime=img_mime,
                            web_search=web_search,
                        )
                    )
                    final_text = clean_thinking(raw_text)
                    st.session_state.messages.append({"role": "assistant", "content": final_text})
                except Exception as err:
                    st.error(f"AI Error: {err}")

# ==================================
# TAB 2: VISION STUDIO PRO
# ==================================

with vision_tab:
    left_col, right_col = st.columns([1, 1.2], gap="large")
    with left_col:
        v_file = st.file_uploader("Upload Image", type=["png", "jpg", "jpeg", "webp"], key="vision_uploader")
        if v_file:
            st.image(v_file, use_container_width=True)
        v_mode = st.selectbox(
            "Analysis Mode",
            options=["Describe Details", "Generate Captions", "Identify Objects", "Extract Text (OCR)", "UI/UX Review", "Custom Prompt"],
        )
        v_custom = st.text_area("Custom Question / Instruction (Optional)", placeholder="e.g., Solve this math question step-by-step...")
        analyze_clicked = st.button("✨ Analyze Image", type="primary", use_container_width=True)

    with right_col:
        st.subheader("Analysis Output")
        if analyze_clicked:
            if not v_file:
                st.warning("Please upload an image first.")
            elif not active_key:
                st.error(f"Please add your {provider_cfg['name']} API key in the sidebar.")
            else:
                mode_prompts = {
                    "Describe Details": "Describe this image in clear, structured detail.",
                    "Generate Captions": "Generate 3 engaging captions for this image.",
                    "Identify Objects": "List all visible objects in this image as bullet points.",
                    "Extract Text (OCR)": "Extract and transcribe all readable text visible in this image.",
                    "UI/UX Review": "Analyze this UI screenshot and provide UX/visual improvement feedback.",
                }
                prompt = v_custom.strip() if v_mode == "Custom Prompt" and v_custom.strip() else mode_prompts.get(v_mode, "Describe this image.")
                if v_custom.strip() and v_mode != "Custom Prompt":
                    prompt += f"\n\nAdditional instruction: {v_custom.strip()}"

                try:
                    out = st.write_stream(
                        stream_ai_response(
                            provider=provider_id,
                            api_key=active_key,
                            model=selected_model,
                            system_prompt="You are AbhiX AI Vision Studio Pro, an expert visual intelligence assistant.",
                            history=[],
                            prompt=prompt,
                            image_bytes=v_file.getvalue(),
                            image_mime=v_file.type,
                        )
                    )
                    st.session_state.vision_result = clean_thinking(out)
                except Exception as err:
                    st.error(f"Vision Error: {err}")
        elif st.session_state.vision_result:
            st.markdown(st.session_state.vision_result)
        else:
            st.info("Upload an image on the left and click **Analyze Image**.")

        if st.session_state.vision_result:
            st.download_button(
                "📄 Download Analysis PDF",
                data=build_pdf_bytes(st.session_state.vision_result, "AbhiX AI — Vision Report"),
                file_name="AbhiX_AI_Vision_Report.pdf",
                mime="application/pdf",
            )
