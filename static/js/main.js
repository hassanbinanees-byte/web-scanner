// ── Theme toggle (runs immediately, before DOMContentLoaded, to avoid flash) ──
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

  // ── Q/A fab locked toast for guests ─────────────────────────────────────
  const qaFabLocked = document.getElementById("qa-fab-locked");
  const qaFabToast  = document.getElementById("qa-fab-toast");
  if (qaFabLocked && qaFabToast) {
    qaFabLocked.addEventListener("click", () => {
      qaFabToast.classList.add("visible");
      setTimeout(() => qaFabToast.classList.remove("visible"), 3000);
    });
  }

  // ── Guest lock: hide locked brand cards for non-authenticated users ────
  const isLoggedIn = document.body.dataset.authenticated === "true";
  if (!isLoggedIn) {
    document.querySelectorAll('.site-card[data-locked="true"]').forEach(c => {
      c.style.display = "none";
      c.remove();
    });
  }

  // ── Website card selection ──────────────────────────────────────────────

  const cards              = document.querySelectorAll(".site-card");
  const scanBtn            = document.getElementById("scan-btn");
  const selectedCountBadge = document.getElementById("selected-count");
  const selectionStrip     = document.getElementById("selection-strip");
  const selectionText      = document.getElementById("selection-text");
  const selectAllBtn       = document.getElementById("select-all");
  const clearAllBtn        = document.getElementById("clear-all");

  function getSelected() {
    return [...cards].filter(c => c.classList.contains("selected"));
  }

  function updateSelectionUI() {
    const selected = getSelected();
    const n = selected.length;

    selectedCountBadge.textContent = n === 0 ? "0 selected"
      : n === 1 ? "1 brand" : `${n} brands`;

    scanBtn.style.opacity       = n === 0 ? "0.55" : "1";
    scanBtn.style.pointerEvents = n === 0 ? "none"  : "auto";

    const hint = document.getElementById("scan-hint");
    if (hint) hint.style.opacity = n === 0 ? "1" : "0";

    if (n === 0) {
      selectionStrip.classList.remove("has-selection");
      selectionText.textContent =
        "No brands selected. Click the cards above to add them to your scan.";
    } else {
      selectionStrip.classList.add("has-selection");
      const names  = selected.map(c => c.querySelector(".card-name").textContent);
      const joined = names.length === 1
        ? names[0]
        : names.slice(0, -1).join(", ") + " & " + names[names.length - 1];
      selectionText.textContent = `Scanning: ${joined}. Hit "Scan Now" when ready.`;
    }
  }

  cards.forEach(card => {
    card.addEventListener("click", () => {
      card.classList.toggle("selected");
      updateSelectionUI();
    });
  });

  selectAllBtn.addEventListener("click", () => {
    cards.forEach(c => {
      if (c.style.display !== "none") c.classList.add("selected");
    });
    updateSelectionUI();
  });

  clearAllBtn.addEventListener("click", () => {
    cards.forEach(c => c.classList.remove("selected"));
    updateSelectionUI();
  });

  updateSelectionUI();


  // ── Gender tabs ─────────────────────────────────────────────────────────

  const genderTabs  = document.querySelectorAll(".gender-tab");
  const genderInput = document.getElementById("gender-input");

  genderTabs.forEach(tab => {
    tab.addEventListener("click", () => {
      genderTabs.forEach(t => t.classList.remove("active"));
      tab.classList.add("active");
      genderInput.value = tab.dataset.gender;
    });
  });


  // ── Shoe type tabs ───────────────────────────────────────────────────────

  const shoeTypeTabs  = document.querySelectorAll(".shoe-type-tab");
  const shoeTypeInput = document.getElementById("shoe-type-input");

  shoeTypeTabs.forEach(tab => {
    tab.addEventListener("click", () => {
      shoeTypeTabs.forEach(t => t.classList.remove("active"));
      tab.classList.add("active");
      shoeTypeInput.value = tab.dataset.type;
    });
  });


  // ── Category switcher (Fashion / Footwear) ───────────────────────────────

  const catBtns        = document.querySelectorAll(".cat-btn");
  const fashionFilters = document.getElementById("fashion-filters");
  const footwearFilters= document.getElementById("footwear-filters");
  const contentSub     = document.getElementById("content-sub");
  let   activeCategory = "fashion";

  function switchCategory(cat) {
    activeCategory = cat;

    // Update cat buttons
    catBtns.forEach(b => b.classList.toggle("active", b.dataset.cat === cat));

    // Show/hide brand cards
    cards.forEach(card => {
      const cardCat = card.dataset.category;
      const visible = cardCat === cat;
      card.style.display = visible ? "" : "none";
      // Deselect cards that are now hidden
      if (!visible && card.classList.contains("selected")) {
        card.classList.remove("selected");
      }
    });

    // Show/hide filter panels
    if (fashionFilters)  fashionFilters.style.display  = cat === "fashion"  ? "" : "none";
    if (footwearFilters) footwearFilters.style.display = cat === "footwear" ? "" : "none";
    // Gender vs toy search toggle
    const genderGroup    = document.getElementById("gender-group");
    const toySearchGroup = document.getElementById("toy-search-group");
    if (genderGroup)    genderGroup.style.display    = cat === "toys" ? "none" : "";
    if (toySearchGroup) toySearchGroup.style.display  = cat === "toys" ? ""     : "none";

    // Update sub-label
    if (contentSub) {
      const labels = { fashion: "Fashion", footwear: "Footwear", toys: "Toys" };
      contentSub.textContent = (labels[cat] || cat) + " — scan them all at once";
    }

    updateSelectionUI();
  }

  catBtns.forEach(btn => {
    btn.addEventListener("click", () => switchCategory(btn.dataset.cat));
  });

  // Init: show only fashion cards
  switchCategory("fashion");


  // ── Mobile sidebar drawer ───────────────────────────────────────────────

  const sidebar        = document.getElementById("filters");
  const sidebarOverlay = document.getElementById("sidebar-overlay");
  const mobileMenuBtn  = document.getElementById("mobile-menu-btn");
  const sidebarClose   = document.getElementById("sidebar-close");

  function openSidebar() {
    sidebar.classList.add("open");
    sidebarOverlay.classList.add("visible");
    document.body.style.overflow = "hidden";
  }
  function closeSidebar() {
    sidebar.classList.remove("open");
    sidebarOverlay.classList.remove("visible");
    document.body.style.overflow = "";
  }

  if (mobileMenuBtn) mobileMenuBtn.addEventListener("click", openSidebar);
  if (sidebarClose)  sidebarClose.addEventListener("click",  closeSidebar);
  if (sidebarOverlay) sidebarOverlay.addEventListener("click", closeSidebar);

  document.addEventListener("keydown", e => {
    if (e.key === "Escape" && sidebar.classList.contains("open")) closeSidebar();
  });


  // ── Colour swatch preview ───────────────────────────────────────────────

  const colourSelect = document.getElementById("colour-select");
  const colourSwatch = document.getElementById("colour-swatch");

  const SWATCH_COLOURS = {
    "red":    "#c0392b", "pink":   "#e91e8c", "orange": "#e67e22",
    "yellow": "#f1c40f", "green":  "#27ae60", "teal":   "#16a085",
    "blue":   "#2980b9", "purple": "#8e44ad", "brown":  "#795548",
    "beige":  "#d4b896", "white":  "#f0ece6", "grey":   "#95a5a6",
    "black":  "#1a1a1a", "multi":  null,
  };

  function updateSwatch() {
    const val = colourSelect.value;
    if (!val) {
      colourSwatch.style.background = "var(--surface-2)";
      colourSwatch.style.border     = "2px solid var(--border)";
      return;
    }
    if (val === "multi") {
      colourSwatch.style.background =
        "conic-gradient(#e74c3c,#e67e22,#f1c40f,#27ae60,#2980b9,#8e44ad,#e74c3c)";
    } else {
      colourSwatch.style.background = SWATCH_COLOURS[val] || "var(--surface-2)";
    }
    colourSwatch.style.border = "2px solid rgba(0,0,0,.12)";
  }

  colourSelect.addEventListener("change", updateSwatch);
  updateSwatch();


  // ── Dual price range slider ─────────────────────────────────────────────

  const rangeMin  = document.getElementById("price-min");
  const rangeMax  = document.getElementById("price-max");
  const rangeFill = document.getElementById("range-fill");
  const minLabel  = document.getElementById("price-min-label");
  const maxLabel  = document.getElementById("price-max-label");

  const SLIDER_MIN = 0;
  const SLIDER_MAX = 30000;
  const MIN_GAP    = 500;

  function formatPriceLabel(n) {
    return n >= 1000 ? (n / 1000).toFixed(n % 1000 === 0 ? 0 : 1) + "k" : String(n);
  }

  function updateRangeSlider() {
    let lo = parseInt(rangeMin.value, 10);
    let hi = parseInt(rangeMax.value, 10);
    if (hi - lo < MIN_GAP) {
      if (document.activeElement === rangeMin) lo = hi - MIN_GAP;
      else                                     hi = lo + MIN_GAP;
      rangeMin.value = lo;
      rangeMax.value = hi;
    }
    const pct = v => ((v - SLIDER_MIN) / (SLIDER_MAX - SLIDER_MIN)) * 100;
    rangeFill.style.left  = pct(lo) + "%";
    rangeFill.style.width = (pct(hi) - pct(lo)) + "%";
    minLabel.textContent  = lo === 0 ? "0" : formatPriceLabel(lo);
    maxLabel.textContent  = hi >= SLIDER_MAX ? "30,000" : formatPriceLabel(hi);
  }

  rangeMin.addEventListener("input", updateRangeSlider);
  rangeMax.addEventListener("input", updateRangeSlider);
  updateRangeSlider();


  // ── Form submission ─────────────────────────────────────────────────────

  const form = document.getElementById("scan-form");

  form.addEventListener("submit", e => {
    e.preventDefault();

    const selectedSites = getSelected().map(c => c.dataset.site);
    if (selectedSites.length === 0) {
      const grid = document.getElementById("cards-grid");
      grid.style.outline      = "2px solid #e53e3e";
      grid.style.borderRadius = "14px";
      setTimeout(() => { grid.style.outline = "none"; }, 1400);
      // Open sidebar if it was closed so user sees the message
      return;
    }

    // Close mobile sidebar before navigating
    closeSidebar();

    const gender    = genderInput ? genderInput.value : "";
    const minPrice  = parseInt(rangeMin.value, 10);
    const maxPrice  = parseInt(rangeMax.value, 10);

    const params = new URLSearchParams();
    selectedSites.forEach(s => params.append("sites", s));
    const colour   = document.getElementById("colour-select").value;
    const fabric   = activeCategory === "fashion"
      ? document.getElementById("fabric-select").value
      : "";
    const shoeSize = activeCategory === "footwear"
      ? (document.getElementById("shoe-size-select")?.value || "")
      : "";
    const shoeType = activeCategory === "footwear"
      ? (shoeTypeInput?.value || "")
      : "";
    const toySearch = activeCategory === "toys"
      ? (document.getElementById("toy-search-input")?.value || "").trim()
      : "";
    if (colour)                   params.set("colour",      colour);
    if (fabric)                   params.set("fabric",      fabric);
    if (gender)                   params.set("gender",      gender);
    if (shoeSize)                 params.set("shoe_size",   shoeSize);
    if (shoeType)                 params.set("shoe_type",   shoeType);
    if (toySearch)                params.set("toy_search",  toySearch);
    if (minPrice > SLIDER_MIN)    params.set("min_price",   minPrice);
    if (maxPrice < SLIDER_MAX)    params.set("max_price",  maxPrice);

    const btnText = document.querySelector(".btn-scan-text");
    btnText.textContent         = "Loading…";
    scanBtn.style.pointerEvents = "none";

    window.location.href = "/results?" + params.toString();
  });

});
