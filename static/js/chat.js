/* Real-time Team Chat: WebSocket reconnect + Any-file upload & Drag-and-Drop */
(function () {
  const root = document.getElementById("chat-root");
  if (!root) return;

  const slug = root.dataset.channelSlug;
  const messagesEl = document.getElementById("chat-messages");
  const formEl = document.getElementById("chat-form");
  const textEl = document.getElementById("chat-input");
  const fileEl = document.getElementById("chat-file-input");
  const attachBtn = document.getElementById("chat-attach-btn");
  const previewEl = document.getElementById("chat-file-preview");
  const sendBtn = document.getElementById("chat-send-btn");
  const statusEl = document.getElementById("ws-status-badge");
  const errorEl = document.getElementById("chat-error-bar");

  const renderedIds = new Set();
  document.querySelectorAll("[data-message-id]").forEach((el) => {
    renderedIds.add(el.dataset.messageId);
  });

  function scrollToBottom() {
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }
  scrollToBottom();

  function formatBytes(bytes) {
    if (!bytes) return "0 B";
    const units = ["B", "KB", "MB", "GB"];
    let val = bytes;
    let i = 0;
    while (val >= 1024 && i < units.length - 1) {
      val /= 1024;
      i += 1;
    }
    return i === 0 ? `${Math.round(val)} ${units[i]}` : `${val.toFixed(1)} ${units[i]}`;
  }

  function escapeHtml(str) {
    const div = document.createElement("div");
    div.textContent = str || "";
    return div.innerHTML;
  }

  function formatTime(iso) {
    try {
      const d = new Date(iso);
      return d.toLocaleTimeString("th-TH", { hour: "2-digit", minute: "2-digit" });
    } catch {
      return "";
    }
  }

  function renderMessage(msg) {
    if (!msg || renderedIds.has(msg.id)) return;
    renderedIds.add(msg.id);

    const empty = document.getElementById("chat-empty-state");
    if (empty) empty.remove();

    const item = document.createElement("article");
    item.className = "chat-item";
    item.dataset.messageId = msg.id;

    let fileHtml = "";
    if (msg.file) {
      const f = msg.file;
      fileHtml = `
        <div class="file-card">
          <div class="file-card-icon" aria-hidden="true">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">
              <path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/>
            </svg>
          </div>
          <div class="file-card-info">
            <div class="file-card-name" title="${escapeHtml(f.original_name)}">${escapeHtml(f.original_name)}</div>
            <div class="file-card-meta">
              <span>${formatBytes(f.size_bytes)}</span>
              <a href="${escapeHtml(f.download_url)}" class="btn-ghost" style="padding:2px 6px;border-radius:4px;font-size:12px;text-decoration:none;color:var(--accent);">ดาวน์โหลด</a>
            </div>
          </div>
        </div>
      `;
    }

    item.innerHTML = `
      <div class="chat-meta">
        <span class="chat-sender">${escapeHtml(msg.sender_name)}</span>
        <time class="chat-time">${formatTime(msg.created_at)}</time>
      </div>
      ${msg.content ? `<p class="chat-text">${escapeHtml(msg.content)}</p>` : ""}
      ${fileHtml}
    `;
    messagesEl.appendChild(item);
    scrollToBottom();
  }

  function showError(text) {
    if (!errorEl) return;
    errorEl.textContent = text;
    errorEl.style.display = text ? "block" : "none";
  }

  function updateSelectedFilePreview() {
    const file = fileEl.files && fileEl.files[0];
    if (!file) {
      previewEl.style.display = "none";
      previewEl.innerHTML = "";
      return;
    }
    previewEl.style.display = "flex";
    previewEl.innerHTML = `
      <span class="badge badge-accent">${escapeHtml(file.name)} (${formatBytes(file.size)})</span>
      <button type="button" id="clear-file-btn" class="btn-ghost" style="padding:2px 8px;border:none;border-radius:6px;cursor:pointer;font-size:12px;">ลบออก</button>
    `;
    const clr = document.getElementById("clear-file-btn");
    if (clr) {
      clr.addEventListener("click", () => {
        fileEl.value = "";
        updateSelectedFilePreview();
      });
    }
  }

  if (attachBtn) {
    attachBtn.addEventListener("click", () => fileEl.click());
  }
  fileEl.addEventListener("change", updateSelectedFilePreview);

  // Drag & drop ANY file type onto chat pane
  ["dragenter", "dragover"].forEach((evt) => {
    root.addEventListener(evt, (e) => {
      e.preventDefault();
      root.classList.add("drop-active");
    });
  });
  ["dragleave", "drop"].forEach((evt) => {
    root.addEventListener(evt, (e) => {
      e.preventDefault();
      root.classList.remove("drop-active");
    });
  });
  root.addEventListener("drop", (e) => {
    if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      fileEl.files = e.dataTransfer.files;
      updateSelectedFilePreview();
    }
  });

  // Send message (+ optional file)
  formEl.addEventListener("submit", async function (e) {
    e.preventDefault();
    showError("");

    const sender = window.TeamHub ? window.TeamHub.getNickname() : "";
    if (!sender) {
      if (window.TeamHub) window.TeamHub.openNicknameModal();
      return;
    }

    const content = (textEl.value || "").trim();
    const file = fileEl.files && fileEl.files[0];
    if (!content && !file) return;

    const formData = new FormData();
    formData.append("sender_name", sender);
    formData.append("content", content);
    if (file) formData.append("file", file);

    sendBtn.disabled = true;
    try {
      const resp = await fetch(`/api/chat/channels/${encodeURIComponent(slug)}/messages/`, {
        method: "POST",
        body: formData,
      });
      const data = await resp.json();
      if (!resp.ok) {
        showError(data.error || "ส่งข้อความไม่สำเร็จ");
        return;
      }
      renderMessage(data);
      textEl.value = "";
      fileEl.value = "";
      updateSelectedFilePreview();
      textEl.focus();
    } catch {
      showError("เชื่อมต่อเซิร์ฟเวอร์ไม่สำเร็จ กรุณาลองใหม่");
    } finally {
      sendBtn.disabled = false;
    }
  });

  // Enter to send, Shift+Enter for newline
  textEl.addEventListener("keydown", function (e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      formEl.requestSubmit();
    }
  });

  // WebSocket with Ticket + Exponential Backoff
  let ws = null;
  let retryDelay = 1000;
  let pingTimer = null;

  function setWsStatus(state) {
    if (!statusEl) return;
    if (state === "connected") {
      statusEl.className = "badge badge-success";
      statusEl.textContent = "เชื่อมต่อสดแล้ว";
    } else if (state === "connecting") {
      statusEl.className = "badge badge-neutral";
      statusEl.textContent = "กำลังเชื่อมต่อ...";
    } else {
      statusEl.className = "badge badge-warning";
      statusEl.textContent = "กำลังเชื่อมใหม่...";
    }
  }

  async function connectWebSocket() {
    setWsStatus("connecting");
    try {
      const sender = window.TeamHub ? window.TeamHub.getNickname() : "";
      const tResp = await fetch("/api/ws-ticket/", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ channel: slug, sender_name: sender }),
      });
      if (!tResp.ok) throw new Error("ticket failed");
      const { ticket } = await tResp.json();

      const scheme = window.location.protocol === "https:" ? "wss" : "ws";
      const wsUrl = `${scheme}://${window.location.host}/ws/chat/${encodeURIComponent(slug)}/?ticket=${encodeURIComponent(ticket)}`;
      ws = new WebSocket(wsUrl);

      ws.addEventListener("open", () => {
        retryDelay = 1000;
        setWsStatus("connected");
        if (pingTimer) clearInterval(pingTimer);
        pingTimer = setInterval(() => {
          if (ws && ws.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify({ type: "ping" }));
          }
        }, 25000);
      });

      ws.addEventListener("message", (evt) => {
        try {
          const payload = JSON.parse(evt.data);
          if (payload.type === "message" && payload.data) {
            renderMessage(payload.data);
          }
        } catch {
          // ignore non-json frames
        }
      });

      ws.addEventListener("close", () => {
        if (pingTimer) clearInterval(pingTimer);
        setWsStatus("reconnecting");
        setTimeout(connectWebSocket, retryDelay);
        retryDelay = Math.min(retryDelay * 2, 15000);
      });
    } catch {
      setWsStatus("reconnecting");
      setTimeout(connectWebSocket, retryDelay);
      retryDelay = Math.min(retryDelay * 2, 15000);
    }
  }

  connectWebSocket();
})();
