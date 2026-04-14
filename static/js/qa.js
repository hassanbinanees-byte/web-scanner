// ── Theme toggle (same as main.js) ─────────────────────────────────────────
(function() {
  const saved = localStorage.getItem("theme");
  if (saved === "dark") document.documentElement.setAttribute("data-theme", "dark");
})();

document.addEventListener("DOMContentLoaded", () => {

  // ── Dark / Light mode toggle ─────────────────────────────────────────────
  const themeBtn = document.getElementById("theme-toggle-btn");
  if (themeBtn) {
    themeBtn.addEventListener("click", () => {
      const isDark = document.documentElement.getAttribute("data-theme") === "dark";
      if (isDark) {
        document.documentElement.removeAttribute("data-theme");
        localStorage.setItem("theme", "light");
      } else {
        document.documentElement.setAttribute("data-theme", "dark");
        localStorage.setItem("theme", "dark");
      }
    });
  }

  // ── Brand selection ──────────────────────────────────────────────────────
  const brandCards   = document.querySelectorAll(".qa-brand-card");
  const brandDisplay = document.getElementById("qa-brand-display");
  const qaInput      = document.getElementById("qa-input");
  const qaSendBtn    = document.getElementById("qa-send-btn");
  const qaMessages   = document.getElementById("qa-messages");
  const qaForm       = document.getElementById("qa-form");

  let selectedBrand = null;

  brandCards.forEach(card => {
    card.addEventListener("click", () => {
      // Deselect previous
      brandCards.forEach(c => c.classList.remove("qa-brand-active"));
      // Select new
      card.classList.add("qa-brand-active");
      selectedBrand = card.dataset.brand;
      brandDisplay.textContent = selectedBrand;

      // Enable input
      qaInput.disabled  = false;
      qaSendBtn.disabled = false;
      qaInput.placeholder = `Ask about ${selectedBrand}...`;
      qaInput.focus();

      // Clear chat and show welcome
      qaMessages.innerHTML = "";
      addMessage("system", `You're now chatting about <strong>${selectedBrand}</strong>. Ask me anything!`);
    });
  });

  // ── Chat ─────────────────────────────────────────────────────────────────

  function addMessage(type, html) {
    const div = document.createElement("div");
    div.className = `qa-msg qa-msg-${type}`;
    div.innerHTML = html;
    qaMessages.appendChild(div);
    qaMessages.scrollTop = qaMessages.scrollHeight;
    return div;
  }

  function escapeHtml(text) {
    const d = document.createElement("div");
    d.textContent = text;
    return d.innerHTML;
  }

  qaForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const question = qaInput.value.trim();
    if (!question || !selectedBrand) return;

    // Show user message
    addMessage("user", escapeHtml(question));
    qaInput.value = "";
    qaInput.disabled   = true;
    qaSendBtn.disabled = true;

    // Show typing indicator
    const typing = addMessage("assistant", `
      <div class="qa-typing">
        <span class="qa-typing-dot"></span>
        <span class="qa-typing-dot"></span>
        <span class="qa-typing-dot"></span>
      </div>
    `);

    try {
      const resp = await fetch("/qa/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ brand: selectedBrand, question }),
      });

      const data = await resp.json();
      typing.remove();

      if (data.error) {
        addMessage("system", `<span class="qa-error">${escapeHtml(data.error)}</span>`);
      } else {
        // Convert markdown-like line breaks to HTML
        const formatted = escapeHtml(data.answer)
          .replace(/\n\n/g, "</p><p>")
          .replace(/\n/g, "<br/>")
          .replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>");
        addMessage("assistant", `<p>${formatted}</p>`);
      }
    } catch (err) {
      typing.remove();
      addMessage("system", `<span class="qa-error">Network error. Please try again.</span>`);
    }

    qaInput.disabled   = false;
    qaSendBtn.disabled = false;
    qaInput.focus();
  });

});
