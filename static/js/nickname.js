/* Nickname persistence, Dark/Light theme toggle, thread delete & mobile sidebar drawer */
(function () {
  const STORAGE_KEY = "team_hub_nickname";
  const THEME_KEY = "team_hub_theme";

  function getNickname() {
    return (localStorage.getItem(STORAGE_KEY) || "").trim();
  }

  function setNickname(name) {
    const clean = (name || "").trim().slice(0, 60);
    if (clean) {
      localStorage.setItem(STORAGE_KEY, clean);
    }
    syncNicknameDisplay();
  }

  function syncNicknameDisplay() {
    const name = getNickname();
    const label = document.getElementById("sidebar-nickname-label");
    if (label) {
      label.textContent = name || "ตั้งชื่อเล่น";
    }
    window.dispatchEvent(new CustomEvent("hub:nickname-changed", { detail: { name } }));
  }

  function openNicknameModal() {
    const modal = document.getElementById("nickname-modal");
    const input = document.getElementById("nickname-input");
    if (!modal || !input) return;
    input.value = getNickname();
    modal.classList.add("is-open");
    setTimeout(() => input.focus(), 40);
  }

  function closeNicknameModal() {
    const modal = document.getElementById("nickname-modal");
    if (modal) modal.classList.remove("is-open");
  }

  function toggleTheme() {
    const current = document.documentElement.dataset.theme === "light" ? "light" : "dark";
    const next = current === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    localStorage.setItem(THEME_KEY, next);
  }

  window.TeamHub = {
    getNickname,
    setNickname,
    openNicknameModal,
    closeNicknameModal,
    toggleTheme,
  };

  document.addEventListener("DOMContentLoaded", function () {
    syncNicknameDisplay();

    const userBtn = document.getElementById("sidebar-user-btn");
    if (userBtn) userBtn.addEventListener("click", openNicknameModal);

    const themeBtn = document.getElementById("theme-toggle-btn");
    if (themeBtn) themeBtn.addEventListener("click", toggleTheme);

    const form = document.getElementById("nickname-form");
    if (form) {
      form.addEventListener("submit", function (e) {
        e.preventDefault();
        const input = document.getElementById("nickname-input");
        const val = (input.value || "").trim();
        if (!val) return;
        setNickname(val);
        closeNicknameModal();
      });
    }

    const closeBtn = document.getElementById("nickname-cancel-btn");
    if (closeBtn) closeBtn.addEventListener("click", closeNicknameModal);

    if (!getNickname()) {
      openNicknameModal();
    }

    // Sidebar AI thread delete
    document.addEventListener("click", async function (e) {
      const btn = e.target.closest("[data-delete-thread]");
      if (!btn) return;
      e.preventDefault();
      const threadId = btn.dataset.deleteThread;
      try {
        const resp = await fetch(`/api/rag/threads/${encodeURIComponent(threadId)}/`, {
          method: "DELETE",
        });
        if (resp.ok) {
          const row = document.querySelector(`[data-thread-row="${threadId}"]`);
          if (row) row.remove();
          const urlParams = new URLSearchParams(window.location.search);
          if (urlParams.get("thread") === threadId) {
            window.location.href = "/ask/";
          }
        }
      } catch {
        // ignore network error
      }
    });

    // Mobile sidebar toggle
    const menuBtn = document.getElementById("mobile-menu-btn");
    const sidebar = document.getElementById("hub-sidebar");
    const scrim = document.getElementById("sidebar-scrim");
    const closeSidebar = () => {
      if (sidebar) sidebar.classList.remove("is-open");
      if (scrim) scrim.classList.remove("is-open");
    };
    if (menuBtn && sidebar && scrim) {
      menuBtn.addEventListener("click", () => {
        sidebar.classList.toggle("is-open");
        scrim.classList.toggle("is-open");
      });
      scrim.addEventListener("click", closeSidebar);
    }

    // New channel modal
    const newChBtn = document.getElementById("open-new-channel-btn");
    const newChModal = document.getElementById("new-channel-modal");
    const cancelChBtn = document.getElementById("cancel-new-channel-btn");
    if (newChBtn && newChModal) {
      newChBtn.addEventListener("click", () => {
        newChModal.classList.add("is-open");
        const inp = document.getElementById("new-channel-name");
        if (inp) setTimeout(() => inp.focus(), 40);
      });
    }
    if (cancelChBtn && newChModal) {
      cancelChBtn.addEventListener("click", () => newChModal.classList.remove("is-open"));
    }

    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") {
        if (getNickname()) closeNicknameModal();
        if (newChModal) newChModal.classList.remove("is-open");
        closeSidebar();
      }
    });
  });
})();
