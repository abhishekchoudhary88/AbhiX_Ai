(() => {
    "use strict";

    // =========================================
    // STATE
    // =========================================
    const state = {
        currentView: "chat",
        conversationId: null,
        conversations: [],
        chatMessages: [], // { role, content, imagePreview?, model?, elapsedMs?, isError?, code?, streaming? }
        isStreaming: false,
        abortController: null,
        webSearch: false,
        chatAttachment: null, // File
        chatAttachmentPreviewUrl: "",

        providersMeta: {},
        activeProvider: localStorage.getItem("abhix_ai_provider") || localStorage.getItem("abhishek_ai_provider") || "gemini",
        settingsProvider: localStorage.getItem("abhix_ai_provider") || localStorage.getItem("abhishek_ai_provider") || "gemini",
        apiKeys: JSON.parse(localStorage.getItem("abhix_ai_keys") || localStorage.getItem("abhishek_ai_keys") || "{}"),
        systemPrompt: localStorage.getItem("abhix_ai_system_prompt") || localStorage.getItem("abhishek_ai_system_prompt") || "",

        visionMode: "describe",
        selectedFile: null,
        lastVisionResult: "",
        historyItems: [],
        activeHistoryItem: null,
        speakingIndex: null,
    };

    // =========================================
    // DOM ELEMENTS
    // =========================================
    const el = {
        sidebar: document.getElementById("sidebar"),
        sidebarBackdrop: document.getElementById("sidebarBackdrop"),
        sidebarToggleBtn: document.getElementById("sidebarToggleBtn"),
        mobileMenuBtn: document.getElementById("mobileMenuBtn"),
        brandHomeBtn: document.getElementById("brandHomeBtn"),
        newChatBtn: document.getElementById("newChatBtn"),
        threadsList: document.getElementById("threadsList"),

        navItems: document.querySelectorAll(".nav-item[data-view]"),
        historyCountBadge: document.getElementById("historyCountBadge"),
        sidebarKeyDot: document.getElementById("sidebarKeyDot"),
        headerKeyDot: document.getElementById("headerKeyDot"),
        tokenStatusBtn: document.getElementById("tokenStatusBtn"),
        tokenStatusText: document.getElementById("tokenStatusText"),

        viewTitle: document.getElementById("viewTitle"),
        viewSubtitle: document.getElementById("viewSubtitle"),
        themeToggleBtn: document.getElementById("themeToggleBtn"),
        providerSelect: document.getElementById("providerSelect"),
        chatModelSelect: document.getElementById("chatModelSelect"),
        styleSelect: document.getElementById("styleSelect"),
        visionModelSelect: document.getElementById("visionModelSelect"),

        chatView: document.getElementById("chatView"),
        visionView: document.getElementById("visionView"),
        historyView: document.getElementById("historyView"),

        chatScroll: document.getElementById("chatScroll"),
        welcomeHero: document.getElementById("welcomeHero"),
        chatMessages: document.getElementById("chatMessages"),
        messageInput: document.getElementById("messageInput"),
        sendBtn: document.getElementById("sendBtn"),
        micBtn: document.getElementById("micBtn"),
        webSearchToggleBtn: document.getElementById("webSearchToggleBtn"),
        chatAttachBtn: document.getElementById("chatAttachBtn"),
        chatImageInput: document.getElementById("chatImageInput"),
        chatAttachmentBar: document.getElementById("chatAttachmentBar"),
        chatAttachmentThumb: document.getElementById("chatAttachmentThumb"),
        chatAttachmentName: document.getElementById("chatAttachmentName"),
        chatAttachmentSize: document.getElementById("chatAttachmentSize"),
        removeChatAttachBtn: document.getElementById("removeChatAttachBtn"),

        exportTxtBtn: document.getElementById("exportTxtBtn"),
        exportPdfBtn: document.getElementById("exportPdfBtn"),

        dropzone: document.getElementById("dropzone"),
        imageInput: document.getElementById("imageInput"),
        dropzoneEmpty: document.getElementById("dropzoneEmpty"),
        previewWrapper: document.getElementById("previewWrapper"),
        imagePreview: document.getElementById("imagePreview"),
        previewFileInfo: document.getElementById("previewFileInfo"),
        removeImageBtn: document.getElementById("removeImageBtn"),
        modePills: document.getElementById("modePills"),
        visionCustomPrompt: document.getElementById("visionCustomPrompt"),
        analyzeImageBtn: document.getElementById("analyzeImageBtn"),
        visionResultActions: document.getElementById("visionResultActions"),
        visionResultMeta: document.getElementById("visionResultMeta"),
        visionEmptyState: document.getElementById("visionEmptyState"),
        imgLoader: document.getElementById("imgLoader"),
        imageResult: document.getElementById("imageResult"),
        copyVisionBtn: document.getElementById("copyVisionBtn"),
        pdfVisionBtn: document.getElementById("pdfVisionBtn"),
        continueInChatBtn: document.getElementById("continueInChatBtn"),

        historySearchInput: document.getElementById("historySearchInput"),
        refreshHistoryBtn: document.getElementById("refreshHistoryBtn"),
        clearDbHistoryBtn: document.getElementById("clearDbHistoryBtn"),
        historyGrid: document.getElementById("historyGrid"),

        openSettingsBtn: document.getElementById("openSettingsBtn"),
        settingsModal: document.getElementById("settingsModal"),
        closeSettingsBtn: document.getElementById("closeSettingsBtn"),
        cancelSettingsBtn: document.getElementById("cancelSettingsBtn"),
        saveSettingsBtn: document.getElementById("saveSettingsBtn"),
        settingsProviderTabs: document.getElementById("settingsProviderTabs"),
        settingsKeyStatus: document.getElementById("settingsKeyStatus"),
        apiKeyLabel: document.getElementById("apiKeyLabel"),
        getKeyLink: document.getElementById("getKeyLink"),
        apiKeyInput: document.getElementById("apiKeyInput"),
        testKeyBtn: document.getElementById("testKeyBtn"),
        systemPromptInput: document.getElementById("systemPromptInput"),

        historyModal: document.getElementById("historyModal"),
        closeHistoryModalBtn: document.getElementById("closeHistoryModalBtn"),
        historyModalTimestamp: document.getElementById("historyModalTimestamp"),
        historyModalBody: document.getElementById("historyModalBody"),
        historyModalCopyBtn: document.getElementById("historyModalCopyBtn"),
        historyModalPdfBtn: document.getElementById("historyModalPdfBtn"),
        historyModalChatBtn: document.getElementById("historyModalChatBtn"),

        toastContainer: document.getElementById("toastContainer"),
        neuralBgCanvas: document.getElementById("neuralBgCanvas"),
        heroCore3d: document.getElementById("heroCore3d"),
        visionScanLaser: document.getElementById("visionScanLaser"),
    };

    // =========================================
    // HELPERS
    // =========================================
    function showToast(message, type = "info") {
        const toast = document.createElement("div");
        toast.className = `toast ${type}`;
        toast.textContent = message;
        el.toastContainer.appendChild(toast);
        setTimeout(() => {
            toast.style.opacity = "0";
            toast.style.transform = "translateX(12px)";
            toast.style.transition = "0.2s ease";
            setTimeout(() => toast.remove(), 220);
        }, 2800);
    }

    function apiHeaders(provider = state.activeProvider, extra = {}) {
        const headers = { ...extra };
        const key = state.apiKeys[provider];
        if (key) headers["X-API-Key"] = key;
        return headers;
    }

    function formatBytes(bytes) {
        if (bytes < 1024) return `${bytes} B`;
        if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
        return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
    }

    function renderMarkdown(container, markdownText, isStreaming = false) {
        const text = markdownText || "";
        try {
            if (window.marked) {
                container.innerHTML = window.marked.parse(text, { breaks: true, gfm: true });
            } else {
                container.textContent = text;
            }
        } catch {
            container.textContent = text;
        }

        if (isStreaming) {
            const cursor = document.createElement("span");
            cursor.className = "streaming-cursor";
            container.appendChild(cursor);
            return;
        }

        container.querySelectorAll("pre").forEach((pre) => {
            if (pre.querySelector(".code-block-header")) return;
            const codeEl = pre.querySelector("code");
            const rawCode = codeEl ? codeEl.innerText : pre.innerText;
            const langMatch = codeEl?.className?.match(/language-(\w+)/);
            const lang = langMatch ? langMatch[1] : "code";

            const header = document.createElement("div");
            header.className = "code-block-header";
            const label = document.createElement("span");
            label.textContent = lang;
            const copyBtn = document.createElement("button");
            copyBtn.type = "button";
            copyBtn.className = "code-copy-btn";
            copyBtn.textContent = "Copy";
            copyBtn.onclick = () => {
                navigator.clipboard.writeText(rawCode);
                copyBtn.textContent = "Copied!";
                setTimeout(() => (copyBtn.textContent = "Copy"), 1800);
            };
            header.append(label, copyBtn);
            pre.insertBefore(header, pre.firstChild);
        });
    }

    function createThumbnailDataUrl(file) {
        return new Promise((resolve) => {
            const reader = new FileReader();
            reader.onload = () => {
                const img = new Image();
                img.onload = () => {
                    const maxDim = 360;
                    const scale = Math.min(1, maxDim / Math.max(img.width, img.height));
                    const canvas = document.createElement("canvas");
                    canvas.width = Math.round(img.width * scale);
                    canvas.height = Math.round(img.height * scale);
                    canvas.getContext("2d").drawImage(img, 0, 0, canvas.width, canvas.height);
                    resolve(canvas.toDataURL("image/jpeg", 0.78));
                };
                img.onerror = () => resolve("");
                img.src = reader.result;
            };
            reader.onerror = () => resolve("");
            reader.readAsDataURL(file);
        });
    }

    async function exportPdf(text, title = "AbhiX AI — Neural Studio Pro") {
        if (!text || !text.trim()) {
            showToast("Nothing to export as PDF.", "error");
            return;
        }
        try {
            const res = await fetch("/report", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ text, title }),
            });
            if (!res.ok) throw new Error("PDF error");
            const blob = await res.blob();
            const url = URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = url;
            a.download = "AbhiX_AI_Report.pdf";
            a.click();
            URL.revokeObjectURL(url);
            showToast("PDF report downloaded!", "success");
        } catch {
            showToast("Failed to export PDF report.", "error");
        }
    }

    // =========================================
    // THEME & NAVIGATION
    // =========================================
    function initTheme() {
        if ((localStorage.getItem("abhix_ai_theme") || localStorage.getItem("abhishek_ai_theme")) === "light") {
            document.body.classList.add("light");
        }
    }

    function toggleTheme() {
        document.body.classList.toggle("light");
        localStorage.setItem("abhix_ai_theme", document.body.classList.contains("light") ? "light" : "dark");
    }

    const VIEW_META = {
        chat: {
            title: "Chat Assistant",
            subtitle: "Fast streaming AI · Ask anything in English, Hindi, or Hinglish",
        },
        vision: {
            title: "Vision Studio Pro",
            subtitle: "Analyze images, extract text (OCR), and inspect UIs",
        },
        history: {
            title: "Saved Outputs",
            subtitle: "Browse, search, and export previous AI responses",
        },
    };

    function switchView(view) {
        state.currentView = view;
        el.navItems.forEach((btn) => btn.classList.toggle("active", btn.dataset.view === view));
        el.chatView.classList.toggle("active", view === "chat");
        el.visionView.classList.toggle("active", view === "vision");
        el.historyView.classList.toggle("active", view === "history");

        const meta = VIEW_META[view] || VIEW_META.chat;
        el.viewTitle.textContent = meta.title;
        el.viewSubtitle.textContent = meta.subtitle;

        closeMobileSidebar();
        if (view === "history") loadHistory();
        if (view === "chat") el.messageInput.focus();
    }

    function closeMobileSidebar() {
        el.sidebar.classList.remove("mobile-open");
        el.sidebarBackdrop.classList.remove("open");
    }

    // =========================================
    // PROVIDERS, MODELS & SETTINGS
    // =========================================
    async function refreshApiStatus() {
        try {
            const res = await fetch("/api/status", { headers: apiHeaders("gemini") });
            const data = await res.json();
            state.providersMeta = data.providers || {};

            // Prefer server active provider if user hasn't manually picked a configured one
            const currentCfg = state.providersMeta[state.activeProvider];
            const currentHasKey = Boolean(state.apiKeys[state.activeProvider] || currentCfg?.configured);
            if (!currentHasKey && data.active_provider) {
                state.activeProvider = data.active_provider;
            }
        } catch {
            // Keep defaults
        }
        el.providerSelect.value = state.activeProvider;
        populateModelsForProvider(state.activeProvider);
        updateKeyIndicators();
    }

    function populateModelsForProvider(provider) {
        const meta = state.providersMeta[provider];
        if (!meta) return;

        el.chatModelSelect.innerHTML = "";
        el.visionModelSelect.innerHTML = "";

        meta.models.forEach((m) => {
            const opt = document.createElement("option");
            opt.value = m.id;
            opt.textContent = m.label;
            el.chatModelSelect.appendChild(opt);

            if (m.vision || meta.models.every((x) => !x.vision)) {
                const vOpt = document.createElement("option");
                vOpt.value = m.id;
                vOpt.textContent = m.label;
                el.visionModelSelect.appendChild(vOpt);
            }
        });

        el.chatModelSelect.value = meta.default_model;
        if ([...el.visionModelSelect.options].some((o) => o.value === meta.default_vision_model)) {
            el.visionModelSelect.value = meta.default_vision_model;
        }
    }

    function isProviderConfigured(provider) {
        return Boolean(state.apiKeys[provider] || state.providersMeta[provider]?.configured);
    }

    function updateKeyIndicators() {
        const configured = isProviderConfigured(state.activeProvider);
        const providerName = state.providersMeta[state.activeProvider]?.name?.split(" ")[0] || state.activeProvider;
        el.sidebarKeyDot.className = `status-dot ${configured ? "ok" : "warn"}`;
        el.headerKeyDot.className = `status-dot ${configured ? "ok" : "warn"}`;
        el.tokenStatusText.textContent = configured ? `${providerName} Ready` : "Connect API Key";
    }

    function selectSettingsProvider(pid) {
        state.settingsProvider = pid;
        el.settingsProviderTabs.querySelectorAll(".provider-tab").forEach((t) => {
            t.classList.toggle("active", t.dataset.provider === pid);
        });
        const meta = state.providersMeta[pid] || {};
        el.apiKeyLabel.textContent = `${meta.name || pid} API Key`;
        el.apiKeyInput.placeholder = meta.key_placeholder || "Paste API key...";
        el.apiKeyInput.value = state.apiKeys[pid] || "";
        el.getKeyLink.href = meta.key_url || "#";

        if (isProviderConfigured(pid)) {
            el.settingsKeyStatus.className = "settings-alert ok";
            const prev = state.apiKeys[pid]
                ? `${state.apiKeys[pid].slice(0, 6)}...${state.apiKeys[pid].slice(-4)}`
                : meta.key_preview;
            el.settingsKeyStatus.innerHTML = `<strong>${meta.name}</strong> is configured (${prev || "active"}).`;
        } else {
            el.settingsKeyStatus.className = "settings-alert warn";
            el.settingsKeyStatus.innerHTML = `<strong>${meta.name || pid}</strong> needs an API key. Click <em>Get API Key &rarr;</em> on the right (Google Gemini &amp; Groq offer free keys), paste it below, and click Save.`;
        }
    }

    function openSettings(providerOverride = null) {
        el.systemPromptInput.value = state.systemPrompt;
        selectSettingsProvider(providerOverride || state.activeProvider);
        el.settingsModal.classList.add("open");
        el.settingsModal.setAttribute("aria-hidden", "false");
    }

    function closeSettings() {
        el.settingsModal.classList.remove("open");
        el.settingsModal.setAttribute("aria-hidden", "true");
    }

    async function testProviderKey() {
        const pid = state.settingsProvider;
        const key = el.apiKeyInput.value.trim() || state.apiKeys[pid] || "";
        el.testKeyBtn.disabled = true;
        el.testKeyBtn.textContent = "Testing...";
        try {
            const res = await fetch("/api/test-key", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ provider: pid, api_key: key }),
            });
            const data = await res.json();
            if (res.ok && data.ok) {
                el.settingsKeyStatus.className = "settings-alert ok";
                el.settingsKeyStatus.textContent = data.message;
                showToast(data.message, "success");
            } else {
                el.settingsKeyStatus.className = "settings-alert warn";
                el.settingsKeyStatus.textContent = data.error || "Connection test failed.";
                showToast("Connection failed", "error");
            }
        } catch {
            showToast("Could not reach backend.", "error");
        } finally {
            el.testKeyBtn.disabled = false;
            el.testKeyBtn.textContent = "Test Connection";
        }
    }

    async function saveSettings() {
        const pid = state.settingsProvider;
        const key = el.apiKeyInput.value.trim();
        state.systemPrompt = el.systemPromptInput.value.trim();
        localStorage.setItem("abhix_ai_system_prompt", state.systemPrompt);

        if (key) {
            state.apiKeys[pid] = key;
            localStorage.setItem("abhix_ai_keys", JSON.stringify(state.apiKeys));
        }

        state.activeProvider = pid;
        localStorage.setItem("abhix_ai_provider", pid);

        try {
            await fetch("/api/settings", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ provider: pid, api_key: key }),
            });
        } catch {
            // localStorage key still sent via X-API-Key
        }

        await refreshApiStatus();
        closeSettings();
        showToast(`${state.providersMeta[pid]?.name || pid} activated!`, "success");
    }

    // =========================================
    // CONVERSATION THREADS (SIDEBAR)
    // =========================================
    async function loadConversations() {
        try {
            const res = await fetch("/api/conversations");
            state.conversations = await res.json();
            renderThreadsList();
        } catch {
            // ignore
        }
    }

    function renderThreadsList() {
        el.threadsList.innerHTML = "";
        if (!state.conversations.length) {
            el.threadsList.innerHTML = `<div class="threads-empty">No recent chats yet</div>`;
            return;
        }
        state.conversations.forEach((conv) => {
            const row = document.createElement("div");
            row.className = `thread-item${conv.id === state.conversationId ? " active" : ""}`;
            row.onclick = () => openConversation(conv.id);

            const title = document.createElement("span");
            title.className = "thread-title";
            title.textContent = conv.title || "New Chat";

            const del = document.createElement("button");
            del.type = "button";
            del.className = "thread-del-btn";
            del.title = "Delete chat";
            del.innerHTML = `<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>`;
            del.onclick = async (e) => {
                e.stopPropagation();
                await fetch(`/api/conversations/${conv.id}`, { method: "DELETE" });
                if (state.conversationId === conv.id) {
                    startNewChat(true);
                }
                loadConversations();
            };

            row.append(title, del);
            el.threadsList.appendChild(row);
        });
    }

    async function openConversation(convId) {
        if (state.isStreaming) stopStreaming();
        try {
            const res = await fetch(`/api/conversations/${convId}`);
            if (!res.ok) return;
            const data = await res.json();
            state.conversationId = data.id;
            state.chatMessages = (data.messages || []).map((m) => ({
                role: m.role,
                content: m.content,
                imagePreview: m.image_preview || null,
                model: m.model || null,
            }));
            switchView("chat");
            renderChat();
            renderThreadsList();
        } catch {
            showToast("Failed to load conversation", "error");
        }
    }

    function startNewChat(silent = false) {
        if (state.isStreaming) stopStreaming();
        state.conversationId = null;
        state.chatMessages = [];
        clearChatAttachment();
        renderChat();
        renderThreadsList();
        switchView("chat");
        if (!silent) showToast("New chat ready", "info");
    }

    // =========================================
    // CHAT STREAMING & RENDERING
    // =========================================
    function renderChat() {
        const hasMessages = state.chatMessages.length > 0;
        el.welcomeHero.classList.toggle("hidden", hasMessages);
        el.chatMessages.innerHTML = "";

        state.chatMessages.forEach((msg, idx) => {
            const row = document.createElement("div");
            row.className = `msg-row ${msg.role === "user" ? "user" : "bot"}${msg.isError ? " error" : ""}`;

            const avatar = document.createElement("div");
            avatar.className = `avatar ${msg.role === "user" ? "user-avatar" : "bot-avatar"}`;
            avatar.textContent = msg.role === "user" ? "You" : "AI";

            const wrap = document.createElement("div");
            wrap.className = "msg-content-wrap";

            const bubble = document.createElement("div");
            bubble.className = "msg-bubble markdown-body";

            if (msg.role === "user") {
                if (msg.imagePreview) {
                    const img = document.createElement("img");
                    img.src = msg.imagePreview;
                    img.alt = "Attached image";
                    img.className = "msg-image-thumb";
                    bubble.appendChild(img);
                }
                const p = document.createElement("span");
                p.style.whiteSpace = "pre-wrap";
                p.textContent = msg.content;
                bubble.appendChild(p);
            } else {
                renderMarkdown(bubble, msg.content, Boolean(msg.streaming));
                if (msg.code === "auth_error") {
                    const fixBtn = document.createElement("button");
                    fixBtn.type = "button";
                    fixBtn.className = "inline-fix-btn";
                    fixBtn.textContent = "Connect Free API Key (Gemini / Groq)";
                    fixBtn.onclick = () => openSettings();
                    bubble.appendChild(fixBtn);
                }
            }

            wrap.appendChild(bubble);

            if (msg.role === "user" && !state.isStreaming) {
                const actions = document.createElement("div");
                actions.className = "msg-actions";
                const editBtn = document.createElement("button");
                editBtn.type = "button";
                editBtn.className = "msg-action-btn";
                editBtn.textContent = "Edit";
                editBtn.onclick = () => {
                    el.messageInput.value = msg.content;
                    autoResizeTextarea();
                    el.messageInput.focus();
                    state.chatMessages = state.chatMessages.slice(0, idx);
                    renderChat();
                };
                actions.appendChild(editBtn);
                wrap.appendChild(actions);
            }

            if (msg.role !== "user" && !msg.isError && !msg.streaming) {
                const actions = document.createElement("div");
                actions.className = "msg-actions";

                if (msg.model || msg.elapsedMs) {
                    const meta = document.createElement("span");
                    meta.className = "msg-meta";
                    const timeStr = msg.elapsedMs ? ` · ${(msg.elapsedMs / 1000).toFixed(1)}s` : "";
                    meta.textContent = `${msg.model || ""}${timeStr}`;
                    actions.appendChild(meta);
                }

                const copyBtn = document.createElement("button");
                copyBtn.type = "button";
                copyBtn.className = "msg-action-btn";
                copyBtn.textContent = "Copy";
                copyBtn.onclick = () => {
                    navigator.clipboard.writeText(msg.content);
                    copyBtn.textContent = "Copied!";
                    showToast("Copied to clipboard", "success");
                    setTimeout(() => (copyBtn.textContent = "Copy"), 1800);
                };

                const speakBtn = document.createElement("button");
                speakBtn.type = "button";
                speakBtn.className = "msg-action-btn";
                speakBtn.textContent = state.speakingIndex === idx ? "Stop Audio" : "Read Aloud";
                speakBtn.onclick = () => toggleSpeak(msg.content, idx);

                const pdfBtn = document.createElement("button");
                pdfBtn.type = "button";
                pdfBtn.className = "msg-action-btn";
                pdfBtn.textContent = "PDF";
                pdfBtn.onclick = () => exportPdf(msg.content, "AbhiX AI - Response");

                actions.append(copyBtn, speakBtn, pdfBtn);

                if (idx === state.chatMessages.length - 1) {
                    const regenBtn = document.createElement("button");
                    regenBtn.type = "button";
                    regenBtn.className = "msg-action-btn";
                    regenBtn.textContent = "Regenerate";
                    regenBtn.onclick = regenerateLastResponse;
                    actions.appendChild(regenBtn);
                }

                wrap.appendChild(actions);
            }

            row.append(avatar, wrap);
            el.chatMessages.appendChild(row);
        });

        el.chatScroll.scrollTop = el.chatScroll.scrollHeight;
    }

    function toggleSpeak(text, idx) {
        if (!("speechSynthesis" in window)) {
            showToast("Text-to-speech not supported in this browser.", "error");
            return;
        }
        window.speechSynthesis.cancel();
        if (state.speakingIndex === idx) {
            state.speakingIndex = null;
            renderChat();
            return;
        }
        const clean = text.replace(/[#*`>_]/g, " ");
        const utter = new SpeechSynthesisUtterance(clean);
        state.speakingIndex = idx;
        utter.onend = () => {
            state.speakingIndex = null;
            renderChat();
        };
        window.speechSynthesis.speak(utter);
        renderChat();
    }

    function autoResizeTextarea() {
        el.messageInput.style.height = "auto";
        el.messageInput.style.height = `${Math.min(el.messageInput.scrollHeight, 150)}px`;
    }

    function setChatAttachment(file) {
        if (!file || !file.type.startsWith("image/")) {
            showToast("Please choose an image file.", "error");
            return;
        }
        state.chatAttachment = file;
        if (state.chatAttachmentPreviewUrl) URL.revokeObjectURL(state.chatAttachmentPreviewUrl);
        state.chatAttachmentPreviewUrl = URL.createObjectURL(file);
        el.chatAttachmentThumb.src = state.chatAttachmentPreviewUrl;
        el.chatAttachmentName.textContent = file.name || "pasted-image.png";
        el.chatAttachmentSize.textContent = `${formatBytes(file.size)} · Will be analyzed with your message`;
        el.chatAttachmentBar.classList.add("visible");
        el.messageInput.focus();
    }

    function clearChatAttachment() {
        state.chatAttachment = null;
        el.chatImageInput.value = "";
        if (state.chatAttachmentPreviewUrl) {
            URL.revokeObjectURL(state.chatAttachmentPreviewUrl);
            state.chatAttachmentPreviewUrl = "";
        }
        el.chatAttachmentBar.classList.remove("visible");
    }

    function setStreamingUI(active) {
        state.isStreaming = active;
        el.sendBtn.classList.toggle("streaming", active);
        el.sendBtn.title = active ? "Stop generating" : "Send message";
    }

    function stopStreaming() {
        if (state.abortController) {
            state.abortController.abort();
            state.abortController = null;
        }
        setStreamingUI(false);
        const last = state.chatMessages[state.chatMessages.length - 1];
        if (last && last.streaming) {
            last.streaming = false;
            if (!last.content) last.content = "_Stopped._";
            renderChat();
        }
    }

    async function sendMessage(overrideText = null) {
        if (state.isStreaming) {
            stopStreaming();
            return;
        }

        const text = (overrideText !== null ? overrideText : el.messageInput.value).trim();
        const attachedFile = state.chatAttachment;
        if (!text && !attachedFile) return;

        if (state.currentView !== "chat") switchView("chat");

        const historyPayload = state.chatMessages
            .filter((m) => !m.isError)
            .map((m) => ({
                role: m.role === "user" ? "user" : "assistant",
                content: m.content,
            }));

        const thumbDataUrl = attachedFile ? await createThumbnailDataUrl(attachedFile) : null;
        const userDisplayText = text || "Analyze this attached image.";

        state.chatMessages.push({
            role: "user",
            content: userDisplayText,
            imagePreview: thumbDataUrl,
        });

        if (overrideText === null) {
            el.messageInput.value = "";
            autoResizeTextarea();
        }
        clearChatAttachment();
        renderChat();

        await streamChatCompletion(userDisplayText, historyPayload, attachedFile, thumbDataUrl);
    }

    async function streamChatCompletion(text, historyPayload, imageFile = null, thumbDataUrl = null) {
        const provider = state.activeProvider;
        const model = el.chatModelSelect.value;

        state.abortController = new AbortController();
        setStreamingUI(true);

        const assistantMsg = {
            role: "assistant",
            content: "",
            streaming: true,
            model,
        };
        state.chatMessages.push(assistantMsg);
        renderChat();

        const bubbleEl = () => {
            const rows = el.chatMessages.querySelectorAll(".msg-row.bot .msg-bubble");
            return rows[rows.length - 1];
        };

        try {
            let fetchOpts;
            if (imageFile) {
                const fd = new FormData();
                fd.append("message", text);
                fd.append("history", JSON.stringify(historyPayload));
                fd.append("provider", provider);
                fd.append("model", model);
                fd.append("style", el.styleSelect.value);
                fd.append("system_prompt", state.systemPrompt);
                fd.append("conversation_id", state.conversationId || "");
                fd.append("web_search", String(state.webSearch));
                if (thumbDataUrl) fd.append("image_preview", thumbDataUrl);
                fd.append("image", imageFile);

                fetchOpts = {
                    method: "POST",
                    headers: apiHeaders(provider),
                    body: fd,
                    signal: state.abortController.signal,
                };
            } else {
                fetchOpts = {
                    method: "POST",
                    headers: apiHeaders(provider, { "Content-Type": "application/json" }),
                    body: JSON.stringify({
                        message: text,
                        history: historyPayload,
                        provider,
                        model,
                        style: el.styleSelect.value,
                        system_prompt: state.systemPrompt,
                        conversation_id: state.conversationId || "",
                        web_search: state.webSearch,
                    }),
                    signal: state.abortController.signal,
                };
            }

            const res = await fetch("/chat/stream", fetchOpts);

            if (!res.ok) {
                const errData = await res.json().catch(() => ({}));
                assistantMsg.streaming = false;
                assistantMsg.isError = true;
                assistantMsg.code = errData.code || "error";
                assistantMsg.content = errData.error || errData.response || `Error (${res.status})`;
                renderChat();
                return;
            }

            const reader = res.body.getReader();
            const decoder = new TextDecoder();
            let sseBuffer = "";

            while (true) {
                const { value, done } = await reader.read();
                if (done) break;
                sseBuffer += decoder.decode(value, { stream: true });
                const events = sseBuffer.split("\n\n");
                sseBuffer = events.pop() || "";

                for (const evt of events) {
                    const line = evt.split("\n").find((l) => l.startsWith("data: "));
                    if (!line) continue;
                    const payload = JSON.parse(line.slice(6));

                    if (payload.type === "meta") {
                        state.conversationId = payload.conversation_id;
                    } else if (payload.type === "delta") {
                        assistantMsg.content += payload.text;
                        const b = bubbleEl();
                        if (b) renderMarkdown(b, assistantMsg.content, true);
                        el.chatScroll.scrollTop = el.chatScroll.scrollHeight;
                    } else if (payload.type === "done") {
                        assistantMsg.content = payload.text || assistantMsg.content;
                        assistantMsg.elapsedMs = payload.elapsed_ms;
                        state.conversationId = payload.conversation_id || state.conversationId;
                    } else if (payload.type === "error") {
                        assistantMsg.isError = true;
                        assistantMsg.code = payload.code;
                        assistantMsg.content = payload.error;
                    }
                }
            }

            assistantMsg.streaming = false;
            renderChat();
            loadConversations();
            loadHistoryCountOnly();
        } catch (err) {
            if (err.name !== "AbortError") {
                assistantMsg.streaming = false;
                assistantMsg.isError = true;
                assistantMsg.content = "Unable to connect to the backend server. Ensure `app.py` is running.";
                renderChat();
            }
        } finally {
            state.abortController = null;
            setStreamingUI(false);
        }
    }

    async function regenerateLastResponse() {
        if (state.isStreaming || state.chatMessages.length < 2) return;
        const last = state.chatMessages[state.chatMessages.length - 1];
        if (last.role !== "assistant") return;
        state.chatMessages.pop();
        const lastUser = state.chatMessages[state.chatMessages.length - 1];
        if (!lastUser || lastUser.role !== "user") return;
        const historyPayload = state.chatMessages
            .slice(0, -1)
            .filter((m) => !m.isError)
            .map((m) => ({ role: m.role, content: m.content }));
        renderChat();
        await streamChatCompletion(lastUser.content, historyPayload);
    }

    function exportChatTxt() {
        if (!state.chatMessages.length) return showToast("No chat messages to export.", "error");
        let content = `AbhiX AI — Chat Export (${new Date().toLocaleString()})\n${"=".repeat(50)}\n\n`;
        state.chatMessages.forEach((m) => {
            content += `${m.role === "user" ? "You" : "AbhiX AI"}:\n${m.content}\n\n`;
        });
        const blob = new Blob([content], { type: "text/plain;charset=utf-8" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = "AbhiX_AI_Chat.txt";
        a.click();
        URL.revokeObjectURL(url);
        showToast("Chat exported (.txt)!", "success");
    }

    function exportChatPdf() {
        if (!state.chatMessages.length) return showToast("No chat messages to export.", "error");
        const combined = state.chatMessages
            .map((m) => `${m.role === "user" ? "YOU" : "ABHIX AI"}:\n${m.content}`)
            .join("\n\n----------------------------------------\n\n");
        exportPdf(combined, "AbhiX AI — Chat Transcript");
    }

    // =========================================
    // VOICE TYPING
    // =========================================
    let recognition = null;
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (SpeechRec) {
        recognition = new SpeechRec();
        recognition.continuous = false;
        recognition.interimResults = false;

        recognition.onresult = (event) => {
            const transcript = event.results[0][0].transcript;
            const prefix = el.messageInput.value && !el.messageInput.value.endsWith(" ") ? " " : "";
            el.messageInput.value += prefix + transcript;
            autoResizeTextarea();
            el.micBtn.classList.remove("recording");
            showToast("Voice captured", "success");
        };
        recognition.onerror = () => {
            el.micBtn.classList.remove("recording");
            showToast("Voice recognition failed or permission denied.", "error");
        };
        recognition.onend = () => el.micBtn.classList.remove("recording");
    }

    function toggleVoice() {
        if (!recognition) return showToast("Voice typing not supported in this browser.", "error");
        if (el.micBtn.classList.contains("recording")) {
            recognition.stop();
            el.micBtn.classList.remove("recording");
        } else {
            recognition.start();
            el.micBtn.classList.add("recording");
            showToast("Listening... speak now", "info");
        }
    }

    // =========================================
    // VISION STUDIO PRO
    // =========================================
    function setImageFile(file) {
        if (!file || !file.type.startsWith("image/")) {
            return showToast("Please select a valid image file.", "error");
        }
        state.selectedFile = file;
        el.imagePreview.src = URL.createObjectURL(file);
        el.previewFileInfo.textContent = `${file.name || "pasted-image"} · ${formatBytes(file.size)}`;
        el.dropzoneEmpty.classList.add("hidden");
        el.previewWrapper.classList.add("visible");
    }

    function clearImageFile(e) {
        if (e) e.stopPropagation();
        state.selectedFile = null;
        el.imageInput.value = "";
        el.imagePreview.src = "";
        el.dropzoneEmpty.classList.remove("hidden");
        el.previewWrapper.classList.remove("visible");
    }

    async function analyzeImage() {
        if (!state.selectedFile) return showToast("Please upload or drop an image first.", "error");
        const customPrompt = el.visionCustomPrompt.value.trim();
        if (state.visionMode === "custom" && !customPrompt) {
            showToast("Enter your custom question for the image.", "error");
            el.visionCustomPrompt.focus();
            return;
        }

        el.analyzeImageBtn.disabled = true;
        el.visionEmptyState.classList.add("hidden");
        el.imageResult.innerHTML = "";
        el.visionResultActions.classList.remove("visible");
        el.imgLoader.classList.add("visible");
        el.visionScanLaser?.classList.add("active");

        const fd = new FormData();
        fd.append("image", state.selectedFile);
        fd.append("mode", state.visionMode);
        fd.append("custom_prompt", customPrompt);
        fd.append("provider", state.activeProvider);
        fd.append("model", el.visionModelSelect.value);

        try {
            const res = await fetch("/predict", {
                method: "POST",
                headers: apiHeaders(state.activeProvider),
                body: fd,
            });
            const data = await res.json();
            if (!res.ok) {
                renderMarkdown(el.imageResult, `**Error:** ${data.result || data.error || "Analysis failed."}`);
                if (data.code === "auth_error") {
                    const fixBtn = document.createElement("button");
                    fixBtn.type = "button";
                    fixBtn.className = "inline-fix-btn";
                    fixBtn.textContent = "Connect API Key";
                    fixBtn.onclick = () => openSettings();
                    el.imageResult.appendChild(fixBtn);
                }
                showToast("Vision analysis failed", "error");
            } else {
                state.lastVisionResult = data.result;
                renderMarkdown(el.imageResult, data.result);
                el.visionResultMeta.textContent = `Analyzed with ${data.model || el.visionModelSelect.value} · Mode: ${state.visionMode}`;
                el.visionResultActions.classList.add("visible");
                showToast("Image analysis complete!", "success");
                loadHistoryCountOnly();
            }
        } catch {
            el.imageResult.textContent = "Unable to connect to the backend server.";
            showToast("Backend connection error", "error");
        } finally {
            el.visionScanLaser?.classList.remove("active");
            el.imgLoader.classList.remove("visible");
            el.analyzeImageBtn.disabled = false;
        }
    }

    // =========================================
    // SAVED OUTPUTS (HISTORY)
    // =========================================
    async function loadHistoryCountOnly() {
        try {
            const res = await fetch("/history");
            const data = await res.json();
            state.historyItems = Array.isArray(data) ? data : [];
            el.historyCountBadge.textContent = state.historyItems.length;
        } catch {
            // ignore
        }
    }

    async function loadHistory() {
        await loadHistoryCountOnly();
        renderHistoryGrid();
    }

    function renderHistoryGrid() {
        const query = el.historySearchInput.value.trim().toLowerCase();
        const items = state.historyItems.filter((item) => !query || item.result.toLowerCase().includes(query));

        el.historyGrid.innerHTML = "";
        if (!items.length) {
            el.historyGrid.innerHTML = `
                <div class="empty-state" style="grid-column: 1 / -1; padding: 48px 16px;">
                    <h3>No saved outputs found</h3>
                    <p>${query ? "Try a different keyword." : "Your AI responses and image analyses appear here automatically."}</p>
                </div>`;
            return;
        }

        items.forEach((item, idx) => {
            const card = document.createElement("div");
            card.className = "history-card";
            card.style.animationDelay = `${Math.min(idx * 35, 350)}ms`;
            card.onclick = () => openHistoryModal(item);
            attachTilt3D(card, 6);

            const top = document.createElement("div");
            top.className = "history-card-top";
            top.innerHTML = `<span>#${item.id}</span><span>${item.timestamp || ""}</span>`;

            const snippet = document.createElement("div");
            snippet.className = "history-card-snippet";
            snippet.textContent = item.result.replace(/[#*`>_]/g, "").slice(0, 240);

            const actions = document.createElement("div");
            actions.className = "history-card-actions";

            const copyBtn = document.createElement("button");
            copyBtn.type = "button";
            copyBtn.className = "chip-btn";
            copyBtn.textContent = "Copy";
            copyBtn.onclick = (e) => {
                e.stopPropagation();
                navigator.clipboard.writeText(item.result);
                showToast("Copied entry!", "success");
            };

            const delBtn = document.createElement("button");
            delBtn.type = "button";
            delBtn.className = "chip-btn danger";
            delBtn.textContent = "Delete";
            delBtn.onclick = async (e) => {
                e.stopPropagation();
                await fetch(`/history/${item.id}`, { method: "DELETE" });
                showToast("Entry deleted", "info");
                loadHistory();
            };

            actions.append(copyBtn, delBtn);
            card.append(top, snippet, actions);
            el.historyGrid.appendChild(card);
        });
    }

    function openHistoryModal(item) {
        state.activeHistoryItem = item;
        el.historyModalTimestamp.textContent = `Entry #${item.id} · ${item.timestamp || ""}`;
        renderMarkdown(el.historyModalBody, item.result);
        el.historyModal.classList.add("open");
    }

    function closeHistoryModal() {
        el.historyModal.classList.remove("open");
        state.activeHistoryItem = null;
    }

    // =========================================
    // EVENT BINDINGS
    // =========================================
    function bindEvents() {
        el.sidebarToggleBtn.addEventListener("click", () => el.sidebar.classList.toggle("collapsed"));
        el.mobileMenuBtn.addEventListener("click", () => {
            el.sidebar.classList.add("mobile-open");
            el.sidebarBackdrop.classList.add("open");
        });
        el.sidebarBackdrop.addEventListener("click", closeMobileSidebar);
        el.brandHomeBtn.addEventListener("click", () => switchView("chat"));

        el.navItems.forEach((btn) => btn.addEventListener("click", () => switchView(btn.dataset.view)));
        el.newChatBtn.addEventListener("click", () => startNewChat(false));
        el.themeToggleBtn.addEventListener("click", toggleTheme);

        el.providerSelect.addEventListener("change", () => {
            state.activeProvider = el.providerSelect.value;
            localStorage.setItem("abhix_ai_provider", state.activeProvider);
            populateModelsForProvider(state.activeProvider);
            updateKeyIndicators();
            if (!isProviderConfigured(state.activeProvider)) {
                openSettings(state.activeProvider);
            }
        });

        // Quick-start cards
        document.querySelectorAll(".prompt-card").forEach((card) => {
            card.addEventListener("click", () => {
                if (card.dataset.action === "attach") {
                    el.chatImageInput.click();
                    return;
                }
                if (card.dataset.prompt) sendMessage(card.dataset.prompt);
            });
        });

        // Chat composer
        el.messageInput.addEventListener("input", autoResizeTextarea);
        el.messageInput.addEventListener("keydown", (e) => {
            if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                sendMessage();
            }
        });
        el.sendBtn.addEventListener("click", () => sendMessage());
        el.micBtn.addEventListener("click", toggleVoice);

        el.webSearchToggleBtn.addEventListener("click", () => {
            state.webSearch = !state.webSearch;
            el.webSearchToggleBtn.classList.toggle("active", state.webSearch);
            el.webSearchToggleBtn.setAttribute("aria-pressed", String(state.webSearch));
            showToast(state.webSearch ? "Live Web Search enabled" : "Live Web Search off", "info");
        });

        el.chatAttachBtn.addEventListener("click", () => el.chatImageInput.click());
        el.chatImageInput.addEventListener("change", (e) => {
            if (e.target.files?.[0]) setChatAttachment(e.target.files[0]);
        });
        el.removeChatAttachBtn.addEventListener("click", clearChatAttachment);

        // Paste image directly in chat OR vision
        document.addEventListener("paste", (e) => {
            const items = e.clipboardData?.items || [];
            for (const item of items) {
                if (item.type.startsWith("image/")) {
                    const file = item.getAsFile();
                    if (!file) break;
                    if (state.currentView === "chat") {
                        setChatAttachment(file);
                        showToast("Image attached to chat", "success");
                    } else if (state.currentView === "vision") {
                        setImageFile(file);
                        showToast("Image pasted in Vision Studio", "success");
                    }
                    break;
                }
            }
        });

        // Exports
        el.exportTxtBtn.addEventListener("click", exportChatTxt);
        el.exportPdfBtn.addEventListener("click", exportChatPdf);

        // Vision Studio
        el.dropzone.addEventListener("click", () => el.imageInput.click());
        el.imageInput.addEventListener("change", (e) => {
            if (e.target.files?.[0]) setImageFile(e.target.files[0]);
        });
        el.dropzone.addEventListener("dragover", (e) => {
            e.preventDefault();
            el.dropzone.classList.add("dragover");
        });
        el.dropzone.addEventListener("dragleave", () => el.dropzone.classList.remove("dragover"));
        el.dropzone.addEventListener("drop", (e) => {
            e.preventDefault();
            el.dropzone.classList.remove("dragover");
            if (e.dataTransfer.files?.[0]) setImageFile(e.dataTransfer.files[0]);
        });
        el.removeImageBtn.addEventListener("click", clearImageFile);

        el.modePills.querySelectorAll(".mode-pill").forEach((pill) => {
            pill.addEventListener("click", () => {
                el.modePills.querySelectorAll(".mode-pill").forEach((p) => p.classList.remove("active"));
                pill.classList.add("active");
                state.visionMode = pill.dataset.mode;
                if (state.visionMode === "custom") el.visionCustomPrompt.focus();
            });
        });

        el.analyzeImageBtn.addEventListener("click", analyzeImage);
        el.copyVisionBtn.addEventListener("click", () => {
            if (!state.lastVisionResult) return;
            navigator.clipboard.writeText(state.lastVisionResult);
            showToast("Analysis copied!", "success");
        });
        el.pdfVisionBtn.addEventListener("click", () => exportPdf(state.lastVisionResult, "AbhiX AI — Vision Report"));
        el.continueInChatBtn.addEventListener("click", () => {
            if (!state.lastVisionResult) return;
            state.conversationId = null;
            state.chatMessages = [
                {
                    role: "assistant",
                    content: `Here is the image analysis from Vision Studio:\n\n${state.lastVisionResult}`,
                },
            ];
            renderChat();
            switchView("chat");
            el.messageInput.focus();
        });

        // History View
        el.historySearchInput.addEventListener("input", renderHistoryGrid);
        el.refreshHistoryBtn.addEventListener("click", () => {
            loadHistory();
            showToast("Refreshed", "info");
        });
        el.clearDbHistoryBtn.addEventListener("click", async () => {
            if (!confirm("Delete all saved outputs?")) return;
            await fetch("/history", { method: "DELETE" });
            showToast("Saved outputs cleared", "info");
            loadHistory();
        });

        // Settings Modal
        el.openSettingsBtn.addEventListener("click", () => openSettings());
        el.tokenStatusBtn.addEventListener("click", () => openSettings());
        el.closeSettingsBtn.addEventListener("click", closeSettings);
        el.cancelSettingsBtn.addEventListener("click", closeSettings);
        el.saveSettingsBtn.addEventListener("click", saveSettings);
        el.testKeyBtn.addEventListener("click", testProviderKey);
        el.settingsProviderTabs.querySelectorAll(".provider-tab").forEach((tab) => {
            tab.addEventListener("click", () => selectSettingsProvider(tab.dataset.provider));
        });
        el.settingsModal.addEventListener("click", (e) => {
            if (e.target === el.settingsModal) closeSettings();
        });

        // History Modal
        el.closeHistoryModalBtn.addEventListener("click", closeHistoryModal);
        el.historyModal.addEventListener("click", (e) => {
            if (e.target === el.historyModal) closeHistoryModal();
        });
        el.historyModalCopyBtn.addEventListener("click", () => {
            if (!state.activeHistoryItem) return;
            navigator.clipboard.writeText(state.activeHistoryItem.result);
            showToast("Copied!", "success");
        });
        el.historyModalPdfBtn.addEventListener("click", () => {
            if (!state.activeHistoryItem) return;
            exportPdf(state.activeHistoryItem.result, `AbhiX AI — Entry #${state.activeHistoryItem.id}`);
        });
        el.historyModalChatBtn.addEventListener("click", () => {
            if (!state.activeHistoryItem) return;
            state.conversationId = null;
            state.chatMessages = [{ role: "assistant", content: state.activeHistoryItem.result }];
            closeHistoryModal();
            renderChat();
            switchView("chat");
        });
    }

    // =========================================
    // 3D INTERACTIVE TILT & NEURAL ENGINE
    // =========================================
    function attachTilt3D(card, maxTilt = 8) {
        if (!card || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
        card.addEventListener("mousemove", (e) => {
            const rect = card.getBoundingClientRect();
            const px = (e.clientX - rect.left) / rect.width;
            const py = (e.clientY - rect.top) / rect.height;
            const rotY = (px - 0.5) * (maxTilt * 2);
            const rotX = (0.5 - py) * (maxTilt * 2);
            card.style.setProperty("--mx", `${(px * 100).toFixed(1)}%`);
            card.style.setProperty("--my", `${(py * 100).toFixed(1)}%`);
            card.style.transform = `perspective(900px) rotateX(${rotX.toFixed(2)}deg) rotateY(${rotY.toFixed(2)}deg) translateY(-3px)`;
        });
        card.addEventListener("mouseleave", () => {
            card.style.transform = "";
        });
    }

    function init3DExperience() {
        const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        document.querySelectorAll(".prompt-card").forEach((card) => attachTilt3D(card, 7));

        if (!reduced && el.heroCore3d) {
            document.addEventListener("mousemove", (e) => {
                if (state.currentView !== "chat" || state.chatMessages.length > 0) return;
                const cx = window.innerWidth / 2;
                const cy = window.innerHeight / 2;
                const dx = (e.clientX - cx) / cx;
                const dy = (e.clientY - cy) / cy;
                el.heroCore3d.style.transform = `perspective(800px) rotateY(${(dx * 16).toFixed(1)}deg) rotateX(${(-dy * 16).toFixed(1)}deg)`;
            });
        }

        const canvas = el.neuralBgCanvas;
        if (!canvas || reduced) return;
        const ctx = canvas.getContext("2d");
        if (!ctx) return;

        let width = 0;
        let height = 0;
        let mouseX = 0;
        let mouseY = 0;

        function resize() {
            const dpr = Math.min(window.devicePixelRatio || 1, 2);
            width = window.innerWidth;
            height = window.innerHeight;
            canvas.width = Math.floor(width * dpr);
            canvas.height = Math.floor(height * dpr);
            ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        }
        resize();
        window.addEventListener("resize", resize);

        window.addEventListener("mousemove", (e) => {
            mouseX = (e.clientX / Math.max(width, 1) - 0.5) * 2;
            mouseY = (e.clientY / Math.max(height, 1) - 0.5) * 2;
        });

        // 3D particle nodes in space [-1, 1] cube projected with perspective
        const COUNT = 58;
        const nodes = Array.from({ length: COUNT }, (_, i) => ({
            x: (Math.random() - 0.5) * 1.9,
            y: (Math.random() - 0.5) * 1.9,
            z: Math.random() * 1.6 + 0.25,
            vx: (Math.random() - 0.5) * 0.0009,
            vy: (Math.random() - 0.5) * 0.0009,
            vz: (Math.random() - 0.5) * 0.0008,
            hue: i % 2 === 0 ? "34, 211, 238" : "139, 92, 246",
        }));

        let rotY = 0;
        let rotX = 0;

        function frame() {
            ctx.clearRect(0, 0, width, height);
            const isLight = document.body.classList.contains("light");
            const cx = width / 2;
            const cy = height / 2;
            const scale = Math.min(width, height) * 0.65;

            rotY += (mouseX * 0.22 - rotY) * 0.04 + 0.0012;
            rotX += (mouseY * 0.16 - rotX) * 0.04;

            const cosY = Math.cos(rotY);
            const sinY = Math.sin(rotY);
            const cosX = Math.cos(rotX);
            const sinX = Math.sin(rotX);

            const projected = [];

            for (const p of nodes) {
                p.x += p.vx;
                p.y += p.vy;
                p.z += p.vz;
                if (p.x > 1 || p.x < -1) p.vx *= -1;
                if (p.y > 1 || p.y < -1) p.vy *= -1;
                if (p.z > 1.9 || p.z < 0.25) p.vz *= -1;

                // Rotate around Y and X around center z=1.05
                const dz = p.z - 1.05;
                const x1 = p.x * cosY - dz * sinY;
                const z1 = p.x * sinY + dz * cosY;
                const y2 = p.y * cosX - z1 * sinX;
                const z2 = p.y * sinX + z1 * cosX + 1.15;

                const depth = Math.max(0.25, z2);
                const factor = 1.15 / depth;
                const sx = cx + x1 * scale * factor;
                const sy = cy + y2 * scale * factor;
                const radius = Math.max(1.1, 2.8 * factor);
                const alpha = Math.min(0.85, Math.max(0.15, (1.9 - depth) * 0.55));

                projected.push({ sx, sy, radius, alpha, hue: p.hue });
            }

            // Neural links between close 3D nodes
            const maxDist = Math.min(width, height) * 0.16;
            for (let i = 0; i < projected.length; i++) {
                const a = projected[i];
                for (let j = i + 1; j < projected.length; j++) {
                    const b = projected[j];
                    const dx = a.sx - b.sx;
                    const dy = a.sy - b.sy;
                    const dist = Math.hypot(dx, dy);
                    if (dist < maxDist) {
                        const lineAlpha = (1 - dist / maxDist) * (isLight ? 0.16 : 0.22);
                        ctx.strokeStyle = `rgba(99, 102, 241, ${lineAlpha.toFixed(3)})`;
                        ctx.lineWidth = 1;
                        ctx.beginPath();
                        ctx.moveTo(a.sx, a.sy);
                        ctx.lineTo(b.sx, b.sy);
                        ctx.stroke();
                    }
                }
            }

            // Glowing particles
            for (const pt of projected) {
                ctx.fillStyle = `rgba(${pt.hue}, ${(pt.alpha * (isLight ? 0.65 : 0.9)).toFixed(3)})`;
                ctx.beginPath();
                ctx.arc(pt.sx, pt.sy, pt.radius, 0, Math.PI * 2);
                ctx.fill();
            }

            requestAnimationFrame(frame);
        }

        requestAnimationFrame(frame);
    }

    // =========================================
    // INIT
    // =========================================
    initTheme();
    bindEvents();
    init3DExperience();
    refreshApiStatus();
    loadConversations();
    loadHistoryCountOnly();
})();
