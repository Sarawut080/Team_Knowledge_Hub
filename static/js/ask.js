/* Ask AI Streaming SSE Client with Abort button & Inline Citation Cards */
(function () {
  const formEl = document.getElementById("ask-form");
  if (!formEl) return;

  const inputEl = document.getElementById("ask-input");
  const askBtn = document.getElementById("ask-submit-btn");
  const stopBtn = document.getElementById("ask-stop-btn");
  const statusEl = document.getElementById("ask-status");
  const resultCard = document.getElementById("ask-result-card");
  const answerEl = document.getElementById("ask-answer-body");
  const providerEl = document.getElementById("ask-provider-badge");
  const citationsWrap = document.getElementById("ask-citations-wrap");
  const citationsList = document.getElementById("ask-citations-list");

  let activeFilter = "";
  let controller = null;

  document.querySelectorAll(".filter-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".filter-pill").forEach((b) => b.classList.remove("is-active"));
      btn.classList.add("is-active");
      activeFilter = btn.dataset.source || "";
    });
  });

  document.querySelectorAll(".prompt-chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      inputEl.value = chip.dataset.prompt || chip.textContent.trim();
      formEl.requestSubmit();
    });
  });

  function escapeHtml(str) {
    const div = document.createElement("div");
    div.textContent = str || "";
    return div.innerHTML;
  }

  function renderSimpleMarkdown(text) {
    const safe = escapeHtml(text);
    return safe
      .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
      .replace(/\[(\d+)\]/g, '<span class="badge badge-accent" style="padding:1px 6px;font-size:11px;">[$1]</span>')
      .replace(/\n/g, "<br>");
  }

  function renderCitations(citations) {
    citationsList.innerHTML = "";
    if (!citations || citations.length === 0) {
      citationsWrap.style.display = "none";
      return;
    }
    citationsWrap.style.display = "block";
    citations.forEach((c) => {
      const card = document.createElement("div");
      card.className = "citation-card";
      const linkHtml = c.source_url
        ? `<a href="${escapeHtml(c.source_url)}" target="_blank" rel="noopener" style="color:var(--accent);text-decoration:none;font-size:12px;">เปิดต้นฉบับ</a>`
        : "";
      card.innerHTML = `
        <div class="citation-head">
          <span>[${c.index}] ${escapeHtml(c.title)}</span>
          <span style="display:flex;align-items:center;gap:8px;font-weight:400;color:var(--ink-muted);font-size:12px;">
            <span>อัปเดต ${escapeHtml(c.updated_at)}</span>
            ${linkHtml}
          </span>
        </div>
        <p class="citation-snippet">${escapeHtml(c.snippet)}</p>
      `;
      citationsList.appendChild(card);
    });
  }

  function setBusy(busy, statusText) {
    askBtn.disabled = busy;
    stopBtn.style.display = busy ? "inline-flex" : "none";
    statusEl.textContent = statusText || "";
  }

  stopBtn.addEventListener("click", () => {
    if (controller) {
      controller.abort();
      controller = null;
    }
    setBusy(false, "หยุดการสร้างคำตอบแล้ว");
  });

  formEl.addEventListener("submit", async function (e) {
    e.preventDefault();
    const question = (inputEl.value || "").trim();
    if (!question) return;

    if (controller) controller.abort();
    controller = new AbortController();

    resultCard.style.display = "block";
    answerEl.innerHTML = "";
    citationsList.innerHTML = "";
    citationsWrap.style.display = "none";
    providerEl.textContent = "";
    setBusy(true, "กำลังค้นข้อมูลในระบบ...");

    let accumulated = "";
    try {
      const resp = await fetch("/api/rag/ask/", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question,
          source_filter: activeFilter,
          stream: true,
        }),
        signal: controller.signal,
      });

      if (!resp.ok || !resp.body) {
        setBusy(false, "ไม่สามารถค้นข้อมูลได้ กรุณาลองใหม่");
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

          if (eventName === "meta") {
            setBusy(true, "กำลังสรุปคำตอบ...");
            if (payload.provider === "local_primary") {
              providerEl.className = "badge badge-success";
              providerEl.textContent = `Local AI (${payload.model})`;
            } else if (payload.provider === "cloud_fallback") {
              providerEl.className = "badge badge-accent";
              providerEl.textContent = `Cloud AI (${payload.model})`;
            } else if (payload.provider === "offline_extractive") {
              providerEl.className = "badge badge-neutral";
              providerEl.textContent = "โหมดค้นเอกสารตรง";
            }
          } else if (eventName === "token") {
            accumulated += payload.text || "";
            answerEl.innerHTML = renderSimpleMarkdown(accumulated);
          } else if (eventName === "citations") {
            renderCitations(payload.citations || []);
          }
        }
      }
      setBusy(false, "");
    } catch (err) {
      if (err.name !== "AbortError") {
        setBusy(false, "เชื่อมต่อไม่สำเร็จ กรุณาลองใหม่");
      }
    } finally {
      controller = null;
    }
  });
})();
