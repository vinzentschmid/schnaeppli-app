// SchnäppleJäger Frontend
let THRESHOLD = 7;

const $ = (id) => document.getElementById(id);
const api = async (url, opts) => {
  const r = await fetch(url, opts);
  if (!r.ok) throw new Error(await r.text());
  return r.json();
};
const esc = (s) => (s == null ? "" : String(s).replace(/[&<>"]/g,
  (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c])));

// ---------- Funde laden & rendern ----------
async function loadFinds() {
  const showHidden = $("showHidden").checked;
  const data = await api(`/api/finds?include_hidden=${showHidden}`);
  THRESHOLD = data.threshold;
  const visible = data.visible || [];
  const hidden = data.hidden || [];

  $("subline").textContent =
    `${visible.length} sichtbare Funde · Schwelle ${THRESHOLD}/10 · ` +
    (showHidden ? `${hidden.length} ausgeblendet (eingeblendet)` : `${data.hidden_count || 0} ausgeblendet`);
  $("hiddenInfo").textContent = "";

  const grid = $("grid");
  grid.innerHTML = "";
  const all = showHidden ? visible.concat(hidden) : visible;
  if (!all.length) {
    grid.innerHTML = `<div class="empty">Noch keine Funde. Der SchnäppleJäger-Agent legt sie automatisch ab,
      sobald er läuft.</div>`;
    return;
  }
  all.forEach((f, i) => grid.appendChild(card(f, i + 1)));
}

function card(f, rank) {
  const el = document.createElement("div");
  el.className = "card" + (f.user_rating && f.user_rating < THRESHOLD ? " fade" : "");
  const savings = f.savings_pct != null ? `≈ ${Math.round(f.savings_pct)} % unter Markt` : "";
  const market = f.market_price ? `vs. <span class="strike">${esc(f.market_price)}</span>` : "";
  const dots = [...Array(10)].map((_, k) => {
    const n = k + 1;
    const on = f.user_rating === n ? " on" + (n < THRESHOLD ? " lo" : "") : "";
    return `<button class="dot${on}" data-id="${f.id}" data-v="${n}">${n}</button>`;
  }).join("");

  el.innerHTML = `
    <img src="${esc(f.image_url) || ""}" alt="" onerror="this.style.visibility='hidden'">
    <div class="body">
      <span class="rank">#${rank}${f.score != null ? " · Score " + f.score : ""}</span>
      <div class="ttl">${esc(f.title)}</div>
      <div class="price"><b>${esc(f.price) || "Preis prüfen"}</b> ${market}
        ${savings ? `· <span style="color:var(--good)">${savings}</span>` : ""}</div>
      <div class="meta">
        ${f.location ? "📍 " + esc(f.location) : ""}
        ${f.designer ? " · 🏷️ " + esc(f.designer) : ""}
        ${f.style_fit != null ? " · Stil " + f.style_fit + "/5" : ""}
        ${f.source ? " · " + esc(f.source) : ""}
        ${f.status !== "active" ? ` · <span style="color:var(--bad)">${esc(f.status)}</span>` : ""}
      </div>
      ${f.reason ? `<div class="why">${esc(f.reason)}</div>` : ""}
      <div class="rate">
        <span class="lbl">Deine Bewertung:</span>${dots}
        <span class="rated" id="rated-${f.id}">${f.user_rating ? "→ " + f.user_rating + "/10" : ""}</span>
      </div>
      <div class="actions">
        <a class="btn" href="${esc(f.link)}" target="_blank" rel="noopener">Zum Inserat →</a>
        <button class="btn ghost" data-sold="${f.id}">Verkauft / entfernen</button>
      </div>
    </div>`;
  return el;
}

// ---------- Events (delegiert) ----------
$("grid").addEventListener("click", async (e) => {
  const dot = e.target.closest(".dot");
  if (dot) {
    const id = dot.dataset.id, v = +dot.dataset.v;
    const res = await api(`/api/finds/${id}/rating`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ value: v }),
    });
    $("rated-" + id).textContent = "→ " + v + "/10";
    // Unter Schwelle -> ausblenden (nach kurzer Animation neu laden)
    if (v < res.threshold) setTimeout(loadFinds, 350);
    else dot.closest(".card").classList.remove("fade");
    return;
  }
  const sold = e.target.closest("[data-sold]");
  if (sold) {
    await api(`/api/finds/${sold.dataset.sold}/status`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status: "sold" }),
    });
    loadFinds();
  }
});
$("showHidden").addEventListener("change", loadFinds);

// ---------- Konfiguration ----------
const list = (s) => (s || "").split(",").map((x) => x.trim()).filter(Boolean);
const join = (a) => (a || []).join(", ");

async function openConfig() {
  const c = await api("/api/config");
  $("c_name").value = c.profile_name || "";
  const L = c.location || {}, T = c.taste || {}, R = c.rules || {};
  $("c_country").value = L.country || ""; $("c_region").value = L.region || "";
  $("c_city").value = L.city || ""; $("c_plz").value = L.postal_code || "";
  $("c_radius").value = L.radius_km ?? "";
  $("c_styles").value = join(T.styles); $("c_materials").value = join(T.materials);
  $("c_colors").value = join(T.colors); $("c_designers").value = join(T.favorite_designers);
  $("c_avoid").value = join(T.avoid);
  $("c_savings").value = R.min_savings_pct ?? ""; $("c_maxprice").value = R.max_price ?? "";
  $("c_threshold").value = R.rating_threshold ?? 7;
  $("configModal").classList.add("open");
}

async function saveConfig() {
  const data = {
    profile_name: $("c_name").value.trim() || "Mein Profil",
    location: {
      country: $("c_country").value.trim(), region: $("c_region").value.trim(),
      city: $("c_city").value.trim(), postal_code: $("c_plz").value.trim(),
      radius_km: +$("c_radius").value || 0,
    },
    taste: {
      styles: list($("c_styles").value), materials: list($("c_materials").value),
      colors: list($("c_colors").value), favorite_designers: list($("c_designers").value),
      avoid: list($("c_avoid").value),
    },
    rules: {
      min_savings_pct: +$("c_savings").value || 0,
      max_price: $("c_maxprice").value ? +$("c_maxprice").value : null,
      rating_threshold: +$("c_threshold").value || 7,
    },
  };
  await api("/api/config", {
    method: "PUT", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ data }),
  });
  $("configModal").classList.remove("open");
  loadFinds();
}

$("openConfig").addEventListener("click", openConfig);
$("closeConfig").addEventListener("click", () => $("configModal").classList.remove("open"));
$("saveConfig").addEventListener("click", saveConfig);
$("configModal").addEventListener("click", (e) => {
  if (e.target === $("configModal")) $("configModal").classList.remove("open");
});

loadFinds();
