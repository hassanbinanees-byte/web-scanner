/**
 * results.js
 * Reads scan parameters from the DOM, calls /scan, polls for progress,
 * then renders product cards with: wishlist hearts, share buttons,
 * image zoom, price alerts, outfit builder, price comparison, skeleton loading.
 */

// ── Theme toggle (runs immediately to avoid flash) ────────────────────────────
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

  const isLoggedIn = document.body.dataset.authenticated === "true";

  // ── Read scan params injected by Flask ───────────────────────────────────
  const paramsEl   = document.getElementById("scan-params");
  const sitesRaw   = paramsEl.dataset.sites    || "";
  const colour     = paramsEl.dataset.colour   || null;
  const fabric     = paramsEl.dataset.fabric   || null;
  const gender     = paramsEl.dataset.gender   || null;
  const shoeSize   = paramsEl.dataset.shoeSize || null;
  const shoeType   = paramsEl.dataset.shoeType || null;
  const toySearch  = paramsEl.dataset.toySearch || null;
  const minPrice   = paramsEl.dataset.minPrice ? Number(paramsEl.dataset.minPrice) : null;
  const maxPrice   = paramsEl.dataset.maxPrice ? Number(paramsEl.dataset.maxPrice) : null;
  const sites      = sitesRaw ? sitesRaw.split(",").filter(Boolean) : [];

  // ── Brand display config ──────────────────────────────────────────────────
  const BRAND_META = {
    saya:        { label: "Saya",              shortLabel: "SAYA"      },
    khaadi:      { label: "Khaadi",            shortLabel: "khaadi"    },
    gul_ahmed:   { label: "Gul Ahmed",         shortLabel: "GUL AHMED" },
    sapphire:    { label: "Sapphire",          shortLabel: "SAPPHIRE"  },
    alkaram:     { label: "Alkaram",           shortLabel: "ALKARAM"   },
    limelight:   { label: "Limelight",         shortLabel: "LIMELIGHT" },
    j_dot:       { label: "J. Junaid Jamshed", shortLabel: "J."        },
    edenrobe:    { label: "Edenrobe",          shortLabel: "edenrobe"  },
    bata:        { label: "Bata",              shortLabel: "BATA"      },
    stylo:       { label: "Stylo",             shortLabel: "STYLO"     },
    insignia:    { label: "Insignia",          shortLabel: "INSIGNIA"  },
    ecs:         { label: "ECS",               shortLabel: "ECS"       },
    borjan:      { label: "Borjan",            shortLabel: "BORJAN"    },
    ndure:       { label: "Ndure",             shortLabel: "NDURE"     },
    metro_shoes: { label: "Metro Shoes",       shortLabel: "METRO"     },
    servis:      { label: "Servis",            shortLabel: "SERVIS"    },
    toynix:        { label: "Toynix",             shortLabel: "TOYNIX"    },
    toyzone:       { label: "ToyZone",            shortLabel: "TOYZONE"   },
    onetoystore:   { label: "OneToyStore",        shortLabel: "ONETOY"   },
    kidzmartpk:    { label: "KidzMart",           shortLabel: "KIDZMART" },
    khanaan:       { label: "Khanaan",            shortLabel: "KHANAAN"  },
    toygenix:      { label: "Toygenix",           shortLabel: "TOYGENIX" },
    thetoyfactory: { label: "The Toy Factory",    shortLabel: "TOY FACTORY" },
    joystory:      { label: "Joy Story",          shortLabel: "JOYSTORY" },
    planetjunior:  { label: "Planet Junior",      shortLabel: "PLANET JR" },
  };

  // Colour CSS map
  const COLOUR_CSS = {
    red:"#c0392b",maroon:"#800000",burgundy:"#800020",crimson:"#dc143c",
    pink:"#ff69b4",rose:"#ff007f",blush:"#de5d83",salmon:"#fa8072",
    orange:"#e67e22",coral:"#ff7f50",peach:"#ffcba4",
    yellow:"#f1c40f",mustard:"#c4a000",gold:"#c9a84c",
    green:"#27ae60",olive:"#808000","dark green":"#006400",mint:"#98ff98",
    teal:"#16a085",turquoise:"#40e0d0",aqua:"#00ffff",
    blue:"#2980b9",navy:"#001f5b","navy blue":"#003087",cobalt:"#0047ab",
    purple:"#8e44ad",violet:"#ee82ee",lavender:"#e6e6fa",lilac:"#c8a2c8",
    brown:"#795548",tan:"#d2b48c",camel:"#c19a6b",
    beige:"#d4b896",cream:"#fffdd0",ivory:"#fffff0","off white":"#f8f5f0",
    white:"#f5f5f5",grey:"#95a5a6",gray:"#808080",charcoal:"#36454f",
    black:"#1a1a1a",silver:"#c0c0c0",
    multi:"conic-gradient(#e74c3c,#e67e22,#f1c40f,#27ae60,#2980b9,#8e44ad,#e74c3c)",
  };

  function colourDotStyle(name) {
    if (!name) return "background:#e0e0e0";
    const val = COLOUR_CSS[name.toLowerCase()] || "#e0e0e0";
    return `background:${val}`;
  }

  // Brand fallback gradients
  const GRADIENTS = {
    saya:["#1a1a1a","#3a3a3a"],khaadi:["#b84c1a","#d4722a"],gul_ahmed:["#6b2d5e","#8e3d7d"],
    sapphire:["#0f3460","#1a4e8a"],alkaram:["#1a6b5a","#267a68"],limelight:["#8b1a4a","#b52d68"],
    j_dot:["#1a6b2e","#24903f"],edenrobe:["#1a3d5c","#24567e"],bata:["#c0392b","#e74c3c"],
    stylo:["#7b1fa2","#9c27b0"],insignia:["#1a237e","#283593"],ecs:["#b8860b","#d4a017"],
    borjan:["#ad1457","#c2185b"],ndure:["#212121","#424242"],metro_shoes:["#1565c0","#1976d2"],
    servis:["#b71c1c","#c62828"],
    toynix:["#c2185b","#e91e63"],toyzone:["#d84315","#ff5722"],onetoystore:["#283593","#3f51b5"],
    kidzmartpk:["#00838f","#00bcd4"],khanaan:["#2e7d32","#4caf50"],toygenix:["#7b1fa2","#9c27b0"],
    thetoyfactory:["#e65100","#ff9800"],joystory:["#1565c0","#2196f3"],planetjunior:["#37474f","#607d8b"],
  };

  // ── Wishlist state ────────────────────────────────────────────────────────
  let wishlistUrls = new Set();

  async function loadWishlist() {
    try {
      const r = await fetch("/api/wishlist");
      const d = await r.json();
      wishlistUrls = new Set(d.urls || []);
    } catch { /* ignore */ }
  }

  // ── Overlay helpers ───────────────────────────────────────────────────────
  const overlay      = document.getElementById("scan-overlay");
  const overlaySub   = document.getElementById("overlay-sub");
  const overlayBrands= document.getElementById("overlay-brands");
  const progressBar  = document.getElementById("progress-bar");

  function buildOverlayBrands() {
    overlayBrands.innerHTML = sites.map(s => {
      const meta = BRAND_META[s] || { label: s };
      return `<div class="overlay-brand-pill" id="pill-${s}">
        <div class="overlay-brand-dot"></div>${meta.label}
      </div>`;
    }).join("");
  }

  function setPillState(site, state) {
    const pill = document.getElementById(`pill-${site}`);
    if (!pill) return;
    pill.className = "overlay-brand-pill" + (state ? ` ${state}` : "");
  }

  function animateProgress(targetPct, durationMs) {
    const start = performance.now();
    const from  = parseFloat(progressBar.style.width) || 0;
    function step(now) {
      const t = Math.min((now - start) / durationMs, 1);
      progressBar.style.width = (from + (targetPct - from) * t) + "%";
      if (t < 1) requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
  }

  function hideOverlay() {
    overlay.classList.add("hidden");
    setTimeout(() => { overlay.style.display = "none"; }, 400);
  }

  // ── Skeleton loading ──────────────────────────────────────────────────────
  function showSkeletons(count) {
    const grid = document.getElementById("product-grid");
    grid.innerHTML = "";
    for (let i = 0; i < count; i++) {
      const skel = document.createElement("div");
      skel.className = "skeleton-card";
      skel.innerHTML = `
        <div class="skeleton-img skeleton-pulse"></div>
        <div class="skeleton-body">
          <div class="skeleton-line skeleton-pulse" style="width:80%"></div>
          <div class="skeleton-line skeleton-pulse" style="width:50%"></div>
          <div class="skeleton-line skeleton-pulse" style="width:35%"></div>
        </div>`;
      grid.appendChild(skel);
    }
  }

  // ── Live progress polling ─────────────────────────────────────────────────

  async function pollStatus(jobId, total) {
    while (true) {
      await delay(450);
      let data;
      try {
        const r = await fetch(`/scan/status/${jobId}`);
        if (!r.ok) throw new Error(`Status ${r.status}`);
        data = await r.json();
      } catch (err) {
        throw err;
      }

      for (const [site, state] of Object.entries(data.site_status)) {
        if (state === "scanning") {
          overlaySub.textContent = `Scanning ${BRAND_META[site]?.label || site}…`;
          setPillState(site, "active");
        } else if (state === "done") {
          setPillState(site, "done");
        } else if (state === "error") {
          setPillState(site, "error");
        }
      }

      const pct = total > 0 ? Math.round((data.scanned / total) * 90) : 0;
      animateProgress(pct, 350);

      if (data.status === "done") {
        overlaySub.textContent = "Applying filters…";
        animateProgress(100, 400);
        await delay(500);
        hideOverlay();

        const products = data.results || [];
        _allProducts = products;

        // Save scan history
        if (isLoggedIn) {
          fetch("/scan/save-history", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              sites, colour, fabric, gender, shoe_size: shoeSize,
              shoe_type: shoeType, toy_search: toySearch,
              min_price: minPrice, max_price: maxPrice,
              result_count: products.length,
            }),
          }).catch(() => {});
        }

        const bar = document.getElementById("results-bar");
        bar.style.display = "block";
        document.getElementById("results-count").textContent =
          products.length.toLocaleString();
        document.getElementById("result-count-badge").textContent =
          products.length + " result" + (products.length !== 1 ? "s" : "");

        if (products.length === 0) {
          document.getElementById("product-grid").innerHTML = "";
          document.getElementById("empty-state").style.display = "block";
          return;
        }

        renderGrid(sortProducts(products, "price_asc"));
        buildPriceComparison(products);
        return;
      }
    }
  }

  // ── Card renderer ─────────────────────────────────────────────────────────
  function formatPrice(price) {
    if (price == null) return null;
    return Number(price).toLocaleString("en-PK");
  }

  function createProductCard(product, index) {
    const site    = product.website_source_name || product.website_source || "unknown";
    const meta    = BRAND_META[site] || { label: site, shortLabel: site.toUpperCase() };
    const priceStr= formatPrice(product.price);
    const isWishlisted = wishlistUrls.has(product.product_url);

    const colourTag = product.colour
      ? `<span class="attr-tag">
           <span class="colour-dot" style="${colourDotStyle(product.colour)}"></span>
           ${escHtml(product.colour)}
         </span>`
      : "";

    const fabricTag = product.fabric
      ? `<span class="attr-tag">
           <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="opacity:.6">
             <path d="M20.59 13.41l-7.17 7.17a2 2 0 0 1-2.83 0L2 12V2h10l8.59 8.59a2 2 0 0 1 0 2.82z"/>
             <line x1="7" y1="7" x2="7.01" y2="7"/>
           </svg>
           ${escHtml(product.fabric)}
         </span>`
      : "";

    const card = document.createElement("article");
    card.className = "product-card";
    card.style.animationDelay = `${Math.min(index * 0.04, 0.6)}s`;
    card.innerHTML = `
      <div class="product-img-wrap">
        <div class="product-img-fallback" style="display:none;">
          <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="rgba(255,255,255,.5)" stroke-width="1.5">
            <rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/>
            <polyline points="21 15 16 10 5 21"/>
          </svg>
          <span>${escHtml(meta.shortLabel)}</span>
        </div>
        ${product.image_url
          ? `<img class="product-img-zoomable" src="${escHtml(product.image_url)}" alt="${escHtml(product.product_name)}" loading="lazy" />`
          : `<div style="background:var(--surface-2);width:100%;height:100%;"></div>`
        }
        <span class="product-badge badge-${escHtml(site)}">${escHtml(meta.label)}</span>

        <!-- Action icons overlay -->
        <div class="product-img-actions">
          <button class="img-action-btn btn-wishlist-toggle ${isWishlisted ? 'wishlisted' : ''}"
                  data-url="${escHtml(product.product_url)}"
                  data-name="${escHtml(product.product_name)}"
                  data-price="${product.price ?? ''}"
                  data-image="${escHtml(product.image_url || '')}"
                  data-site="${escHtml(site)}"
                  title="${isWishlisted ? 'Remove from wishlist' : 'Add to wishlist'}">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="${isWishlisted ? 'currentColor' : 'none'}" stroke="currentColor" stroke-width="2">
              <path d="M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 0 0 0-7.78z"/>
            </svg>
          </button>
          <button class="img-action-btn btn-share"
                  data-url="${escHtml(product.product_url)}"
                  data-name="${escHtml(product.product_name)}"
                  title="Share">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/>
              <line x1="8.59" y1="13.51" x2="15.42" y2="17.49"/><line x1="15.41" y1="6.51" x2="8.59" y2="10.49"/>
            </svg>
          </button>
          ${product.price ? `
          <button class="img-action-btn btn-alert-set"
                  data-url="${escHtml(product.product_url)}"
                  data-name="${escHtml(product.product_name)}"
                  data-price="${product.price}"
                  data-site="${escHtml(site)}"
                  title="Set price alert">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/>
            </svg>
          </button>` : ""}
          <button class="img-action-btn btn-outfit-add"
                  data-url="${escHtml(product.product_url)}"
                  data-name="${escHtml(product.product_name)}"
                  data-price="${product.price ?? ''}"
                  data-image="${escHtml(product.image_url || '')}"
                  data-site="${escHtml(site)}"
                  data-brand="${escHtml(meta.label)}"
                  title="Add to outfit">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M20.38 3.46L16 2a4 4 0 0 1-8 0L3.62 3.46a2 2 0 0 0-1.34 2.23l.58 3.57a1 1 0 0 0 .99.84H6v10c0 1.1.9 2 2 2h8a2 2 0 0 0 2-2V10h2.15a1 1 0 0 0 .99-.84l.58-3.57a2 2 0 0 0-1.34-2.23z"/>
            </svg>
          </button>
          <button class="img-action-btn btn-compare-add"
                  data-url="${escHtml(product.product_url)}"
                  data-name="${escHtml(product.product_name)}"
                  data-price="${product.price ?? ''}"
                  data-image="${escHtml(product.image_url || '')}"
                  data-site="${escHtml(site)}"
                  data-brand="${escHtml(meta.label)}"
                  data-colour="${escHtml(product.colour || '')}"
                  data-fabric="${escHtml(product.fabric || '')}"
                  title="Add to compare">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/>
            </svg>
          </button>
        </div>
      </div>
      <div class="product-info">
        <h3 class="product-name" title="${escHtml(product.product_name)}">${escHtml(product.product_name)}</h3>
        <div class="product-rating">${renderStars(generateRating(product.product_name))} <span class="rating-value">${generateRating(product.product_name).toFixed(1)}</span></div>
        ${priceStr
          ? `<div class="product-price"><span class="price-currency">${currencySymbol()}</span>${priceStr}</div>`
          : `<div class="product-price no-price">Price unavailable</div>`
        }
        <div class="product-attrs">${colourTag}${fabricTag}</div>
      </div>
      <div class="product-actions">
        <a class="btn-view" href="${escHtml(product.product_url)}" target="_blank" rel="noopener">
          <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5">
            <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/>
          </svg>
          View
        </a>
        <button class="btn-order"
                data-url="${escHtml(product.product_url)}"
                data-site="${escHtml(site)}"
                data-brand="${escHtml(meta.label)}"
                data-name="${escHtml(product.product_name)}"
                data-price="${product.price ?? ''}">
          <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5">
            <circle cx="9" cy="21" r="1"/><circle cx="20" cy="21" r="1"/>
            <path d="M1 1h4l2.68 13.39a2 2 0 0 0 2 1.61h9.72a2 2 0 0 0 2-1.61L23 6H6"/>
          </svg>
          Order Now
        </button>
      </div>`;

    // Image error handler
    const img = card.querySelector("img");
    if (img) {
      img.addEventListener("error", () => {
        img.style.display = "none";
        const fb = card.querySelector(".product-img-fallback");
        if (fb) {
          fb.style.display = "flex";
          const [c1, c2] = GRADIENTS[site] || ["#1b2d4f","#2c4a7c"];
          fb.style.background = `linear-gradient(135deg,${c1},${c2})`;
        }
      });
    }

    return card;
  }

  // ── Sort helpers ──────────────────────────────────────────────────────────
  let _allProducts = [];
  let _currentSort = "price_asc";
  let _filterBrand = "";
  let _filterMinPrice = null;
  let _filterMaxPrice = null;

  function sortProducts(products, mode) {
    const copy = [...products];
    switch (mode) {
      case "price_asc":
        return copy.sort((a,b) => (a.price??Infinity)-(b.price??Infinity));
      case "price_desc":
        return copy.sort((a,b) => (b.price??-Infinity)-(a.price??-Infinity));
      case "name_asc":
        return copy.sort((a,b) => a.product_name.localeCompare(b.product_name));
      case "brand":
        return copy.sort((a,b) => {
          const sa = a.website_source_name||"", sb = b.website_source_name||"";
          return sa.localeCompare(sb) || (a.price??0)-(b.price??0);
        });
      default: return copy;
    }
  }

  function applyFilters(products) {
    return products.filter(p => {
      if (_filterBrand && (p.website_source_name || p.website_source) !== _filterBrand) return false;
      if (_filterMinPrice != null && (p.price == null || p.price < _filterMinPrice)) return false;
      if (_filterMaxPrice != null && (p.price == null || p.price > _filterMaxPrice)) return false;
      return true;
    });
  }

  function renderGrid(products) {
    const grid = document.getElementById("product-grid");
    grid.innerHTML = "";
    products.forEach((p, i) => grid.appendChild(createProductCard(p, i)));
    // Update count
    document.getElementById("results-count").textContent = products.length.toLocaleString();
  }

  function refreshView() {
    const filtered = applyFilters(_allProducts);
    renderGrid(sortProducts(filtered, _currentSort));
  }

  document.getElementById("sort-select").addEventListener("change", e => {
    _currentSort = e.target.value;
    refreshView();
  });

  // ── Price comparison ──────────────────────────────────────────────────────
  function buildPriceComparison(products) {
    // Group products with similar names across different brands
    const groups = {};
    products.forEach(p => {
      if (!p.price || !p.product_name) return;
      // Create a simplified key from the product name (first 3+ words)
      const words = p.product_name.toLowerCase().replace(/[^a-z0-9\s]/g, "").split(/\s+/).filter(w => w.length > 2);
      if (words.length < 2) return;
      const key = words.slice(0, 3).join(" ");
      const site = p.website_source_name || p.website_source;
      if (!groups[key]) groups[key] = [];
      // Only add if from a different brand
      if (!groups[key].find(x => (x.website_source_name || x.website_source) === site)) {
        groups[key].push(p);
      }
    });

    // Find groups with 2+ items from different brands (actual comparisons)
    const comparisons = Object.values(groups).filter(g => g.length >= 2);
    if (!comparisons.length) return;

    // Show comparison section
    const main = document.querySelector(".results-main");
    const section = document.createElement("section");
    section.className = "comparison-section";
    section.innerHTML = `
      <h2 class="comparison-title">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/>
          <line x1="6" y1="20" x2="6" y2="14"/>
        </svg>
        Price Comparison
      </h2>
      <p class="comparison-sub">Similar products from different brands</p>
      <div class="comparison-grid" id="comparison-grid"></div>`;
    main.appendChild(section);

    const grid = document.getElementById("comparison-grid");
    comparisons.slice(0, 4).forEach(group => {
      const sorted = group.sort((a, b) => (a.price ?? Infinity) - (b.price ?? Infinity));
      const card = document.createElement("div");
      card.className = "comparison-card";
      card.innerHTML = `
        <h4 class="comparison-card-title">${escHtml(sorted[0].product_name)}</h4>
        <div class="comparison-items">
          ${sorted.map((p, i) => {
            const brand = BRAND_META[p.website_source_name || p.website_source]?.label || p.website_source_name;
            return `<div class="comparison-item ${i === 0 ? 'comparison-best' : ''}">
              <span class="comparison-brand">${escHtml(brand)}</span>
              <span class="comparison-price">PKR ${formatPrice(p.price)}${i === 0 ? ' <span class="comparison-tag">Best</span>' : ''}</span>
            </div>`;
          }).join("")}
        </div>`;
      grid.appendChild(card);
    });
  }

  // ── Event delegation on the grid ──────────────────────────────────────────
  document.getElementById("product-grid").addEventListener("click", e => {
    // Order Now
    const orderBtn = e.target.closest(".btn-order");
    if (orderBtn) {
      showOrderModal({
        url:   orderBtn.dataset.url,
        site:  orderBtn.dataset.site,
        brand: orderBtn.dataset.brand,
        name:  orderBtn.dataset.name,
        price: orderBtn.dataset.price,
      });
      return;
    }

    // Image zoom
    const zoomImg = e.target.closest(".product-img-zoomable");
    if (zoomImg) {
      showLightbox(zoomImg.src);
      return;
    }

    // Wishlist toggle
    const wishBtn = e.target.closest(".btn-wishlist-toggle");
    if (wishBtn) {
      toggleWishlist(wishBtn);
      return;
    }

    // Share
    const shareBtn = e.target.closest(".btn-share");
    if (shareBtn) {
      shareProduct(shareBtn.dataset.url, shareBtn.dataset.name);
      return;
    }

    // Price alert
    const alertBtn = e.target.closest(".btn-alert-set");
    if (alertBtn) {
      if (!isLoggedIn) {
        showShareToast("Please sign in to set price alerts");
        return;
      }
      showAlertModal(alertBtn);
      return;
    }

    // Outfit add
    const outfitBtn = e.target.closest(".btn-outfit-add");
    if (outfitBtn) {
      showOutfitModal(outfitBtn);
      return;
    }
  });

  // ── Wishlist toggle ───────────────────────────────────────────────────────
  async function toggleWishlist(btn) {
    if (!isLoggedIn) {
      showShareToast("Please sign in to use the wishlist");
      return;
    }
    const url = btn.dataset.url;
    const isActive = btn.classList.contains("wishlisted");

    if (isActive) {
      await fetch("/wishlist/remove", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ product_url: url }),
      });
      btn.classList.remove("wishlisted");
      btn.querySelector("svg").setAttribute("fill", "none");
      wishlistUrls.delete(url);
    } else {
      await fetch("/wishlist/add", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          product_url: url,
          product_name: btn.dataset.name,
          price: btn.dataset.price || null,
          image_url: btn.dataset.image || null,
          website_source: btn.dataset.site,
        }),
      });
      btn.classList.add("wishlisted");
      btn.querySelector("svg").setAttribute("fill", "currentColor");
      wishlistUrls.add(url);
    }
  }

  // ── Share ─────────────────────────────────────────────────────────────────
  function shareProduct(url, name) {
    if (navigator.share) {
      navigator.share({ title: name, url: url }).catch(() => {});
    } else {
      navigator.clipboard.writeText(url).then(() => {
        showShareToast("Link copied to clipboard!");
      }).catch(() => {});
    }
  }

  function showShareToast(msg) {
    const toast = document.getElementById("share-toast");
    toast.textContent = msg;
    toast.classList.add("visible");
    setTimeout(() => toast.classList.remove("visible"), 2500);
  }

  // ── Image lightbox ────────────────────────────────────────────────────────
  const lightbox    = document.getElementById("lightbox");
  const lightboxImg = document.getElementById("lightbox-img");

  function showLightbox(src) {
    lightboxImg.src = src;
    lightbox.style.display = "flex";
    requestAnimationFrame(() => lightbox.classList.add("visible"));
  }

  function hideLightbox() {
    lightbox.classList.remove("visible");
    setTimeout(() => { lightbox.style.display = "none"; lightboxImg.src = ""; }, 250);
  }

  document.getElementById("lightbox-close").addEventListener("click", hideLightbox);
  lightbox.addEventListener("click", e => { if (e.target === lightbox) hideLightbox(); });
  document.addEventListener("keydown", e => { if (e.key === "Escape" && lightbox.style.display !== "none") hideLightbox(); });

  // ── Price alert modal ─────────────────────────────────────────────────────
  let _pendingAlert = null;
  const alertModal = document.getElementById("alert-modal");

  function showAlertModal(btn) {
    _pendingAlert = {
      url: btn.dataset.url,
      name: btn.dataset.name,
      price: Number(btn.dataset.price),
      site: btn.dataset.site,
    };
    document.getElementById("alert-product-name").textContent = _pendingAlert.name;
    document.getElementById("alert-current-price").textContent = `Current price: PKR ${formatPrice(_pendingAlert.price)}`;
    document.getElementById("alert-target-input").value = Math.floor(_pendingAlert.price * 0.85);
    alertModal.style.display = "flex";
    requestAnimationFrame(() => alertModal.classList.add("visible"));
  }

  function hideAlertModal() {
    alertModal.classList.remove("visible");
    setTimeout(() => { alertModal.style.display = "none"; }, 220);
    _pendingAlert = null;
  }

  document.getElementById("alert-cancel-btn").addEventListener("click", hideAlertModal);
  alertModal.addEventListener("click", e => { if (e.target === alertModal) hideAlertModal(); });

  document.getElementById("alert-confirm-btn").addEventListener("click", async () => {
    if (!_pendingAlert) return;
    const target = Number(document.getElementById("alert-target-input").value);
    if (!target || target <= 0) return;
    await fetch("/alerts/add", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        product_url: _pendingAlert.url,
        product_name: _pendingAlert.name,
        current_price: _pendingAlert.price,
        target_price: target,
        website_source: _pendingAlert.site,
      }),
    });
    hideAlertModal();
    showShareToast("Price alert set!");
  });

  // ── Outfit modal ──────────────────────────────────────────────────────────
  let _pendingOutfitItem = null;
  const outfitModal = document.getElementById("outfit-modal");

  function showOutfitModal(btn) {
    _pendingOutfitItem = {
      product_name: btn.dataset.name,
      price: btn.dataset.price || null,
      image_url: btn.dataset.image || null,
      product_url: btn.dataset.url,
      website_source: btn.dataset.site,
      brand: btn.dataset.brand,
    };
    document.getElementById("outfit-modal-product").textContent = _pendingOutfitItem.product_name;
    outfitModal.style.display = "flex";
    requestAnimationFrame(() => outfitModal.classList.add("visible"));
  }

  function hideOutfitModal() {
    outfitModal.classList.remove("visible");
    setTimeout(() => { outfitModal.style.display = "none"; }, 220);
    _pendingOutfitItem = null;
  }

  document.getElementById("outfit-cancel-btn").addEventListener("click", hideOutfitModal);
  outfitModal.addEventListener("click", e => { if (e.target === outfitModal) hideOutfitModal(); });

  document.querySelectorAll(".outfit-pick-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      if (!_pendingOutfitItem) return;
      const outfit = JSON.parse(localStorage.getItem("webscaner_outfit") || "{}");
      outfit[btn.dataset.slot] = _pendingOutfitItem;
      localStorage.setItem("webscaner_outfit", JSON.stringify(outfit));
      hideOutfitModal();
      showShareToast(`Added to outfit as ${btn.dataset.slot}!`);
    });
  });

  // ── Active filter chips ───────────────────────────────────────────────────
  function buildFilterChips() {
    const container = document.getElementById("active-filters");
    const chips = [];
    if (gender)   chips.push({ label: gender.charAt(0).toUpperCase() + gender.slice(1), dot: null });
    if (colour)   chips.push({ label: colour, dot: colourDotStyle(colour) });
    if (fabric)   chips.push({ label: fabric, dot: null });
    if (shoeSize) chips.push({ label: `Size ${shoeSize}`, dot: null });
    if (shoeType) chips.push({ label: shoeType.charAt(0).toUpperCase() + shoeType.slice(1), dot: null });
    if (toySearch) chips.push({ label: `"${toySearch}"`, dot: null });
    if (minPrice) chips.push({ label: `From PKR ${minPrice.toLocaleString()}`, dot: null });
    if (maxPrice) chips.push({ label: `Up to PKR ${maxPrice.toLocaleString()}`, dot: null });

    container.innerHTML = chips.map(c => `
      <span class="filter-chip">
        ${c.dot
          ? `<span class="filter-chip-dot" style="${c.dot}"></span>`
          : `<svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="22 3 2 3 10 12.46 10 19 14 21 14 12.46 22 3"/></svg>`
        }
        ${escHtml(c.label)}
      </span>`
    ).join("");
  }

  // ── Escape helper ─────────────────────────────────────────────────────────
  function escHtml(str) {
    if (str == null) return "";
    return String(str)
      .replace(/&/g,"&amp;").replace(/</g,"&lt;")
      .replace(/>/g,"&gt;").replace(/"/g,"&quot;");
  }

  // ── Order confirmation modal ──────────────────────────────────────────────
  let _pendingOrder = null;

  const orderModal       = document.getElementById("order-modal");
  const modalBrandName   = document.getElementById("modal-brand-name");
  const modalProductName = document.getElementById("modal-product-name");

  function showOrderModal(product) {
    _pendingOrder = product;
    modalBrandName.textContent   = product.brand;
    modalProductName.textContent = product.name;
    orderModal.style.display     = "flex";
    requestAnimationFrame(() => orderModal.classList.add("visible"));
  }

  function hideOrderModal() {
    orderModal.classList.remove("visible");
    setTimeout(() => { orderModal.style.display = "none"; }, 220);
    _pendingOrder = null;
  }

  async function confirmOrder() {
    if (!_pendingOrder) return;
    const product = _pendingOrder;
    hideOrderModal();

    fetch("/order/log", {
      method:  "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        product_name:   product.name,
        product_url:    product.url,
        website_source: product.site,
        price:          product.price ? Number(product.price) : null,
      }),
    }).catch(() => {});

    window.open(product.url, "_blank", "noopener,noreferrer");
  }

  document.getElementById("modal-confirm-btn").addEventListener("click", confirmOrder);
  document.getElementById("modal-cancel-btn").addEventListener("click", hideOrderModal);
  orderModal.addEventListener("click", e => { if (e.target === orderModal) hideOrderModal(); });
  document.addEventListener("keydown", e => {
    if (e.key === "Escape" && _pendingOrder) hideOrderModal();
  });

  // ── Main: start scan ─────────────────────────────────────────────────────
  async function runScan() {
    if (!sites.length) {
      showError("No websites were selected. Please go back and select at least one.");
      return;
    }

    buildOverlayBrands();
    buildFilterChips();
    showSkeletons(Math.min(sites.length * 4, 12));
    await loadWishlist();

    try {
      const startResp = await fetch("/scan", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ sites, colour, fabric, gender, shoe_size: shoeSize, shoe_type: shoeType, toy_search: toySearch, min_price: minPrice, max_price: maxPrice }),
      });

      if (!startResp.ok) throw new Error(`Server error ${startResp.status}`);
      const { job_id, total } = await startResp.json();
      await pollStatus(job_id, total);

    } catch (err) {
      console.error(err);
      hideOverlay();
      showError(err.message || "Scan failed. Please check your connection and try again.");
    }
  }

  function showError(msg) {
    document.getElementById("product-grid").innerHTML = "";
    document.getElementById("error-message").textContent = msg;
    document.getElementById("error-state").style.display = "block";
  }

  function delay(ms) { return new Promise(r => setTimeout(r, ms)); }

  // ── Currency Conversion ───────────────────────────────────────────────
  let _currencyRates = { PKR: 1 };
  let _currentCurrency = "PKR";

  fetch("/api/currencies").then(r => r.json()).then(d => {
    _currencyRates = d.rates || { PKR: 1 };
  }).catch(() => {});

  document.getElementById("currency-select").addEventListener("change", e => {
    _currentCurrency = e.target.value;
    refreshView();
  });

  function convertPrice(pkrPrice) {
    if (pkrPrice == null) return null;
    const rate = _currencyRates[_currentCurrency] || 1;
    return Math.round(pkrPrice * rate * 100) / 100;
  }

  function currencySymbol() {
    const symbols = { PKR: "PKR", USD: "$", GBP: "\u00a3", EUR: "\u20ac", AED: "AED", SAR: "SAR" };
    return symbols[_currentCurrency] || _currentCurrency;
  }

  // Override formatPrice to respect current currency
  const _origFormatPrice = formatPrice;
  formatPrice = function(price) {
    if (price == null) return null;
    const converted = convertPrice(Number(price));
    if (_currentCurrency === "PKR") return Number(price).toLocaleString("en-PK");
    return converted.toLocaleString("en-US", { minimumFractionDigits: 0, maximumFractionDigits: 0 });
  };

  // ── Export CSV ────────────────────────────────────────────────────────
  document.getElementById("btn-export-csv").addEventListener("click", async () => {
    if (!_allProducts.length) {
      showShareToast("No products to export");
      return;
    }
    try {
      const resp = await fetch("/api/export-csv", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ products: _allProducts }),
      });
      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "webscaner-results.csv";
      a.click();
      URL.revokeObjectURL(url);
      showShareToast("CSV downloaded!");
    } catch {
      showShareToast("Export failed");
    }
  });

  // ── Bulk Select Mode ──────────────────────────────────────────────────
  let _bulkMode = false;
  let _bulkSelected = new Set();

  document.getElementById("btn-bulk-select").addEventListener("click", () => {
    _bulkMode = !_bulkMode;
    document.getElementById("btn-bulk-select").classList.toggle("active", _bulkMode);
    document.getElementById("bulk-bar").style.display = _bulkMode ? "flex" : "none";
    _bulkSelected.clear();
    updateBulkCount();
    // Toggle checkboxes on cards
    document.querySelectorAll(".product-card").forEach(card => {
      card.classList.toggle("bulk-selectable", _bulkMode);
      card.classList.remove("bulk-selected");
    });
  });

  document.getElementById("bulk-cancel-btn").addEventListener("click", () => {
    _bulkMode = false;
    document.getElementById("btn-bulk-select").classList.remove("active");
    document.getElementById("bulk-bar").style.display = "none";
    _bulkSelected.clear();
    document.querySelectorAll(".product-card").forEach(card => {
      card.classList.remove("bulk-selectable", "bulk-selected");
    });
  });

  function updateBulkCount() {
    document.getElementById("bulk-count").textContent = _bulkSelected.size + " selected";
  }

  // Bulk select click on cards
  document.getElementById("product-grid").addEventListener("click", e => {
    if (!_bulkMode) return;
    const card = e.target.closest(".product-card");
    if (!card) return;
    // Don't toggle if clicking action buttons
    if (e.target.closest(".img-action-btn") || e.target.closest(".btn-view") || e.target.closest(".btn-order")) return;
    const url = card.querySelector(".btn-view")?.href;
    if (!url) return;
    if (_bulkSelected.has(url)) {
      _bulkSelected.delete(url);
      card.classList.remove("bulk-selected");
    } else {
      _bulkSelected.add(url);
      card.classList.add("bulk-selected");
    }
    updateBulkCount();
  });

  // Bulk add to wishlist
  document.getElementById("bulk-wishlist-btn").addEventListener("click", async () => {
    if (!_bulkSelected.size || !isLoggedIn) {
      showShareToast(isLoggedIn ? "No products selected" : "Please sign in first");
      return;
    }
    const products = _allProducts.filter(p => _bulkSelected.has(p.product_url));
    await fetch("/wishlist/bulk-add", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ products: products.map(p => ({
        product_url: p.product_url,
        product_name: p.product_name,
        price: p.price,
        image_url: p.image_url,
        website_source: p.website_source_name || p.website_source,
      })) }),
    });
    showShareToast(`${products.length} items added to wishlist!`);
  });

  // Bulk compare
  document.getElementById("bulk-compare-btn").addEventListener("click", () => {
    if (_bulkSelected.size < 2) {
      showShareToast("Select at least 2 products to compare");
      return;
    }
    const products = _allProducts
      .filter(p => _bulkSelected.has(p.product_url))
      .slice(0, 3)
      .map(p => ({
        product_name: p.product_name,
        product_url: p.product_url,
        price: p.price,
        image_url: p.image_url,
        colour: p.colour,
        fabric: p.fabric,
        brand: BRAND_META[p.website_source_name || p.website_source]?.label || p.website_source,
        website_source: p.website_source_name || p.website_source,
      }));
    localStorage.setItem("webscaner_compare", JSON.stringify(products));
    window.location.href = "/compare";
  });

  // ── Compare via action button on card ─────────────────────────────────
  document.getElementById("product-grid").addEventListener("click", e => {
    const cmpBtn = e.target.closest(".btn-compare-add");
    if (!cmpBtn) return;
    const items = JSON.parse(localStorage.getItem("webscaner_compare") || "[]");
    if (items.length >= 3) {
      showShareToast("Maximum 3 items for comparison");
      return;
    }
    const item = {
      product_name: cmpBtn.dataset.name,
      product_url: cmpBtn.dataset.url,
      price: cmpBtn.dataset.price || null,
      image_url: cmpBtn.dataset.image || null,
      colour: cmpBtn.dataset.colour || null,
      fabric: cmpBtn.dataset.fabric || null,
      brand: cmpBtn.dataset.brand || null,
      website_source: cmpBtn.dataset.site || null,
    };
    if (!items.find(i => i.product_url === item.product_url)) {
      items.push(item);
      localStorage.setItem("webscaner_compare", JSON.stringify(items));
    }
    updateCompareFab();
    showShareToast("Added to compare!");
  });

  function updateCompareFab() {
    const items = JSON.parse(localStorage.getItem("webscaner_compare") || "[]");
    const fab = document.getElementById("compare-fab");
    if (items.length > 0) {
      fab.style.display = "flex";
      document.getElementById("compare-count").textContent = items.length;
    } else {
      fab.style.display = "none";
    }
  }
  updateCompareFab();

  // ── Size Guide Modal ──────────────────────────────────────────────────
  const sizeModal = document.getElementById("size-guide-modal");

  document.getElementById("btn-size-guide").addEventListener("click", () => {
    sizeModal.style.display = "flex";
    requestAnimationFrame(() => sizeModal.classList.add("visible"));
    loadSizeGuide("fashion");
  });

  document.getElementById("size-guide-close").addEventListener("click", () => {
    sizeModal.classList.remove("visible");
    setTimeout(() => { sizeModal.style.display = "none"; }, 220);
  });
  sizeModal.addEventListener("click", e => { if (e.target === sizeModal) { sizeModal.classList.remove("visible"); setTimeout(() => { sizeModal.style.display = "none"; }, 220); }});

  document.querySelectorAll(".size-guide-tab").forEach(tab => {
    tab.addEventListener("click", () => {
      document.querySelectorAll(".size-guide-tab").forEach(t => t.classList.remove("active"));
      tab.classList.add("active");
      loadSizeGuide(tab.dataset.cat);
    });
  });

  async function loadSizeGuide(category) {
    try {
      const r = await fetch(`/api/size-guide?category=${category}`);
      const data = await r.json();
      const table = document.getElementById("size-guide-table");
      table.innerHTML = `
        <table class="size-table">
          <thead><tr>${data.headers.map(h => `<th>${h}</th>`).join("")}</tr></thead>
          <tbody>${data.rows.map(row => `<tr>${row.map(c => `<td>${c}</td>`).join("")}</tr>`).join("")}</tbody>
        </table>`;
    } catch {
      document.getElementById("size-guide-table").innerHTML = "<p>Failed to load size guide</p>";
    }
  }

  // ── Recently Viewed Tracking ──────────────────────────────────────────
  function trackProductView(product) {
    // Save to localStorage
    const views = JSON.parse(localStorage.getItem("webscaner_recent") || "[]");
    const filtered = views.filter(v => v.product_url !== product.product_url);
    filtered.unshift({
      product_name: product.product_name,
      product_url: product.product_url,
      image_url: product.image_url,
      price: product.price,
      website_source: product.website_source_name || product.website_source,
      viewed_at: new Date().toISOString(),
    });
    localStorage.setItem("webscaner_recent", JSON.stringify(filtered.slice(0, 20)));

    // Also record server-side
    fetch("/api/recently-viewed/add", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        product_url: product.product_url,
        product_name: product.product_name,
        image_url: product.image_url,
        price: product.price,
        website_source: product.website_source_name || product.website_source,
      }),
    }).catch(() => {});
  }

  // Hook into View button clicks to track views
  document.getElementById("product-grid").addEventListener("click", e => {
    const viewBtn = e.target.closest(".btn-view");
    if (!viewBtn) return;
    const card = viewBtn.closest(".product-card");
    if (!card) return;
    const orderBtn = card.querySelector(".btn-order");
    if (orderBtn) {
      trackProductView({
        product_name: orderBtn.dataset.name,
        product_url: orderBtn.dataset.url,
        image_url: card.querySelector(".product-img-zoomable")?.src || "",
        price: orderBtn.dataset.price,
        website_source_name: orderBtn.dataset.site,
      });
    }
  });

  // ── Notification Bell ─────────────────────────────────────────────────
  function initNotificationBell() {
    if (!isLoggedIn) return;
    const bellBtn = document.getElementById("notif-bell");
    const dropdown = document.getElementById("notif-dropdown");
    if (!bellBtn || !dropdown) return;

    bellBtn.addEventListener("click", async (e) => {
      e.stopPropagation();
      const isVisible = dropdown.style.display === "block";
      dropdown.style.display = isVisible ? "none" : "block";
      if (!isVisible) {
        try {
          const r = await fetch("/api/notifications");
          const d = await r.json();
          const list = document.getElementById("notif-list");
          if (!d.notifications.length) {
            list.innerHTML = '<div class="notif-empty">No notifications yet</div>';
          } else {
            list.innerHTML = d.notifications.map(n => `
              <div class="notif-item ${n.is_read ? '' : 'notif-unread'}" data-id="${n.id}">
                <div class="notif-item-icon">
                  ${n.type === 'price_drop' ? '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="var(--success)" stroke-width="2"><polyline points="23 18 13.5 8.5 8.5 13.5 1 6"/></svg>'
                    : '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="var(--accent)" stroke-width="2"><path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/></svg>'}
                </div>
                <div class="notif-item-body">
                  <strong>${escHtml(n.title)}</strong>
                  ${n.body ? `<span>${escHtml(n.body)}</span>` : ''}
                  <small>${n.created_at}</small>
                </div>
              </div>
            `).join("");
          }
          // Update badge
          const badge = document.getElementById("notif-badge");
          if (badge) {
            badge.textContent = d.unread_count;
            badge.style.display = d.unread_count > 0 ? "flex" : "none";
          }
        } catch { /* ignore */ }
      }
    });

    document.getElementById("notif-mark-all")?.addEventListener("click", async () => {
      await fetch("/api/notifications/read", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({}),
      });
      const badge = document.getElementById("notif-badge");
      if (badge) badge.style.display = "none";
      document.querySelectorAll(".notif-unread").forEach(el => el.classList.remove("notif-unread"));
      showShareToast("All notifications marked as read");
    });

    // Close dropdown on outside click
    document.addEventListener("click", e => {
      if (!dropdown.contains(e.target) && e.target !== bellBtn && !bellBtn.contains(e.target)) {
        dropdown.style.display = "none";
      }
    });
  }
  initNotificationBell();

  // ── Product Ratings (simulated) ───────────────────────────────────────
  function generateRating(productName) {
    // Generate a consistent pseudo-random rating from product name
    let hash = 0;
    for (let i = 0; i < productName.length; i++) {
      hash = ((hash << 5) - hash + productName.charCodeAt(i)) | 0;
    }
    const base = 3.0 + (Math.abs(hash) % 20) / 10; // 3.0 to 4.9
    return Math.min(base, 4.9);
  }

  function renderStars(rating) {
    const full = Math.floor(rating);
    const half = rating - full >= 0.5 ? 1 : 0;
    const empty = 5 - full - half;
    let html = '';
    for (let i = 0; i < full; i++) html += '<svg width="12" height="12" viewBox="0 0 24 24" fill="var(--accent)" stroke="var(--accent)" stroke-width="1"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>';
    for (let i = 0; i < half; i++) html += '<svg width="12" height="12" viewBox="0 0 24 24" fill="var(--accent)" stroke="var(--accent)" stroke-width="1" opacity=".5"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>';
    for (let i = 0; i < empty; i++) html += '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="var(--text-light)" stroke-width="1"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>';
    return html;
  }

  // ── Sparkline Price History ────────────────────────────────────────────
  function renderSparkline(data, width, height) {
    if (!data.length) return "";
    const prices = data.map(d => d.price);
    const min = Math.min(...prices);
    const max = Math.max(...prices);
    const range = max - min || 1;
    const step = width / (prices.length - 1 || 1);
    const points = prices.map((p, i) =>
      `${i * step},${height - ((p - min) / range) * (height - 4) - 2}`
    ).join(" ");
    const trend = prices[prices.length - 1] <= prices[0] ? "var(--success)" : "#e74c3c";
    return `<svg width="${width}" height="${height}" class="sparkline-svg">
      <polyline points="${points}" fill="none" stroke="${trend}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
    </svg>`;
  }

  // ── Dark Mode System Preference Auto-Detect ───────────────────────────
  (function detectSystemTheme() {
    const stored = localStorage.getItem("theme");
    if (stored) return; // User has explicitly set a preference
    if (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches) {
      document.documentElement.setAttribute("data-theme", "dark");
    }
    window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", e => {
      if (localStorage.getItem("theme")) return;
      if (e.matches) document.documentElement.setAttribute("data-theme", "dark");
      else document.documentElement.removeAttribute("data-theme");
    });
  })();

  runScan();
});
