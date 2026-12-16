# ⚡ AbhiX AI — Neural Studio Pro

**AbhiX AI (Neural Studio Pro)** is a full-featured, real-time streaming AI chatbot and multimodal vision workspace featuring an interactive **3D Neural Particle UI**, multi-provider LLM support, persistent conversation threads, voice typing, live web search grounding, and one-click PDF/TXT exports.

🔗 **Repository:** [https://github.com/abhishekchoudhary88/AbhiX_Ai](https://github.com/abhishekchoudhary88/AbhiX_Ai)

---

## ✨ Key Features

### 💬 Streaming AI Chatbot (ChatGPT / Gemini Style)
- **Real-Time SSE Streaming:** Word-by-word token streaming (`/chat/stream`) with a **Stop Generating** button and response timer.
- **5 AI Providers Built-In:** Switch seamlessly between **Google Gemini** (`gemini-3.5-flash-lite` + live model auto-discovery), **Groq** (`llama-3.3-70b-versatile`, `llama-4-scout`), **OpenAI** (`gpt-4o-mini`, `gpt-4o`), **OpenRouter**, and **Hugging Face Router** (`Qwen3-32B`, `Kimi-K2.5`).
- **Persistent Chat Threads:** SQLite-backed conversation history in the sidebar (`Today / Recent Chats`) with thread switching and deletion.
- **Multimodal Chat:** Attach or paste (`Ctrl+V`) images directly inside the chat composer.
- **Live Web Search Toggle:** Optional Google Search grounding (for Gemini) and DuckDuckGo + Wikipedia live context injection (for other providers).
- **Voice & Audio:** Web Speech API voice typing (`🎤`) and Text-to-Speech **Read Aloud** on replies.
- **Response Styles:** Switch between *Balanced*, *Fast & Concise*, *Deep & Detailed*, and *Coding Pro*.

### 🖼️ Vision Studio Pro
- **Drag & Drop / Clipboard Paste:** Upload or paste images directly into the studio with live preview and an animated **3D laser scanner** while analyzing.
- **6 Analysis Modes:** *Describe Details*, *Captions*, *Identify Objects*, *Extract Text (OCR)*, *UI/UX Review*, and *Custom Prompt*.
- **Discuss in Chat:** Send any image analysis directly into Chat Studio for follow-up questions.

### 🧊 3D Animated UI & Utilities
- **3D Neural Constellation & Gyroscope Core:** Interactive depth-projected particle canvas, floating aurora orbs, and cursor-reactive 3D tilt cards.
- **Dark & Light Themes:** Persisted across sessions.
- **Export & Saved Outputs:** Export chats or individual answers as formatted **PDF Reports** (`/report`) or `.txt`, and search/manage saved outputs.

---

## 🛠️ Tech Stack
- **Backend:** Python, Flask, Flask-SQLAlchemy (SQLite), `google-genai`, `openai`, `reportlab`, `python-dotenv`, `requests`
- **Frontend:** HTML5, CSS3 (3D Perspective Transforms, Glassmorphism, Keyframe Animations), Vanilla JavaScript (ES6+, Canvas 3D, Fetch Streaming), `marked.js`

---

## 🚀 Run Locally

1. **Clone the repository:**
   ```bash
   git clone https://github.com/abhishekchoudhary88/AbhiX_Ai.git
   cd AbhiX_Ai/KIMI_MODEL_2.5/backend
   ```

2. **Install dependencies:**
   ```bash
   pip install -r ../../requirements.txt
   ```

3. **Start the server:**
   ```bash
   python app.py
   ```

4. **Open in browser:**
   Navigate to `http://127.0.0.1:5000`, click **Connect AI** (or **API & Providers**), paste your **Google Gemini** or **Groq** API key, test the connection, and start chatting!

---

## ☁️ Deploy

- **Streamlit Community Cloud (`share.streamlit.io`):**
  - Repository: `abhishekchoudhary88/AbhiX_Ai` · Branch: `main` · Main file: `streamlit_app.py`
  - Add `GEMINI_API_KEY = "AIza..."` in **App Settings -> Secrets** (or paste your key in the sidebar).
- **Render (`render.com` — Full 3D Flask UI):**
  - Includes `render.yaml` (`gunicorn --chdir KIMI_MODEL_2.5/backend app:app --workers 2 --threads 4 --bind 0.0.0.0:$PORT`).
