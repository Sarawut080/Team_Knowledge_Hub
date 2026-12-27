/* Conversational Ask AI: Multi-turn SSE Streaming + File Attach + Collapsible Citations */
(function () {
  const workspace = document.getElementById("ask-workspace");
  const formEl = document.getElementById("ask-form");
  if (!workspace || !formEl) return;

  const threadEl = document.getElementById("ask-thread");
  const threadInner = document.getElementById("ask-thread-inner");
  const inputEl = document.getElementById("ask-input");
  const fileEl = document.getElementById("ask-file-input");
  const attachBtn = document.getElementById("ask-attach-btn");
  const filePreviewEl = document.getElementById("ask-file-preview");
  const sourceSelect = document.getElementById("ask-source-select");
  const sendBtn = document.getElementById("ask-submit-btn");
  const stopBtn = document.getElementById("ask-stop-btn");
  const statusEl = document.getElementById("ask-status");

  let activeThreadId = workspace.dataset.threadId || "";
  let controller = null;

  function escapeHtml(str) {
    const div = document.createElement("div");
    div.textContent = str || "";
    return div.innerHTML;
  }

  function renderMarkdown(text) {
    const safe = escapeHtml(text);
    return safe
      .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
      .replace(/\[(\d+)\]/g, '<span class="badge badge-accent" style="padding:1px 6px;font-size:11px;margin:0 1px;">[$1]</span>')
      .replace(/\n/g, "<br>");
  }

  function scrollToBottom() {
    if (threadEl) threadEl.scrollTop = threadEl.scrollHeight;
  }

  if (workspace.classList.contains("has-messages")) {
    document.querySelectorAll("[data-raw-md]").forEach((el) => {
      el.innerHTML = renderMarkdown(el.dataset.rawMd || "");
    });
    scrollToBottom();
  }

  // Auto-resize textarea
  function autoResize() {
    inputEl.style.height = "auto";
    inputEl.style.height = Math.min(inputEl.scrollHeight, 180) + "px";
  }
  inputEl.addEventListener("input", autoResize);

  // Enter to send, Shift+Enter for newline
  inputEl.addEventListener("keydown", function (e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      formEl.requestSubmit();
    }
  });

  // Starter prompt chips
  document.querySelectorAll(".prompt-chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      inputEl.value = chip.dataset.prompt || chip.textContent.trim();
      autoResize();
      formEl.requestSubmit();
    });
  });

  // File attach preview
  if (attachBtn && fileEl) {
    attachBtn.addEventListener("click", () => fileEl.click());
    fileEl.addEventListener("change", updateFilePreview);
  }

  function updateFilePreview() {
    const file = fileEl && fileEl.files && fileEl.files[0];
    if (!file) {
      filePreviewEl.style.display = "none";
      filePreviewEl.innerHTML = "";
      return;
    }
    filePreviewEl.style.display = "flex";
    filePreviewEl.innerHTML = `
      <span class="badge badge-accent">${escapeHtml(file.name)}</span>
      <button type="button" id="ask-clear-file" class="ask-action-pill" style="padding:2px 8px;">ลบออก</button>
    `;
    const clr = document.getElementById("ask-clear-file");
    if (clr) {
      clr.addEventListener("click", () => {
        fileEl.value = "";
        updateFilePreview();
      });
    }
  }

  function ensureConversationLayout() {
    workspace.classList.remove("is-empty");
    workspace.classList.add("has-messages");
  }

  function appendUserTurn(text) {
    const wrap = document.createElement("div");
    wrap.className = "ask-turn-user";
    wrap.innerHTML = `<div class="ask-bubble-user">${escapeHtml(text)}</div>`;
    threadInner.appendChild(wrap);
    scrollToBottom();
  }

  function appendAssistantTurn() {
    const wrap = document.createElement("div");
    wrap.className = "ask-turn-ai";
    wrap.innerHTML = `
      <div class="ask-ai-avatar" aria-hidden="true">
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">
          <path d="M9.937 15.5A2 2 0 0 0 8.5 14.063l-6.135-1.582a.5.5 0 0 1 0-.962L8.5 9.936A2 2 0 0 0 9.937 8.5l1.582-6.135a.5.5 0 0 1 .963 0L14.063 8.5A2 2 0 0 0 15.5 9.937l6.135 1.581a.5.5 0 0 1 0 .964L15.5 14.063a2 2 0 0 0-1.437 1.437l-1.582 6.135a.5.5 0 0 1-.963 0z"/>
        </svg>
      </div>
      <div class="ask-ai-content">
        <div class="prose ask-answer-stream" style="color:var(--ink-secondary);">กำลังคิดคำตอบ...</div>
        <div class="ask-ai-actions" style="display:none;"></div>
        <div class="ask-citations-slot"></div>
      </div>
    `;
    threadInner.appendChild(wrap);
    scrollToBottom();
    return {
      answerEl: wrap.querySelector(".ask-answer-stream"),
      actionsEl: wrap.querySelector(".ask-ai-actions"),
      citationsSlot: wrap.querySelector(".ask-citations-slot"),
    };
  }

  function renderCollapsibleCitations(slot, citations) {
    slot.innerHTML = "";
    if (!citations || citations.length === 0) return;

    const details = document.createElement("details");
    details.className = "citation-details";
    const cardsHtml = citations
      .map((c) => {
        const linkHtml = c.source_url
          ? `<a href="${escapeHtml(c.source_url)}" target="_blank" rel="noopener" style="color:var(--accent-ink);text-decoration:none;">เปิดต้นฉบับ</a>`
          : "";
        return `
          <div class="citation-card">
            <div class="citation-head">
              <span>[${c.index}] ${escapeHtml(c.title)}</span>
              <span style="display:flex;align-items:center;gap:8px;font-weight:400;color:var(--ink-muted);font-size:12px;">
                <span>อัปเดต ${escapeHtml(c.updated_at)}</span>
                ${linkHtml}
              </span>
            </div>
            <p class="citation-snippet">${escapeHtml(c.snippet)}</p>
          </div>
        `;
      })
      .join("");

    details.innerHTML = `
      <summary class="citation-summary">
        <span>แหล่งอ้างอิง (${citations.length})</span>
        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="m6 9 6 6 6-6"/></svg>
      </summary>
      <div class="citation-list">${cardsHtml}</div>
    `;
    slot.appendChild(details);
  }

  function addCopyAction(actionsEl, rawText) {
    actionsEl.style.display = "flex";
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "ask-action-pill";
    btn.textContent = "คัดลอก";
    btn.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(rawText);
        btn.textContent = "คัดลอกแล้ว";
        setTimeout(() => { btn.textContent = "คัดลอก"; }, 1800);
      } catch {
        // ignore clipboard error
      }
    });
    actionsEl.appendChild(btn);
  }

  function addThreadToSidebar(threadId, title) {
    const list = document.getElementById("sidebar-thread-list");
    if (!list || list.querySelector(`[data-thread-row="${threadId}"]`)) return;
    const empty = document.getElementById("sidebar-thread-empty");
    if (empty) empty.remove();
    list.querySelectorAll(".hub-thread-row").forEach((r) => r.classList.remove("is-active"));
    const row = document.createElement("div");
    row.className = "hub-thread-row is-active";
    row.dataset.threadRow = threadId;
    row.innerHTML = `
      <a href="/ask/?thread=${encodeURIComponent(threadId)}" class="hub-thread-link" title="${escapeHtml(title)}">${escapeHtml(title)}</a>
      <button type="button" class="hub-thread-del" data-delete-thread="${escapeHtml(threadId)}" aria-label="ลบประวัติแชทนี้">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75"><path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/></svg>
      </button>
    `;
    list.prepend(row);
  }

  function setBusy(busy, statusText) {
    sendBtn.style.display = busy ? "none" : "inline-flex";
    stopBtn.style.display = busy ? "inline-flex" : "none";
    statusEl.textContent = statusText || "";
  }

  stopBtn.addEventListener("click", () => {
    if (controller) {
      controller.abort();
      controller = null;
    }
    setBusy(false, "");
  });

  formEl.addEventListener("submit", async function (e) {
    e.preventDefault();
    const question = (inputEl.value || "").trim();
    const file = fileEl && fileEl.files && fileEl.files[0];
    if (!question && !file) return;

    if (controller) controller.abort();
    controller = new AbortController();

    ensureConversationLayout();
    const displayText = file ? `${question ? question + "\n" : ""}[แนบไฟล์: ${file.name}]` : question;
    appendUserTurn(displayText);

    inputEl.value = "";
    autoResize();
    if (fileEl) fileEl.value = "";
    updateFilePreview();

    const turnEls = appendAssistantTurn();
    setBusy(true, "กำลังค้นข้อมูล...");

    let accumulated = "";
    try {
      const sender = window.TeamHub ? window.TeamHub.getNickname() : "สมาชิกทีม";
      let fetchOpts;
      if (file) {
        const fd = new FormData();
        fd.append("question", question);
        fd.append("source_filter", sourceSelect ? sourceSelect.value : "");
        fd.append("thread_id", activeThreadId);
        fd.append("sender_name", sender);
        fd.append("stream", "true");
        fd.append("file", file);
        fetchOpts = { method: "POST", body: fd, signal: controller.signal };
      } else {
        fetchOpts = {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            question,
            source_filter: sourceSelect ? sourceSelect.value : "",
            thread_id: activeThreadId,
            sender_name: sender,
            stream: true,
          }),
          signal: controller.signal,
        };
      }

      const resp = await fetch("/api/rag/ask/", fetchOpts);
      if (!resp.ok || !resp.body) {
        turnEls.answerEl.style.color = "var(--danger)";
        turnEls.answerEl.textContent = "ไม่สามารถค้นข้อมูลได้ กรุณาลองใหม่";
        setBusy(false, "");
        return;
      }

      const reader = resp.body.getReader();
      const decoder = new TextDecoder("utf-8");
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        const frames = buffer.split("\n\n");
        buffer = frames.pop() || "";

        for (const frame of frames) {
          const lines = frame.split("\n");
          let eventName = "message";
          let dataStr = "";
          for (const ln of lines) {
            if (ln.startsWith("event:")) eventName = ln.slice(6).trim();
            if (ln.startsWith("data:")) dataStr += ln.slice(5).trim();
          }
          if (!dataStr) continue;
          const payload = JSON.parse(dataStr);

          if (eventName === "thread" && payload.thread_id) {
            activeThreadId = payload.thread_id;
            workspace.dataset.threadId = activeThreadId;
            window.history.replaceState({}, "", `/ask/?thread=${encodeURIComponent(activeThreadId)}`);
            addThreadToSidebar(activeThreadId, payload.title || question);
          } else if (eventName === "meta") {
            setBusy(true, "");
          } else if (eventName === "token") {
            if (!accumulated) {
              turnEls.answerEl.style.color = "var(--ink-primary)";
            }
            accumulated += payload.text || "";
            turnEls.answerEl.innerHTML = renderMarkdown(accumulated);
            scrollToBottom();
          } else if (eventName === "citations") {
            renderCollapsibleCitations(turnEls.citationsSlot, payload.citations || []);
            scrollToBottom();
          }
        }
      }

      if (accumulated) {
        addCopyAction(turnEls.actionsEl, accumulated);
      }
      setBusy(false, "");
    } catch (err) {
      if (err.name !== "AbortError") {
        turnEls.answerEl.style.color = "var(--danger)";
        turnEls.answerEl.textContent = "เชื่อมต่อไม่สำเร็จ กรุณาลองใหม่";
      }
      setBusy(false, "");
    } finally {
      controller = null;
    }
  });
})();
