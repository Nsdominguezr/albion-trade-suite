const CITY_COORDS = {
  "Fort Sterling": { x: 215, y: 40, color: "#94a3b8", short: "FS" },
  "Thetford": { x: 78, y: 78, color: "#8b7aa8", short: "TH" },
  "Lymhurst": { x: 345, y: 125, color: "#689f7c", short: "LY" },
  "Martlock": { x: 64, y: 165, color: "#6b8ba4", short: "ML" },
  "Bridgewatch": { x: 215, y: 212, color: "#b59669", short: "BW" },
  "Caerleon": { x: 205, y: 124, color: "#a66363", short: "CL" },
  "Black Market": { x: 278, y: 102, color: "#b05c65", short: "BM" },
  "Brecilien": { x: 356, y: 46, color: "#6b9a94", short: "BR" },
};

const SERVER_LABELS = {
  west: "Américas (west)",
  europe: "Europa (europe)",
  east: "Asia (east)",
};

const state = {
  server: "west",
  premium: true,
  tab: "inspector",
  familyKey: "2H_AXE_AVALON",
  tier: 6,
  enchant: 2,
  quality: 2,
  currentItemView: null,
  arbTier: "all",
  arbStrategy: "bm_instant",
  arbBuyMode: "direct",
  arbResults: [],
  arbSelectedKey: null,
  arbExpandedGroups: new Set(),
  craftMode: "gear",
  recipeKey: "bag_t4",
  craftOutputId: null,
  craftFamilyData: null,
  craftTier: 4,
  craftEnchant: 0,
  craftTotalIndexed: 0,
  mountKey: "swiftclaw_t5",
  mountOutputId: null,
  mountFlow: "full",
  goldPrice: 0,
  goldLoadedServer: null,
  goldLoadedAt: 0,
  craftRecipes: null,
  mountRecipes: null,
  lastWidth: window.innerWidth,
  buildType: "solo",
};

const fmt = (n) => (n === null || n === undefined ? "—" : Math.round(n).toLocaleString("es-ES"));

function agePill(min) {
  if (min === null || min === undefined) return `<span class="text-muted font-mono">—</span>`;
  if (min <= 15) return `<span class="px-2 py-0.5 rounded-full border bg-sage-soft text-sage font-mono text-[10px]">${min}m</span>`;
  if (min <= 60) return `<span class="px-2 py-0.5 rounded-full border bg-brass-soft text-brass font-mono text-[10px]">${min}m</span>`;
  const hrs = Math.round(min / 60);
  return `<span class="px-2 py-0.5 rounded-full border bg-terracotta-soft text-terracotta font-mono text-[10px]">${hrs}h</span>`;
}

function imgTag(url, alt, cls = "w-full h-full object-contain") {
  return `<img src="${url}" alt="${alt}" loading="lazy" decoding="async" class="${cls}" onerror="this.style.opacity='0.25'" />`;
}

const RECENT_SEARCHES_KEY = "albion_recent_searches_v1";

function getRecentSearches() {
  try {
    const raw = localStorage.getItem(RECENT_SEARCHES_KEY);
    const list = raw ? JSON.parse(raw) : [];
    return Array.isArray(list) ? list : [];
  } catch {
    return [];
  }
}

function saveRecentSearch(entry) {
  if (!entry || !entry.family_key) return;
  try {
    const clean = {
      family_key: entry.family_key,
      name_es: entry.name_es || entry.family_key,
      name_en: entry.name_en || "",
      category: entry.category || "",
      tier: entry.tier || null,
      enchant: entry.enchant ?? null,
    };
    const next = [clean, ...getRecentSearches().filter((x) => x.family_key !== clean.family_key)].slice(0, 8);
    localStorage.setItem(RECENT_SEARCHES_KEY, JSON.stringify(next));
  } catch {
    // localStorage no disponible
  }
}

function clearRecentSearches() {
  try {
    localStorage.removeItem(RECENT_SEARCHES_KEY);
  } catch {
    // ignorar
  }
}

function showNotice(message, tone = "warn") {
  const box = document.getElementById("globalNotice");
  const txt = document.getElementById("globalNoticeText");
  if (!box || !txt) return;
  const cls =
    tone === "error"
      ? "bg-terracotta-soft text-terracotta"
      : tone === "ok"
        ? "bg-sage-soft text-sage"
        : "bg-brass-soft text-brass";
  box.className = `glass-panel rounded-2xl px-4 py-3 border text-xs flex items-center justify-between gap-3 ${cls}`;
  txt.textContent = message;
  box.classList.remove("hidden");
}

function hideNotice() {
  const box = document.getElementById("globalNotice");
  if (box) box.classList.add("hidden");
}

document.getElementById("closeGlobalNotice")?.addEventListener("click", hideNotice);

async function parseErrorResponse(res) {
  try {
    const data = await res.json();
    if (data && data.detail) return String(data.detail);
  } catch {
    // respuesta no JSON
  }
  return `HTTP ${res.status}`;
}

async function apiGet(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(await parseErrorResponse(res));
  return res.json();
}

async function apiPost(url, body) {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(await parseErrorResponse(res));
  return res.json();
}

function updateTopControls() {
  document.querySelectorAll(".server-btn").forEach((b) => {
    const active = b.dataset.server === state.server;
    b.className = `server-btn px-2.5 py-1.5 rounded-lg font-medium transition ${active ? "neo-pill text-white" : "text-muted"}`;
  });
  document.getElementById("serverLabel").textContent = SERVER_LABELS[state.server];
  document.getElementById("premiumDot").className = `w-2 h-2 rounded-full ${state.premium ? "bg-[#c9a66b]" : "bg-zinc-500"}`;
  document.getElementById("premiumText").textContent = state.premium ? "Premium (4%)" : "Sin Premium (8%)";

  ["inspector", "arbitrage", "crafting", "gold", "builds"].forEach((t) => {
    const el = document.getElementById(`tab-${t}`);
    el.classList.toggle("hidden", state.tab !== t);
    if (t !== "crafting" && t !== "builds" && t !== "arbitrage") {
      el.classList.toggle("grid", state.tab === t);
    }
  });
  document.querySelectorAll(".tab-btn").forEach((b) => {
    const active = b.dataset.tab === state.tab;
    b.className = `tab-btn shrink-0 px-3 py-2 rounded-lg text-xs font-semibold transition ${active ? "neo-pill text-white" : "text-muted"}`;
  });
}

async function loadHealth() {
  try {
    const data = await apiGet("/api/health");
    document.getElementById("catalogStatusBadge").textContent = `Catálogo ES/EN: ${fmt(data.catalog_items)} ítems`;
  } catch {
    document.getElementById("catalogStatusBadge").textContent = "Catálogo sin conexión";
  }
}

async function loadInspector() {
  const tag = document.getElementById("inspLoadingTag");
  tag.classList.remove("hidden");
  try {
    const params = new URLSearchParams({
      tier: state.tier,
      enchant: state.enchant,
      quality: state.quality,
      server: state.server,
    });
    const data = await apiGet(`/api/item/${encodeURIComponent(state.familyKey)}?${params}`);
    state.currentItemView = data;
    state.tier = data.item.tier;
    state.enchant = data.item.enchant;

    document.getElementById("inspIcon").innerHTML = imgTag(data.item.icon_url, data.item.name_es);
    document.getElementById("inspTitle").textContent = data.item.name_es;
    document.getElementById("inspSubtitle").textContent = `${data.item.name_en} · ${data.item.category}`;
    document.getElementById("inspId").textContent = `${data.item.unique_name} · Q${data.item.quality}`;

    const tierSet = data.available_tiers.some((t) => t < 4) ? data.available_tiers : [4, 5, 6, 7, 8];
    document.getElementById("tierBtns").innerHTML = tierSet.map((t) => {
      const avail = data.available_tiers.includes(t);
      const active = state.tier === t;
      const label = t === 0 ? "Único" : `T${t}`;
      return `<button type="button" data-tier="${t}" ${avail ? "" : "disabled"} class="py-1.5 rounded-lg text-xs font-mono transition ${
        active ? "neo-pill text-brass font-bold" : avail ? "text-muted hover:text-white" : "opacity-25 cursor-not-allowed"
      }">${label}</button>`;
    }).join("");
    document.querySelectorAll("[data-tier]").forEach((b) => b.addEventListener("click", () => {
      state.tier = Number(b.dataset.tier);
      loadInspector();
    }));

    document.getElementById("enchantBtns").innerHTML = [0, 1, 2, 3, 4].map((e) => {
      const avail = data.available_enchants.includes(e);
      const active = state.enchant === e;
      return `<button type="button" data-ench="${e}" ${avail ? "" : "disabled"} class="py-1.5 rounded-lg text-xs font-mono transition ${
        active ? "neo-pill text-brass font-bold" : avail ? "text-muted hover:text-white" : "opacity-25 cursor-not-allowed"
      }">.${e}</button>`;
    }).join("");
    document.querySelectorAll("[data-ench]").forEach((b) => b.addEventListener("click", () => {
      state.enchant = Number(b.dataset.ench);
      loadInspector();
    }));

    document.getElementById("qualityBtns").innerHTML = [1, 2, 3, 4, 5].map((q) => {
      const active = state.quality === q;
      return `<button type="button" data-qual="${q}" class="py-1.5 rounded-lg text-xs font-mono transition ${
        active ? "neo-pill text-brass font-bold" : "text-muted hover:text-white"
      }">Q${q}</button>`;
    }).join("");
    document.querySelectorAll("[data-qual]").forEach((b) => b.addEventListener("click", () => {
      state.quality = Number(b.dataset.qual);
      loadInspector();
    }));

    document.getElementById("inspBestBuy").textContent = data.best_buy ? `${fmt(data.best_buy.sell_min)} s` : "Sin ofertas";
    document.getElementById("inspBestBuyCity").textContent = data.best_buy ? data.best_buy.city : "—";
    document.getElementById("inspBestSell").textContent = data.best_sell ? `${fmt(data.best_sell.price)} s` : "Sin ofertas";
    document.getElementById("inspBestSellCity").textContent = data.best_sell ? data.best_sell.city : "—";

    document.getElementById("inspMarketsBody").innerHTML = data.markets.map((m) => `
      <tr class="hover:bg-white/5 transition">
        <td class="py-2.5 px-4 font-medium">${m.city}</td>
        <td class="py-2.5 px-3 text-right font-mono tabular-nums">${fmt(m.sell_min)}</td>
        <td class="py-2.5 px-3 text-right font-mono tabular-nums text-muted">${fmt(m.sell_max)}</td>
        <td class="py-2.5 px-3 text-right font-mono tabular-nums ${m.city === "Black Market" ? "text-brass font-semibold" : ""}">${fmt(m.buy_max)}</td>
        <td class="py-2.5 px-3 text-right font-mono tabular-nums text-muted">${m.spread_pct !== null ? m.spread_pct + "%" : "—"}</td>
        <td class="py-2.5 px-4 text-right">${agePill(m.age_min)}</td>
      </tr>
    `).join("");

    document.getElementById("inspMarketsMobile").innerHTML = data.markets.map((m) => `
      <div class="p-3.5 space-y-2">
        <div class="flex items-center justify-between"><span class="text-xs font-semibold">${m.city}</span>${agePill(m.age_min)}</div>
        <div class="grid grid-cols-3 gap-2 text-[11px]">
          <div class="neo-well rounded-lg p-2"><div class="text-[10px] text-muted">Sell Min</div><div class="font-mono font-semibold">${fmt(m.sell_min)}</div></div>
          <div class="neo-well rounded-lg p-2"><div class="text-[10px] text-muted">Buy Max</div><div class="font-mono font-semibold">${fmt(m.buy_max)}</div></div>
          <div class="neo-well rounded-lg p-2"><div class="text-[10px] text-muted">Spread</div><div class="font-mono">${m.spread_pct !== null ? m.spread_pct + "%" : "—"}</div></div>
        </div>
      </div>
    `).join("");

    const hasAnyPrice = data.markets.some((m) => m.sell_min !== null || m.buy_max !== null);
    if (!hasAnyPrice) {
      showNotice(`La API de AODP no tiene precios recientes reportados para ${data.item.unique_name} (Q${data.item.quality}) en ${SERVER_LABELS[state.server]}.`, "warn");
    } else {
      hideNotice();
    }

    saveRecentSearch({
      family_key: data.item.family_key,
      name_es: data.item.name_es,
      name_en: data.item.name_en,
      category: data.item.category,
      tier: data.item.tier,
      enchant: data.item.enchant,
    });

    document.getElementById("qualityMatrixBody").innerHTML = data.quality_matrix.map((row) => `
      <tr>
        <td class="py-2 px-2 text-left font-sans font-medium">${row.city}</td>
        ${[1, 2, 3, 4, 5].map((q) => `<td class="py-2 px-2 ${q === state.quality ? "text-brass font-bold" : ""}">${fmt(row[`q${q}`])}</td>`).join("")}
      </tr>
    `).join("") || `<tr><td colspan="6" class="py-4 text-center text-muted font-sans">Sin datos de calidad recientes en AODP.</td></tr>`;

    document.getElementById("inspChartCity").textContent = data.history_city;
    const histCanvas = document.getElementById("inspHistoryChart");
    const histEmpty = document.getElementById("inspHistoryEmpty");
    if (data.history.length) {
      histEmpty.classList.add("hidden");
      histCanvas.classList.remove("hidden");
      drawComboChart(
        "inspHistoryChart",
        data.history.map((h) => h.avg_price),
        data.history.map((h) => h.item_count),
        data.history.map((h) => h.timestamp.slice(5)),
        "#52b788"
      );
    } else {
      histCanvas.classList.add("hidden");
      histEmpty.textContent = "Sin historial reciente en AODP para esta variante.";
      histEmpty.classList.remove("hidden");
    }
  } catch (err) {
    const errMsg = `No se pudieron cargar los precios desde AODP: ${err.message}`;
    document.getElementById("inspMarketsBody").innerHTML = `<tr><td colspan="6" class="p-6 text-center text-terracotta">${errMsg}</td></tr>`;
    document.getElementById("inspMarketsMobile").innerHTML = `<div class="p-5 text-center text-xs text-terracotta">${errMsg}</div>`;
    document.getElementById("qualityMatrixBody").innerHTML = `<tr><td colspan="6" class="py-4 text-center text-terracotta font-sans">${errMsg}</td></tr>`;
    document.getElementById("inspHistoryChart").classList.add("hidden");
    const histEmpty = document.getElementById("inspHistoryEmpty");
    histEmpty.textContent = "Historial no disponible por fallo de conexión con AODP.";
    histEmpty.classList.remove("hidden");
    showNotice(errMsg, "error");
  } finally {
    tag.classList.add("hidden");
  }
}

const ARB_STRAT_HINTS = {
  bm_instant: "Compra barato en ciudad real y vende directo a las órdenes del Black Market (4% / 8% impuesto, sin esperar).",
  bm_order: "Compra barato en ciudad real y publica orden de venta en el Black Market (-1s sobre mínimo, 6.5% / 10.5% impuesto + 2.5% setup; requiere esperar demanda BM).",
  caerleon_sell: "Compra en ciudad real y publica orden de venta en el mercado de Caerleon (6.5% / 10.5% impuesto).",
  royal_to_royal: "Compra y vende solo entre ciudades reales seguras (0% riesgo de Zona Roja).",
};

function formatAgeShort(min) {
  if (min === null || min === undefined) return "—";
  if (min < 60) return `${min}m`;
  const h = Math.floor(min / 60);
  const m = min % 60;
  return m ? `${h}h ${m}m` : `${h}h`;
}

let arbSnapshotTimer = null;

function updateSnapshotUI(snap) {
  const btn = document.getElementById("arbSnapshotBtn");
  const badge = document.getElementById("arbSnapshotBadge");
  const wrap = document.getElementById("arbSnapshotProgressWrap");
  const bar = document.getElementById("arbSnapshotProgressBar");
  if (!btn || !badge || !wrap || !bar || !snap) return;

  if (snap.running) {
    btn.disabled = true;
    btn.textContent = `Escaneando ${snap.done_batches}/${snap.total_batches || 71}...`;
    badge.textContent = `${snap.pct || 0}% (${fmt(snap.total_items || 5601)} ítems)`;
    badge.className = "text-[10px] font-mono text-brass";
    wrap.classList.remove("hidden");
    bar.style.width = `${Math.max(4, snap.pct || 0)}%`;
  } else {
    btn.disabled = false;
    wrap.classList.add("hidden");
    if (snap.error) {
      btn.textContent = "Reintentar Snapshot Completo";
      badge.textContent = "Error snapshot";
      badge.className = "text-[10px] font-mono text-terracotta";
    } else if (snap.active) {
      const mins = Math.floor((snap.age_seconds || 0) / 60);
      btn.textContent = "Actualizar Snapshot";
      badge.textContent = `Snapshot ${fmt(snap.total_items)} ítems · hace ${mins}m`;
      badge.className = "text-[10px] font-mono text-sage";
    } else {
      btn.textContent = "Snapshot Completo (5.601 ítems)";
      badge.textContent = "Sin snapshot activo";
      badge.className = "text-[10px] font-mono text-muted";
    }
  }
}

async function pollSnapshotUntilDone() {
  clearTimeout(arbSnapshotTimer);
  try {
    const snap = await apiGet(`/api/arbitrage/snapshot/status?server=${encodeURIComponent(state.server)}`);
    updateSnapshotUI(snap);
    if (snap.running) {
      arbSnapshotTimer = setTimeout(pollSnapshotUntilDone, 450);
    } else if (snap.active && !snap.error) {
      showNotice(`Snapshot completo listo (${fmt(snap.total_items)} ítems T4–T8 cacheados por 15 min).`, "ok");
      loadArbitrage();
    } else if (snap.error) {
      showNotice(`Error durante el snapshot en AODP: ${snap.error}`, "error");
    }
  } catch (err) {
    showNotice(`No se pudo consultar progreso del snapshot: ${err.message}`, "error");
  }
}

async function triggerArbitrageSnapshot() {
  try {
    const snap = await apiPost(`/api/arbitrage/snapshot?server=${encodeURIComponent(state.server)}`, {});
    updateSnapshotUI(snap);
    if (snap.running) {
      pollSnapshotUntilDone();
    } else if (snap.active) {
      loadArbitrage();
    }
  } catch (err) {
    showNotice(`No se pudo iniciar el snapshot completo: ${err.message}`, "error");
  }
}

async function loadArbitrage() {
  document.querySelectorAll(".arb-tier-btn").forEach((b) => {
    const active = b.dataset.arbtier === state.arbTier;
    b.className = `arb-tier-btn px-2.5 py-1 rounded-lg font-mono transition ${active ? "neo-pill text-brass font-bold" : "text-muted"}`;
  });
  document.querySelectorAll(".arb-strat-btn").forEach((b) => {
    const active = b.dataset.arbstrat === state.arbStrategy;
    b.className = `arb-strat-btn px-3 py-1.5 rounded-lg font-semibold transition ${active ? "neo-pill text-brass" : "text-muted"}`;
  });
  const hint = document.getElementById("arbStratHint");
  if (hint) hint.textContent = ARB_STRAT_HINTS[state.arbStrategy] || "";

  const buyBtn = document.getElementById("arbBuyModeBtn");
  if (buyBtn) {
    buyBtn.textContent = state.arbBuyMode === "buy_order" ? "Orden compra (+2.5%)" : "Comprar ya";
    buyBtn.className = `neo-pill px-2.5 py-1 rounded-lg text-[11px] font-medium ${state.arbBuyMode === "buy_order" ? "text-brass" : "text-steel"}`;
  }

  const maxAge = document.getElementById("arbAgeFilter").value;
  const category = document.getElementById("arbCatFilter").value;
  const minVol = document.getElementById("arbMinVolFilter").value;
  const budget = Math.max(50000, Number(document.getElementById("arbBudget").value) || 2000000);
  const reliableOnly = document.getElementById("arbReliableOnly").checked;
  const deepScan = document.getElementById("arbDeepScan")?.checked || false;
  const includeBrecilien = document.getElementById("arbIncludeBrecilien")?.checked || false;

  const params = new URLSearchParams({
    server: state.server,
    premium: state.premium,
    max_age: maxAge,
    strategy: state.arbStrategy,
    category,
    buy_mode: state.arbBuyMode,
    budget,
    min_vol: minVol,
    reliable_only: reliableOnly,
    deep_scan: deepScan,
    include_brecilien: includeBrecilien,
  });
  if (state.arbTier !== "all") params.set("tier", state.arbTier);

  document.getElementById("arbCountBadge").textContent = deepScan
    ? "Escaneando catálogo en AODP..."
    : "Escaneando AODP...";
  try {
    const data = await apiGet(`/api/arbitrage?${params}`);
    if (data.snapshot) {
      updateSnapshotUI(data.snapshot);
      if (data.snapshot.running) {
        clearTimeout(arbSnapshotTimer);
        arbSnapshotTimer = setTimeout(pollSnapshotUntilDone, 500);
      }
    }
    state.arbResults = data.results || [];
    state.arbExpandedGroups.clear();
    if (!state.arbResults.some((r) => `${r.unique_name}:${r.quality}` === state.arbSelectedKey)) {
      state.arbSelectedKey = state.arbResults[0] ? `${state.arbResults[0].unique_name}:${state.arbResults[0].quality}` : null;
    }
    hideNotice();
    renderArbitrageView();
  } catch (err) {
    const msg = `No se pudo consultar el escáner de arbitraje en AODP: ${err.message}`;
    document.getElementById("arbCountBadge").textContent = "Error AODP";
    document.getElementById("arbCardsList").innerHTML = `<div class="neo-well rounded-xl p-6 text-center text-xs text-terracotta">${msg}</div>`;
    showNotice(msg, "error");
  }
}

function renderArbitrageView() {
  const sortMode = document.getElementById("arbSortMode")?.value || "smart";
  const ops = [...state.arbResults];
  if (sortMode === "trip_profit") {
    ops.sort((a, b) => (b.trip_profit - a.trip_profit) || (b.net_profit - a.net_profit));
  } else if (sortMode === "net_profit") {
    ops.sort((a, b) => (b.net_profit - a.net_profit) || (b.trip_profit - a.trip_profit));
  } else if (sortMode === "roi") {
    ops.sort((a, b) => (b.roi_pct - a.roi_pct) || (b.net_profit - a.net_profit));
  }

  const budget = Math.max(50000, Number(document.getElementById("arbBudget").value) || 2000000);

  // Agrupa rutas del mismo ítem y ciudad origen/destino para evitar ruido de calidades repetidas
  const groupOrder = [];
  const groupMap = new Map();
  for (const op of ops) {
    const gKey = `${op.unique_name}:${op.buy_city}:${op.sell_city}`;
    if (!groupMap.has(gKey)) {
      groupMap.set(gKey, []);
      groupOrder.push(gKey);
    }
    groupMap.get(gKey).push(op);
  }

  document.getElementById("arbCountBadge").textContent = ops.length
    ? `${groupOrder.length} ítems (${ops.length} rutas Q1–Q4)`
    : "0 rutas verificadas";

  document.getElementById("arbCardsList").innerHTML = groupOrder.length ? groupOrder.map((gKey) => {
    const variants = groupMap.get(gKey);
    const activeInGroup = variants.find((v) => `${v.unique_name}:${v.quality}` === state.arbSelectedKey);
    const op = activeInGroup || variants[0];
    const others = variants.filter((v) => v.quality !== op.quality);
    const key = `${op.unique_name}:${op.quality}`;
    const sel = key === state.arbSelectedKey;
    const isExpanded = state.arbExpandedGroups.has(gKey);

    const trustCls = op.trust_level === "high"
      ? "bg-sage-soft text-sage"
      : op.trust_level === "medium"
        ? "bg-brass-soft text-brass"
        : "bg-terracotta-soft text-terracotta";
    const freshCls = op.freshness_level === "fresh"
      ? "text-sage"
      : op.freshness_level === "probable"
        ? "text-brass"
        : "text-terracotta";

    const isOrderMode = op.sell_kind === "bm_order";
    const isBmInstant = op.sell_kind === "bm_instant";
    const profitMain = `+${fmt(op.net_profit)} s/u`;
    const batchLine = `Lote ${op.recommended_qty}× (~${fmt(op.trip_profit)} s) · +${op.roi_pct}%`;
    const sellVerb = isOrderMode ? "Publicar" : "Vender";
    const sellDestLabel = isOrderMode
      ? "Orden BM"
      : isBmInstant
        ? "Venta ya BM"
        : op.sell_city;
    const sellAgeBadge = op.sell_city === "Black Market"
      ? `BM ${formatAgeShort(op.sell_age_min)}`
      : `${op.sell_city} ${formatAgeShort(op.sell_age_min)}`;
    const histRef = op.hist_avg_price > 0 ? `Media 7d: ${fmt(op.hist_avg_price)} s` : "Sin media 7d";
    const bmAltRef = isOrderMode
      ? `Vender ahora BM: ${op.alt_sell_bm ? fmt(op.alt_sell_bm) + " s" : "Sin orden"}`
      : isBmInstant
        ? `Orden mín. BM: ${op.alt_sell_bm_order ? fmt(op.alt_sell_bm_order) + " s" : "Sin orden"}`
        : `Aguanta ~${Math.round(op.cushion_pct || 0)}%`;

    const extraQualHtml = others.length ? `
      <div class="mt-2 pt-2 border-t border-white/5">
        <button type="button" data-arb-toggle="${gKey}" class="text-[11px] text-brass hover:underline font-medium">
          +${others.length} calidad(es) más · ${isExpanded ? "ocultar" : "ver"}
        </button>
        ${isExpanded ? `
          <div class="mt-1.5 flex flex-wrap gap-1.5">
            ${variants.map((v) => {
              const vKey = `${v.unique_name}:${v.quality}`;
              const vSel = vKey === state.arbSelectedKey;
              return `<button type="button" data-arb="${vKey}" class="px-2 py-1 rounded-lg text-[10px] font-mono border transition ${vSel ? "neo-pill text-brass border-[#c9a66b]/60" : "neo-well text-muted hover:text-white border-white/10"}">
                ${v.quality_label} · +${fmt(v.net_profit)} s/u · ${v.daily_vol}/día
              </button>`;
            }).join("")}
          </div>
        ` : ""}
      </div>
    ` : "";

    return `
      <div class="rounded-2xl p-3.5 transition ${sel ? "neo-pill border-[#c9a66b]/55" : "glass-subtle hover:border-white/15"}">
        <button type="button" data-arb="${key}" class="w-full text-left">
          <div class="flex items-start justify-between gap-3">
            <div class="flex items-center gap-3 min-w-0">
              <div class="w-11 h-11 neo-well rounded-xl p-1 shrink-0">${imgTag(op.icon_url, op.name_es)}</div>
              <div class="min-w-0">
                <div class="flex items-center gap-1.5 flex-wrap">
                  <span class="text-xs sm:text-sm font-bold truncate">${op.name_es}</span>
                  <span class="px-1.5 py-0.5 rounded border text-[9px] font-mono text-brass border-[#c9a66b]/35">T${op.tier}.${op.enchant}</span>
                  <span class="px-1.5 py-0.5 rounded border text-[9px] font-mono text-muted border-white/10">${sellVerb} ${op.quality_label}</span>
                  <span class="px-2 py-0.5 rounded-full border text-[10px] font-mono ${trustCls}">${op.trust_label} · ${op.daily_vol}/día</span>
                </div>
                <div class="text-[11px] text-muted mt-1 flex flex-wrap items-center gap-1.5">
                  <span><strong class="text-steel font-medium">${op.buy_city}</strong> ${fmt(op.buy_price)} s</span>
                  <span>→</span>
                  <span><strong class="text-brass font-medium">${sellDestLabel}</strong> ${fmt(op.sell_price)} s</span>
                </div>
                <div class="text-[10px] text-muted mt-0.5 flex flex-wrap items-center gap-1.5">
                  <span>${histRef}</span>
                  <span>·</span>
                  <span>${bmAltRef}</span>
                  <span>·</span>
                  <span class="${freshCls} font-medium">${sellAgeBadge}</span>
                  <span>· Ciudad ${formatAgeShort(op.buy_age_min)}</span>
                </div>
              </div>
            </div>
            <div class="text-right shrink-0">
              <div class="text-xs sm:text-sm font-bold font-mono text-sage">${profitMain}</div>
              <div class="text-[10px] font-mono text-muted">${batchLine}</div>
            </div>
          </div>
        </button>
        ${extraQualHtml}
      </div>
    `;
  }).join("") : `<div class="neo-well rounded-xl p-6 text-center text-xs text-muted">
    <p>No hay rutas con tu capital y filtros actuales. Prueba activar <strong>Escaneo profundo</strong>, ampliar las horas o elegir otro Tier.</p>
    <button type="button" id="arbWidenBtn" class="mt-3 neo-pill px-3 py-1.5 rounded-lg text-xs font-semibold text-brass">Ampliar a 24h + Escaneo profundo</button>
  </div>`;

  document.querySelectorAll("[data-arb]").forEach((el) => el.addEventListener("click", () => {
    state.arbSelectedKey = el.dataset.arb;
    renderArbitrageView();
  }));
  document.querySelectorAll("[data-arb-toggle]").forEach((el) => el.addEventListener("click", (e) => {
    e.stopPropagation();
    const gKey = el.dataset.arbToggle;
    if (state.arbExpandedGroups.has(gKey)) state.arbExpandedGroups.delete(gKey);
    else state.arbExpandedGroups.add(gKey);
    renderArbitrageView();
  }));
  document.getElementById("arbWidenBtn")?.addEventListener("click", () => {
    const ageEl = document.getElementById("arbAgeFilter");
    const volEl = document.getElementById("arbMinVolFilter");
    const relEl = document.getElementById("arbReliableOnly");
    const deepEl = document.getElementById("arbDeepScan");
    if (ageEl) ageEl.value = "1440";
    if (volEl) volEl.value = "0";
    if (relEl) relEl.checked = false;
    if (deepEl) deepEl.checked = true;
    loadArbitrage();
  });

  const active = ops.find((o) => `${o.unique_name}:${o.quality}` === state.arbSelectedKey) || ops[0];
  if (!active) {
    document.getElementById("arbWarningsBox").classList.add("hidden");
    return;
  }

  document.getElementById("arbSpotlightIcon").innerHTML = imgTag(active.icon_url, active.name_es);
  document.getElementById("arbDetailTitle").textContent = `${active.name_es} (${active.quality_label})`;
  document.getElementById("arbDetailMeta").textContent = `${active.unique_name} · +${fmt(active.net_profit)} s/u · Imp. ${active.tax_pct}%`;
  document.getElementById("roiArc").setAttribute("stroke-dashoffset", (88 - (88 * Math.min(60, Math.max(0, active.roi_pct))) / 60).toFixed(1));
  document.getElementById("roiGaugeText").textContent = `${active.roi_pct}%`;

  const warnBox = document.getElementById("arbWarningsBox");
  if (active.warnings && active.warnings.length) {
    warnBox.className = `rounded-xl p-3 text-xs border space-y-1 ${active.trust_level === "risk" ? "bg-terracotta-soft text-terracotta" : "bg-brass-soft text-brass"}`;
    warnBox.innerHTML = active.warnings.map((w) => `<div>• ${w}</div>`).join("");
    warnBox.classList.remove("hidden");
  } else {
    warnBox.classList.add("hidden");
  }

  document.getElementById("arbPlanBuyCity").textContent = active.buy_city;
  document.getElementById("arbBuyDirectVal").textContent = active.alt_buy_direct ? `${fmt(active.alt_buy_direct)} s` : "—";
  document.getElementById("arbBuyOrderVal").textContent = active.alt_buy_order ? `${fmt(active.alt_buy_order)} s` : "Sin orden";

  document.getElementById("arbPlanSellCity").textContent = active.sell_city;
  document.getElementById("arbSellTargetLbl").textContent =
    active.sell_kind === "bm_order"
      ? "Publicar orden (-1s):"
      : active.sell_city === "Black Market"
        ? "Vender ahora (NPC):"
        : "Orden de venta:";
  document.getElementById("arbSellTargetVal").textContent = `${fmt(active.sell_price)} s`;

  const altRow = document.getElementById("arbSellAltRow");
  const altLbl = document.getElementById("arbSellAltLbl");
  const altVal = document.getElementById("arbSellAltVal");
  if (altRow && altLbl && altVal) {
    if (active.sell_kind === "bm_order") {
      altRow.classList.remove("hidden");
      altLbl.textContent = "Vender ahora (NPC):";
      altVal.textContent = active.alt_sell_bm ? `${fmt(active.alt_sell_bm)} s` : "Sin orden";
    } else if (active.sell_kind === "bm_instant") {
      altRow.classList.remove("hidden");
      altLbl.textContent = "Orden venta mín.:";
      altVal.textContent = active.alt_sell_bm_order ? `${fmt(active.alt_sell_bm_order)} s` : "Sin orden";
    } else {
      altRow.classList.add("hidden");
    }
  }

  document.getElementById("arbHistAvgVal").textContent = active.hist_avg_price > 0 ? `${fmt(active.hist_avg_price)} s` : "Sin datos 7d";
  const histProfitEl = document.getElementById("arbHistProfitVal");
  if (histProfitEl) {
    if (active.hist_avg_profit !== null && active.hist_avg_profit !== undefined) {
      const sign = active.hist_avg_profit >= 0 ? "+" : "";
      histProfitEl.textContent = `${sign}${fmt(active.hist_avg_profit)} s/u (${active.hist_avg_roi_pct}%)`;
      histProfitEl.className = `font-mono ${active.hist_avg_profit > 0 ? "text-sage" : "text-terracotta"}`;
    } else {
      histProfitEl.textContent = "—";
      histProfitEl.className = "font-mono text-muted";
    }
  }
  const cushionEl = document.getElementById("arbCushionVal");
  if (cushionEl) {
    cushionEl.textContent = `${fmt(active.break_even_sell)} s (~${active.cushion_pct ?? 0}%)`;
  }

  document.getElementById("arbBatchSummary").textContent = `${active.recommended_qty} uds → +${fmt(active.trip_profit)} s`;
  const capPct = Math.min(100, Math.round((active.trip_investment / Math.max(1, budget)) * 100));
  document.getElementById("arbCapitalBar").style.width = `${capPct}%`;
  document.getElementById("arbInvestLabel").textContent = `Inv: ${fmt(active.trip_investment)} / ${fmt(budget)} s (${capPct}%)`;
  document.getElementById("arbCapReason").textContent = active.demand_capped ? "Tope: lote prudente" : "Tope: tu capital";

  const satHint = document.getElementById("arbSaturationHint");
  if (active.sell_kind === "bm_instant") {
    satHint.textContent = `AODP REST no muestra cuántas unidades hay a ${fmt(active.buy_price)} s ni en la orden tope de ${fmt(active.sell_price)} s. Se limita a máx. ${active.recommended_qty} uds; verifica el stock in-game antes de comprar.`;
    satHint.classList.remove("hidden");
  } else if (active.demand_capped) {
    satHint.textContent = `Tu capital alcanza para ${active.max_by_budget} uds, pero se sugiere máximo ${active.recommended_qty} uds para publicar sin saturar el libro ni inmovilizar tanta plata.`;
    satHint.classList.remove("hidden");
  } else {
    satHint.classList.add("hidden");
  }

  const redHint = document.getElementById("arbRedZoneHint");
  if (redHint) redHint.classList.toggle("hidden", active.sell_city !== "Black Market" && active.sell_city !== "Caerleon");

  renderRoyalMap(active);

  const cityPrice = (c) => {
    if (c.city === "Black Market") return active.sell_kind === "bm_order" ? c.sell_min : c.buy_max;
    return c.sell_min;
  };
  const maxP = Math.max(...active.cities.map((c) => cityPrice(c) || 0), 1);
  document.getElementById("citySpreadBars").innerHTML = active.cities.map((c) => {
    const val = cityPrice(c);
    const pct = Math.round(((val || 0) / maxP) * 100);
    const color = c.city === active.buy_city ? "#6b8ba4" : c.city === active.sell_city ? "#c9a66b" : "#64748b";
    return `<div class="text-[11px] flex items-center gap-2.5"><span class="w-24 truncate font-medium">${c.city}</span><div class="flex-1 h-2 neo-well rounded-full overflow-hidden"><div class="h-full rounded-full" style="width:${pct}%;background:${color}"></div></div><span class="w-16 text-right font-mono tabular-nums">${fmt(val)}</span>${agePill(c.age_min)}</div>`;
  }).join("");
}

function renderRoyalMap(op) {
  const svg = document.getElementById("royalMap");
  const buyPos = CITY_COORDS[op.buy_city], sellPos = CITY_COORDS[op.sell_city];
  const byCity = Object.fromEntries(op.cities.map((r) => [r.city, r]));
  const links = [
    ["Thetford", "Fort Sterling"], ["Fort Sterling", "Lymhurst"], ["Lymhurst", "Bridgewatch"],
    ["Bridgewatch", "Martlock"], ["Martlock", "Thetford"], ["Caerleon", "Thetford"],
    ["Caerleon", "Fort Sterling"], ["Caerleon", "Lymhurst"], ["Caerleon", "Bridgewatch"],
    ["Caerleon", "Martlock"], ["Caerleon", "Black Market"],
  ];
  const basePaths = links.map(([a, b]) => `<line x1="${CITY_COORDS[a].x}" y1="${CITY_COORDS[a].y}" x2="${CITY_COORDS[b].x}" y2="${CITY_COORDS[b].y}" stroke="rgba(255,255,255,0.09)" stroke-width="1.2"/>`).join("");
  let routeSvg = "";
  if (buyPos && sellPos) {
    const mx = (buyPos.x + sellPos.x) / 2, my = (buyPos.y + sellPos.y) / 2 - 28;
    routeSvg = `<path d="M ${buyPos.x} ${buyPos.y} Q ${mx} ${my} ${sellPos.x} ${sellPos.y}" fill="none" stroke="rgba(201,166,107,0.22)" stroke-width="5"/><path d="M ${buyPos.x} ${buyPos.y} Q ${mx} ${my} ${sellPos.x} ${sellPos.y}" fill="none" stroke="#c9a66b" stroke-width="2" class="route-flow"/>`;
  }
  const nodes = Object.entries(CITY_COORDS).map(([name, pos]) => {
    const isBuy = name === op.buy_city, isSell = name === op.sell_city, info = byCity[name];
    const val = info
      ? (name === "Black Market" ? (op.sell_kind === "bm_order" ? info.sell_min : info.buy_max) : info.sell_min)
      : null;
    const ring = isBuy ? `<circle cx="${pos.x}" cy="${pos.y}" r="14" fill="none" stroke="#6b8ba4" stroke-width="1.8" class="node-pulse"/>`
      : isSell ? `<circle cx="${pos.x}" cy="${pos.y}" r="14" fill="none" stroke="#c9a66b" stroke-width="1.8" class="node-pulse"/>` : "";
    const fill = isBuy ? "#54728c" : isSell ? "#9e7f4a" : (val ? pos.color : "#52525b");
    return `<g style="opacity:${val ? 1 : 0.42}">${ring}<circle cx="${pos.x}" cy="${pos.y}" r="${isBuy || isSell ? 11 : 8}" fill="${fill}" stroke="rgba(255,255,255,0.28)" stroke-width="1.2"/><text x="${pos.x}" y="${pos.y + 3}" text-anchor="middle" fill="#fff" font-size="7.5" font-weight="700" font-family="monospace">${pos.short}</text><text x="${pos.x}" y="${pos.y + 21}" text-anchor="middle" fill="#e4e4e7" font-size="8.5" font-weight="600">${name}</text><text x="${pos.x}" y="${pos.y + 31}" text-anchor="middle" fill="${isBuy ? "#93b4cf" : isSell ? "#c9a66b" : "#a1a1aa"}" font-size="8" font-family="monospace">${val ? fmt(val) : "—"}</text></g>`;
  }).join("");
  svg.innerHTML = basePaths + routeSvg + nodes;
  document.getElementById("routeSummaryBadge").textContent = `${op.buy_city} → ${op.sell_city}`;
}

async function loadCraftingAndMounts() {
  document.querySelectorAll(".craft-mode-btn").forEach((b) => {
    const active = b.dataset.craftmode === state.craftMode;
    b.className = `craft-mode-btn px-3.5 py-2 rounded-lg font-semibold transition ${active ? "neo-pill text-brass" : "text-muted"}`;
  });
  document.getElementById("craft-gear-view").classList.toggle("hidden", state.craftMode !== "gear");
  document.getElementById("craft-gear-view").classList.toggle("grid", state.craftMode === "gear");
  document.getElementById("craft-mounts-view").classList.toggle("hidden", state.craftMode !== "mounts");
  document.getElementById("craft-mounts-view").classList.toggle("grid", state.craftMode === "mounts");

  try {
    if (state.craftMode === "gear") {
      if (!state.craftRecipes) {
        const meta = await apiGet("/api/crafting/recipes");
        state.craftRecipes = meta.recipes;
        state.craftTotalIndexed = meta.total_indexed || 0;
      }
      const totalBadge = document.getElementById("craftTotalBadge");
      if (totalBadge) {
        totalBadge.textContent = state.craftTotalIndexed > 0
          ? `${fmt(state.craftTotalIndexed)} recetas`
          : `${state.craftRecipes.length} atajos`;
      }

      document.getElementById("recipeCards").innerHTML = state.craftRecipes.map((r) => `
        <button type="button" data-recipe="${r.key}" class="w-full text-left p-2.5 rounded-xl transition flex items-center gap-3 ${!state.craftOutputId && r.key === state.recipeKey ? "neo-pill border-[#c9a66b]/45" : "glass-subtle"}">
          <span class="text-xs font-semibold flex-1">${r.name}</span>
          <span class="text-[11px] font-mono text-muted">${r.target_city}</span>
        </button>
      `).join("");
      document.querySelectorAll("button[data-recipe]").forEach((b) => b.addEventListener("click", () => {
        state.craftOutputId = null;
        state.craftFamilyData = null;
        document.getElementById("craftVariantBox").classList.add("hidden");
        state.recipeKey = b.dataset.recipe;
        loadCraftingAndMounts();
      }));

      renderCraftVariantControls();

      const rrrPct = Number(document.getElementById("craftRrr").value);
      document.getElementById("rrrLabel").textContent = `${rrrPct}%`;
      document.getElementById("rrrRingVal").textContent = `${rrrPct}%`;

      const calc = await apiPost("/api/crafting/calculate", {
        recipe_key: state.recipeKey,
        output_id: state.craftOutputId,
        server: state.server,
        premium: state.premium,
        rrr_pct: rrrPct,
        qty: Number(document.getElementById("craftQty").value) || 1,
        station_fee_per_100: Number(document.getElementById("craftFee").value) || 0,
        use_journals: document.getElementById("journalToggle").checked,
      });

      const missing = calc.summary.missing_prices || [];
      if (missing.length) {
        showNotice(`AODP no reportó órdenes recientes para: ${missing.slice(0, 3).join(", ")}${missing.length > 3 ? "..." : ""}.`, "warn");
      } else {
        hideNotice();
      }

      document.getElementById("craftInputsNode").innerHTML = `
        <div class="text-[10px] uppercase text-muted">1. Materiales</div>
        ${calc.ingredients.map((i) => `
          <div class="flex items-center justify-between gap-2 text-[11px]">
            <div class="flex items-center gap-2 min-w-0">
              <div class="w-7 h-7 neo-well rounded-lg p-0.5 shrink-0">${imgTag(i.icon_url, i.name)}</div>
              <div class="min-w-0">
                <div class="truncate">${i.qty_total}× ${i.name}</div>
                <div class="text-[9px] text-muted">${i.is_live ? i.source_city : i.source_city}${i.returnable === false ? " · sin RRR" : ""}</div>
              </div>
            </div>
            <span class="font-mono shrink-0 ${i.unit_price ? "" : "text-terracotta"}">${i.unit_price ? fmt(i.subtotal) + " s" : "—"}</span>
          </div>`).join("")}
        <div class="pt-1.5 border-t border-white/10 flex justify-between text-xs font-semibold"><span>Bruto</span><span class="font-mono">${fmt(calc.summary.raw_material_cost)} s</span></div>
      `;
      document.getElementById("craftFeeLabel").textContent = `Estación: ${fmt(calc.summary.station_cost)} s`;
      document.getElementById("craftFocusLabel").textContent = calc.recipe.focus_cost > 0
        ? `~${fmt(calc.summary.silver_per_focus)} s/focus`
        : "Sin foco base";
      const prodNote = calc.summary.amount_crafted > 1
        ? `${calc.summary.qty}× lote → ${calc.summary.produced_qty} uds`
        : `${calc.summary.produced_qty}×`;
      document.getElementById("craftOutputNode").innerHTML = `
        <div class="text-[10px] uppercase text-muted">3. Producto Final</div>
        <div class="flex items-center gap-2.5"><div class="w-10 h-10 neo-well rounded-xl p-1 shrink-0">${imgTag(calc.recipe.icon_url, calc.recipe.name)}</div><div class="min-w-0"><div class="text-xs font-bold truncate">${prodNote} ${calc.recipe.name}</div><div class="text-[10px] text-muted">${calc.recipe.target_city} (${calc.recipe.output_unit_price ? fmt(calc.recipe.output_unit_price) + " s/u" : "Sin orden AODP"})</div></div></div>
        <div class="pt-1.5 border-t border-white/10 flex justify-between text-xs font-semibold"><span>Venta neta</span><span class="font-mono text-sage">${fmt(calc.summary.net_revenue)} s</span></div>
      `;
      document.getElementById("craftTotalCost").textContent = `${fmt(calc.summary.total_cost)} s`;
      document.getElementById("craftTotalRevenue").textContent = `${fmt(calc.summary.net_revenue)} s`;
      document.getElementById("craftJournalBonus").textContent = `+${fmt(calc.summary.journal_bonus)} s`;
      const np = document.getElementById("craftNetProfit");
      np.textContent = `${calc.summary.net_profit >= 0 ? "+" : ""}${fmt(calc.summary.net_profit)} s`;
      np.className = `text-sm sm:text-base font-bold tabular-nums mt-1 ${calc.summary.net_profit >= 0 ? "text-sage" : "text-terracotta"}`;
      const badge = document.getElementById("craftProfitBadge");
      badge.textContent = `${calc.summary.margin_pct}% margen`;
      badge.className = `px-3 py-1 rounded-full text-xs font-bold tabular-nums border ${calc.summary.net_profit >= 0 ? "bg-sage-soft text-sage" : "bg-terracotta-soft text-terracotta"}`;
    } else {
      if (!state.mountRecipes) {
        state.mountRecipes = (await apiGet("/api/mounts/recipes")).mounts;
      }
      document.getElementById("mountCards").innerHTML = state.mountRecipes.map((m) => `
        <button type="button" data-mount="${m.key}" class="w-full text-left p-2.5 rounded-xl transition flex items-center justify-between gap-2 ${!state.mountOutputId && m.key === state.mountKey ? "neo-pill border-[#c9a66b]/45" : "glass-subtle"}">
          <span class="text-xs font-semibold truncate">${m.name}</span>
          <span class="text-[11px] font-mono text-muted">${m.days}d</span>
        </button>
      `).join("");
      document.querySelectorAll("button[data-mount]").forEach((b) => b.addEventListener("click", () => {
        state.mountOutputId = null;
        state.mountKey = b.dataset.mount;
        loadCraftingAndMounts();
      }));

      document.querySelectorAll(".mount-flow-btn").forEach((b) => {
        const active = b.dataset.mflow === state.mountFlow;
        b.className = `mount-flow-btn py-1.5 px-2 rounded-lg font-medium transition ${active ? "neo-pill text-brass font-bold" : "bg-[#141a23] text-muted"}`;
      });

      const res = await apiPost("/api/mounts/calculate", {
        mount_key: state.mountKey,
        output_id: state.mountOutputId,
        server: state.server,
        premium: state.premium,
        flow: state.mountFlow,
        use_focus: document.getElementById("mountFocusToggle").checked,
        qty: Number(document.getElementById("mountQty").value) || 1,
        station_fee_per_100: Number(document.getElementById("mountFee").value) || 0,
      });

      if (res.summary.flow !== state.mountFlow) {
        state.mountFlow = res.summary.flow;
        document.querySelectorAll(".mount-flow-btn").forEach((b) => {
          const active = b.dataset.mflow === state.mountFlow;
          b.className = `mount-flow-btn py-1.5 px-2 rounded-lg font-medium transition ${active ? "neo-pill text-brass font-bold" : "bg-[#141a23] text-muted"}`;
        });
      }

      const missingMount = res.mount.sell_city === "Sin precio AODP" || res.saddler.materials.some((m) => m.source_city === "Sin precio AODP");
      const hasMountEst = res.mount.sell_city === "Estimado" || res.saddler.materials.some((m) => m.source_city === "Estimado");
      if (missingMount) {
        showNotice("AODP no reportó órdenes recientes para esta montura o algunos de sus materiales.", "warn");
      } else if (hasMountEst) {
        showNotice("Algunos precios de montura/materiales usan valores estimados porque AODP no tuvo órdenes recientes.", "warn");
      } else {
        hideNotice();
      }

      const b = res.breeding;
      document.getElementById("mountHeaderTitle").textContent = `${res.mount.name} (${res.summary.qty}×)`;
      document.getElementById("mountAdviceText").textContent = !res.mount.has_breeding
        ? "Esta montura se arma directo desde sus materiales (sin etapa de cría en isla)."
        : b.diff_vs_grown > 0
          ? `Criar desde cría ahorra +${fmt(b.diff_vs_grown)} s frente a comprar adulto directo.`
          : `Comprar animal adulto ahorra +${fmt(Math.abs(b.diff_vs_grown))} s frente a criar desde cría.`;

      document.getElementById("mountStep1").innerHTML = !res.mount.has_breeding
        ? `
          <div class="text-[10px] uppercase text-muted">1. Sin etapa de cría</div>
          <div class="text-xs text-muted py-2">Esta montura no usa cría de isla; pasa directo al armado en el paso 2.</div>
        `
        : state.mountFlow === "full" ? `
          <div class="text-[10px] uppercase text-muted">1. Cría de Animal (${res.mount.days}d)</div>
          <div class="flex items-center gap-2"><div class="w-8 h-8 neo-well rounded-lg p-0.5 shrink-0">${imgTag(b.baby_icon, b.baby_name)}</div><div class="text-xs font-semibold truncate">${res.summary.qty}× ${b.baby_name}</div></div>
          <div class="flex items-center gap-2"><div class="w-8 h-8 neo-well rounded-lg p-0.5 shrink-0">${imgTag(b.food_icon, b.food_name)}</div><div class="text-[11px] text-muted">${b.food_qty_total}× ${b.food_name}</div></div>
          <div class="pt-1.5 border-t border-white/10 text-[11px] flex justify-between font-semibold"><span>Cría neta (${b.offspring_rate_pct}%):</span><span class="font-mono">${fmt(b.animal_cost_total)} s</span></div>
        ` : `
          <div class="text-[10px] uppercase text-muted">1. Animal Adulto</div>
          <div class="flex items-center gap-2.5"><div class="w-10 h-10 neo-well rounded-xl p-1 shrink-0">${imgTag(b.grown_icon, b.grown_name)}</div><div><div class="text-xs font-semibold">${res.summary.qty}× ${b.grown_name}</div><div class="text-[11px] text-muted">${fmt(b.grown_price)} s/u</div></div></div>
          <div class="pt-1.5 border-t border-white/10 flex justify-between text-xs font-semibold"><span>Total animal:</span><span class="font-mono">${fmt(b.animal_cost_total)} s</span></div>
        `;

      document.getElementById("mountStep2").innerHTML = `
        <div class="text-[10px] uppercase text-muted">2. Armar Montura</div>
        ${res.saddler.materials.map((m) => `<div class="flex items-center justify-between gap-2 text-[11px]"><div class="flex items-center gap-2 min-w-0"><div class="w-7 h-7 neo-well rounded-lg p-0.5 shrink-0">${imgTag(m.icon_url, m.name)}</div><span class="truncate">${m.qty_total}× ${m.name}</span></div><span class="font-mono shrink-0">${fmt(m.subtotal)} s</span></div>`).join("")}
        <div class="pt-1.5 border-t border-white/10 flex justify-between text-[11px]"><span>Fee estación:</span><span class="font-mono">${fmt(res.saddler.station_fee_total)} s</span></div>
      `;

      document.getElementById("mountStep3").innerHTML = `
        <div class="text-[10px] uppercase text-muted">3. Montura Final</div>
        <div class="flex items-center gap-2.5"><div class="w-10 h-10 neo-well rounded-xl p-1 shrink-0">${imgTag(res.mount.mount_icon, res.mount.name)}</div><div><div class="text-xs font-bold">${res.summary.qty}× ${res.mount.name}</div><div class="text-[11px] text-muted">${res.mount.sell_city} (${res.mount.sell_price ? fmt(res.mount.sell_price) + " s/u" : "Sin orden AODP"})</div></div></div>
        <div class="pt-1.5 border-t border-white/10 flex justify-between text-xs font-semibold"><span>Venta Neta:</span><span class="font-mono text-sage">${fmt(res.summary.net_revenue)} s</span></div>
      `;

      document.getElementById("mountTotalCost").textContent = `${fmt(res.summary.total_cost)} s`;
      document.getElementById("mountTotalRev").textContent = `${fmt(res.summary.net_revenue)} s`;
      document.getElementById("mountPerDay").textContent = res.mount.has_breeding
        ? `${res.summary.profit_per_day >= 0 ? "+" : ""}${fmt(res.summary.profit_per_day)} s/d`
        : "N/A";
      const mnp = document.getElementById("mountNetProfit");
      mnp.textContent = `${res.summary.net_profit >= 0 ? "+" : ""}${fmt(res.summary.net_profit)} s`;
      mnp.className = `text-sm sm:text-base font-bold tabular-nums mt-1 ${res.summary.net_profit >= 0 ? "text-sage" : "text-terracotta"}`;
      const mb = document.getElementById("mountProfitBadge");
      mb.textContent = `${res.summary.roi_pct}% ROI`;
      mb.className = `px-3 py-1 rounded-full text-xs font-bold tabular-nums border ${res.summary.net_profit >= 0 ? "bg-sage-soft text-sage" : "bg-terracotta-soft text-terracotta"}`;
    }
  } catch (err) {
    showNotice(`Error calculando crafteo/monturas desde la API: ${err.message}`, "error");
  }
}

async function loadGoldAndWatchlist() {
  try {
    const g = await apiGet(`/api/gold?server=${state.server}`);
    state.goldPrice = g.current_price || 0;
    state.goldLoadedServer = state.server;
    state.goldLoadedAt = Date.now();
    document.getElementById("miniGold").textContent = state.goldPrice ? `${fmt(state.goldPrice)} s` : "—";
    document.getElementById("goldSummaryLabel").textContent = g.current_price
      ? `Actual: ${fmt(state.goldPrice)} s (${g.diff_pct >= 0 ? "+" : ""}${g.diff_pct}%)`
      : "Sin datos de oro disponibles";
    document.getElementById("goldSourceNote").textContent =
      g.source === "live"
        ? "Fuente: AODP en vivo"
        : g.source === "cache"
          ? "Fuente: Caché local"
          : "API de Oro no disponible en vivo; mostrando último respaldo SQLite.";
    updateGoldConverter();
    if (state.tab === "gold" && g.points.length) {
      drawComboChart("goldChart", g.points.map((p) => p.price), null, g.points.map((p) => p.timestamp.slice(5, 10)), "#c9a66b");
    } else if (state.tab === "gold" && !g.points.length) {
      showNotice("La API de Oro (AODP) no devolvió datos ni hay respaldo guardado en SQLite.", "warn");
    }
  } catch (err) {
    document.getElementById("miniGold").textContent = "—";
    document.getElementById("goldSummaryLabel").textContent = "API de Oro caída";
    document.getElementById("goldSourceNote").textContent = `No se pudo consultar el oro: ${err.message}`;
    if (state.tab === "gold") showNotice(`API de Oro no disponible: ${err.message}`, "error");
  }

  try {
    const w = await apiGet(`/api/watchlist?server=${state.server}`);
    document.getElementById("watchlistContainer").innerHTML = w.items.map((item) => `
      <div class="neo-well rounded-xl p-3 flex items-center justify-between gap-2">
        <div class="min-w-0">
          <div class="font-semibold truncate">${item.item_name}</div>
          <div class="text-[11px] text-muted truncate">${item.city} · Actual: ${fmt(item.current_price)} s / Obj: ${fmt(item.target_price)} s</div>
        </div>
        <div class="flex items-center gap-2 shrink-0">
          <span class="px-2 py-0.5 rounded-full border text-[10px] font-semibold ${item.triggered ? "bg-sage-soft text-sage" : "bg-[#141a23] text-muted"}">${item.triggered ? "Activa" : "Vigilando"}</span>
          <button type="button" data-delwatch="${item.id}" class="text-muted hover:text-terracotta px-1">✕</button>
        </div>
      </div>
    `).join("") || `<div class="text-muted text-xs py-4 text-center">Sin alertas guardadas todavía.</div>`;

    document.querySelectorAll("[data-delwatch]").forEach((b) => b.addEventListener("click", async () => {
      try {
        await fetch(`/api/watchlist/${b.dataset.delwatch}`, { method: "DELETE" });
        loadGoldAndWatchlist();
      } catch (err) {
        showNotice(`No se pudo eliminar la alerta: ${err.message}`, "error");
      }
    }));
  } catch (err) {
    document.getElementById("watchlistContainer").innerHTML = `<div class="text-xs text-terracotta py-4 text-center">No se pudieron evaluar las alertas por error de API: ${err.message}</div>`;
  }
}

function updateGoldConverter() {
  const amt = Number(document.getElementById("goldInputAmt").value) || 0;
  document.getElementById("goldConvertedSilver").textContent = `${fmt(amt * state.goldPrice)} Silver`;
}

async function loadBuilds() {
  document.querySelectorAll(".btype-btn").forEach((b) => {
    const active = b.dataset.btype === state.buildType;
    b.className = `btype-btn shrink-0 px-3 py-1.5 rounded-lg font-semibold transition ${active ? "neo-pill text-brass" : "text-muted"}`;
  });

  const banner = document.getElementById("buildsStatusBanner");
  const grid = document.getElementById("buildsGrid");
  grid.innerHTML = `<div class="col-span-full text-center text-xs text-muted py-8">Consultando builds en Gameinfo...</div>`;

  try {
    const data = await apiGet(`/api/builds?server=${state.server}&content_type=${state.buildType}`);
    if (data.message) {
      banner.classList.remove("hidden");
      banner.className = `glass-panel rounded-2xl p-4 border text-xs ${data.status === "unavailable" ? "bg-terracotta-soft text-terracotta" : "bg-brass-soft text-brass"}`;
      banner.textContent = data.message;
    } else {
      banner.classList.add("hidden");
    }

    if (!data.builds || !data.builds.length) {
      grid.innerHTML = `<div class="col-span-full glass-panel rounded-2xl p-8 text-center text-xs text-muted">${data.status === "unavailable" ? "Sin conexión con Gameinfo y sin caché previa para este modo." : "No hubo suficientes eventos recientes en este rango; intenta de nuevo en unos segundos."}</div>`;
      return;
    }

    grid.innerHTML = data.builds.map((b) => `
      <div class="glass-panel rounded-2xl p-4 space-y-3">
        <div class="flex items-center justify-between gap-2">
          <div class="flex items-center gap-2.5 min-w-0">
            <div class="w-10 h-10 neo-well rounded-xl p-1 shrink-0">${imgTag(b.weapon_icon, b.weapon_id)}</div>
            <div class="min-w-0"><div class="text-xs font-bold truncate">${b.weapon_id}</div><div class="text-[11px] text-muted">Ej: ${b.sample_player} · IP ${b.avg_ip}</div></div>
          </div>
          <span class="px-2 py-0.5 rounded-full bg-sage-soft border text-sage text-[10px] font-mono">${b.kills} kills</span>
        </div>
        <div class="flex flex-wrap gap-1.5">
          ${Object.entries(b.slot_icons || {}).map(([slot, url]) => `<div title="${slot}" class="w-8 h-8 neo-well rounded-lg p-0.5">${imgTag(url, slot)}</div>`).join("")}
        </div>
      </div>
    `).join("");
  } catch (err) {
    banner.classList.remove("hidden");
    banner.className = "glass-panel rounded-2xl p-4 border text-xs bg-terracotta-soft text-terracotta";
    banner.textContent = `No se pudo consultar la API de PvP: ${err.message}`;
    grid.innerHTML = "";
  }
}

function drawComboChart(canvasId, values, volumes, labels, accent = "#52b788") {
  const canvas = document.getElementById(canvasId);
  if (!canvas || !values.length) return;
  const dpr = window.devicePixelRatio || 1;
  const rect = canvas.getBoundingClientRect();
  if (!rect.width || !rect.height) return;
  canvas.width = rect.width * dpr;
  canvas.height = rect.height * dpr;
  const ctx = canvas.getContext("2d");
  ctx.scale(dpr, dpr);

  const w = rect.width, h = rect.height, pad = { top: 14, right: 12, bottom: 24, left: 54 };
  const min = Math.min(...values) * 0.96, max = Math.max(...values) * 1.03, span = max - min || 1;
  ctx.clearRect(0, 0, w, h);
  ctx.font = "10px monospace";
  ctx.strokeStyle = "rgba(255,255,255,0.08)";

  for (let i = 0; i <= 3; i++) {
    const y = pad.top + ((h - pad.top - pad.bottom) * i) / 3, val = max - (span * i) / 3;
    ctx.beginPath(); ctx.moveTo(pad.left, y); ctx.lineTo(w - pad.right, y); ctx.stroke();
    ctx.fillStyle = "#8b98a9"; ctx.textAlign = "right"; ctx.fillText(fmt(val), pad.left - 6, y + 3);
  }
  const pts = values.map((v, i) => ({
    x: pad.left + ((w - pad.left - pad.right) * i) / Math.max(1, values.length - 1),
    y: pad.top + (1 - (v - min) / span) * (h - pad.top - pad.bottom),
  }));
  if (volumes && volumes.length) {
    const maxV = Math.max(...volumes, 1);
    pts.forEach((p, i) => {
      const bh = (volumes[i] / maxV) * ((h - pad.top - pad.bottom) * 0.34);
      ctx.fillStyle = "rgba(148,163,184,0.22)";
      ctx.fillRect(p.x - 5, h - pad.bottom - bh, 10, bh);
    });
  }
  ctx.beginPath();
  pts.forEach((p, i) => (i === 0 ? ctx.moveTo(p.x, p.y) : ctx.lineTo(p.x, p.y)));
  ctx.strokeStyle = accent; ctx.lineWidth = 2.2; ctx.stroke();

  ctx.textAlign = "center";
  pts.forEach((p, i) => {
    ctx.beginPath(); ctx.arc(p.x, p.y, 2.8, 0, Math.PI * 2); ctx.fillStyle = accent; ctx.fill();
    if (labels[i] && (values.length <= 10 || i % Math.ceil(values.length / 8) === 0 || i === values.length - 1)) {
      ctx.fillStyle = "#8b98a9"; ctx.fillText(labels[i], p.x, h - 6);
    }
  });
}

// Buscador Bilingüe con Debounce
let searchTimer = null;
const globalSearch = document.getElementById("globalSearch");
const clearBtn = document.getElementById("clearSearchBtn");
const dropdown = document.getElementById("searchDropdown");

function renderRecentDropdown() {
  const recent = getRecentSearches();
  if (!recent.length) {
    dropdown.classList.add("hidden");
    return;
  }
  dropdown.innerHTML = `
    <div class="px-3 py-1.5 flex items-center justify-between text-[10px] uppercase tracking-wider text-muted">
      <span>Búsquedas recientes</span>
      <button type="button" id="clearRecentBtn" class="hover:text-white transition">Borrar</button>
    </div>
    ${recent.map((r) => `
      <button type="button" data-recent="${r.family_key}" data-rtier="${r.tier || ""}" data-rench="${r.enchant ?? ""}" class="w-full text-left px-3 py-2 rounded-xl hover:bg-white/10 flex items-center justify-between gap-3 transition">
        <div class="min-w-0">
          <div class="text-xs font-semibold truncate">${r.name_es} ${r.tier ? `<span class="text-brass font-mono">T${r.tier}${r.enchant ? "." + r.enchant : ""}</span>` : ""}</div>
          <div class="text-[10px] text-muted truncate">${r.name_en || r.family_key}${r.category ? " · " + r.category : ""}</div>
        </div>
        <span class="text-xs font-mono text-brass shrink-0">Abrir →</span>
      </button>
    `).join("")}
  `;
  dropdown.classList.remove("hidden");

  document.getElementById("clearRecentBtn")?.addEventListener("click", (e) => {
    e.stopPropagation();
    clearRecentSearches();
    dropdown.classList.add("hidden");
  });

  dropdown.querySelectorAll("[data-recent]").forEach((b) => b.addEventListener("click", () => {
    state.familyKey = b.dataset.recent;
    if (b.dataset.rtier) state.tier = Number(b.dataset.rtier);
    if (b.dataset.rench !== "") state.enchant = Number(b.dataset.rench);
    state.tab = "inspector";
    dropdown.classList.add("hidden");
    updateTopControls();
    loadInspector();
  }));
}

globalSearch.addEventListener("focus", () => {
  if (!globalSearch.value.trim()) renderRecentDropdown();
});

globalSearch.addEventListener("input", () => {
  const q = globalSearch.value.trim();
  clearBtn.classList.toggle("hidden", !q);
  clearTimeout(searchTimer);
  if (!q) {
    renderRecentDropdown();
    return;
  }

  searchTimer = setTimeout(async () => {
    try {
      const data = await apiGet(`/api/search?q=${encodeURIComponent(q)}&limit=15`);
      dropdown.innerHTML = data.results.length ? data.results.map((r) => `
        <button type="button" data-pick="${r.family_key}" data-mtier="${r.matched_tier ?? ""}" data-mench="${r.matched_enchant ?? ""}" data-nes="${r.name_es.replace(/"/g, "&quot;")}" data-nen="${r.name_en.replace(/"/g, "&quot;")}" data-cat="${r.category.replace(/"/g, "&quot;")}" class="w-full text-left px-3 py-2 rounded-xl hover:bg-white/10 flex items-center justify-between gap-3 transition">
          <div class="min-w-0">
            <div class="text-xs font-semibold truncate">${r.name_es} <span class="text-muted font-normal">/ ${r.name_en}</span></div>
            <div class="text-[10px] text-muted">${r.category} · ${r.tiers.map((t) => (t === 0 ? "Único" : "T" + t)).join(", ")}</div>
          </div>
          <span class="text-xs font-mono text-brass shrink-0">Elegir →</span>
        </button>
      `).join("") : `<div class="p-3 text-xs text-muted">Sin resultados para "${q}".</div>`;
      dropdown.classList.remove("hidden");
      dropdown.querySelectorAll("[data-pick]").forEach((b) => b.addEventListener("click", () => {
        saveRecentSearch({
          family_key: b.dataset.pick,
          name_es: b.dataset.nes,
          name_en: b.dataset.nen,
          category: b.dataset.cat,
          tier: b.dataset.mtier !== "" ? Number(b.dataset.mtier) : null,
          enchant: b.dataset.mench !== "" ? Number(b.dataset.mench) : null,
        });
        state.familyKey = b.dataset.pick;
        if (b.dataset.mtier !== "") state.tier = Number(b.dataset.mtier);
        if (b.dataset.mench !== "") state.enchant = Number(b.dataset.mench);
        state.tab = "inspector";
        dropdown.classList.add("hidden");
        globalSearch.value = "";
        clearBtn.classList.add("hidden");
        updateTopControls();
        loadInspector();
      }));
    } catch (err) {
      dropdown.innerHTML = `<div class="p-3 text-xs text-terracotta">No se pudo consultar el buscador: ${err.message}</div>`;
      dropdown.classList.remove("hidden");
    }
  }, 220);
});

clearBtn.addEventListener("click", () => {
  globalSearch.value = "";
  clearBtn.classList.add("hidden");
  renderRecentDropdown();
});
document.addEventListener("click", (e) => {
  if (!globalSearch.contains(e.target) && !dropdown.contains(e.target)) dropdown.classList.add("hidden");
  const cs = document.getElementById("craftSearchInput");
  const cd = document.getElementById("craftSearchDropdown");
  if (cs && cd && !cs.contains(e.target) && !cd.contains(e.target)) cd.classList.add("hidden");
  const ms = document.getElementById("mountSearchInput");
  const md = document.getElementById("mountSearchDropdown");
  if (ms && md && !ms.contains(e.target) && !md.contains(e.target)) md.classList.add("hidden");
});

function renderCraftVariantControls() {
  const box = document.getElementById("craftVariantBox");
  const data = state.craftFamilyData;
  if (!box || !data || !state.craftOutputId) {
    if (box) box.classList.add("hidden");
    return;
  }
  box.classList.remove("hidden");
  document.getElementById("craftFamilyTitle").textContent = data.name_es;
  document.getElementById("craftFamilyCat").textContent = `${data.category} · ${data.name_en}`;
  document.getElementById("craftOutIdTag").textContent = state.craftOutputId;

  const variants = data.variants || [];
  const pickVariant = (tierVal, enchVal) => {
    const exact = variants.find((v) => v.tier === tierVal && v.enchant === enchVal);
    if (exact) return exact;
    const sameTier = variants.find((v) => v.tier === tierVal);
    return sameTier || variants[0];
  };

  document.getElementById("craftTierPills").innerHTML = (data.tiers || []).map((t) => `
    <button type="button" data-ctier="${t}" class="px-2 py-1 rounded-lg font-mono text-[11px] transition ${t === state.craftTier ? "neo-pill text-brass font-bold" : "glass-subtle text-muted hover:text-white"}">T${t}</button>
  `).join("");
  document.querySelectorAll("[data-ctier]").forEach((b) => b.addEventListener("click", () => {
    const chosen = pickVariant(Number(b.dataset.ctier), state.craftEnchant);
    if (!chosen) return;
    state.craftTier = chosen.tier;
    state.craftEnchant = chosen.enchant;
    state.craftOutputId = chosen.output_id;
    loadCraftingAndMounts();
  }));

  const validEnchs = new Set(variants.filter((v) => v.tier === state.craftTier).map((v) => v.enchant));
  const enchs = (data.enchants || [0]).length ? data.enchants : [0];
  document.getElementById("craftEnchantPills").innerHTML = enchs.map((e) => {
    const available = validEnchs.has(e);
    return `<button type="button" data-cench="${e}" ${available ? "" : "disabled"} class="px-2 py-1 rounded-lg font-mono text-[11px] transition ${e === state.craftEnchant ? "neo-pill text-brass font-bold" : available ? "glass-subtle text-muted hover:text-white" : "opacity-30 cursor-not-allowed bg-[#141a23] text-muted"}">.${e}</button>`;
  }).join("");
  document.querySelectorAll("[data-cench]").forEach((b) => b.addEventListener("click", () => {
    const chosen = pickVariant(state.craftTier, Number(b.dataset.cench));
    if (!chosen) return;
    state.craftTier = chosen.tier;
    state.craftEnchant = chosen.enchant;
    state.craftOutputId = chosen.output_id;
    loadCraftingAndMounts();
  }));
}

async function selectCraftFamily(familyKey) {
  try {
    const data = await apiGet(`/api/crafting/variants/${encodeURIComponent(familyKey)}`);
    state.craftFamilyData = data;
    const defVar = data.variants.find((v) => v.tier === 4 && v.enchant === 0)
      || data.variants.find((v) => v.enchant === 0)
      || data.variants[0];
    if (!defVar) {
      showNotice(`No se encontraron variantes crafteables para ${familyKey}.`, "warn");
      return;
    }
    state.craftTier = defVar.tier;
    state.craftEnchant = defVar.enchant;
    state.craftOutputId = defVar.output_id;
    await loadCraftingAndMounts();
  } catch (err) {
    showNotice(`No se pudo cargar la receta: ${err.message}`, "error");
  }
}

let craftSearchTimer = null;
const craftSearchInput = document.getElementById("craftSearchInput");
const craftSearchDropdown = document.getElementById("craftSearchDropdown");
if (craftSearchInput && craftSearchDropdown) {
  craftSearchInput.addEventListener("input", () => {
    const q = craftSearchInput.value.trim();
    clearTimeout(craftSearchTimer);
    if (!q) {
      craftSearchDropdown.classList.add("hidden");
      return;
    }
    craftSearchTimer = setTimeout(async () => {
      try {
        const data = await apiGet(`/api/crafting/search?q=${encodeURIComponent(q)}&limit=18`);
        craftSearchDropdown.innerHTML = data.results.length ? data.results.map((r) => `
          <button type="button" data-cpick="${r.family_key}" class="w-full text-left px-3 py-2 rounded-xl hover:bg-white/10 flex items-center justify-between gap-2 transition">
            <div class="min-w-0">
              <div class="text-xs font-semibold truncate">${r.name_es} <span class="text-muted font-normal">/ ${r.name_en}</span></div>
              <div class="text-[10px] text-muted">${r.category} · ${r.tiers.map((t) => "T" + t).join(", ")}</div>
            </div>
            <span class="text-[11px] font-mono text-brass shrink-0">Craftear →</span>
          </button>
        `).join("") : `<div class="p-3 text-xs text-muted">Sin recetas encontradas para "${q}".</div>`;
        craftSearchDropdown.classList.remove("hidden");
        craftSearchDropdown.querySelectorAll("[data-cpick]").forEach((b) => b.addEventListener("click", () => {
          const fk = b.dataset.cpick;
          craftSearchDropdown.classList.add("hidden");
          craftSearchInput.value = "";
          selectCraftFamily(fk);
        }));
      } catch (err) {
        craftSearchDropdown.innerHTML = `<div class="p-3 text-xs text-terracotta">Error buscando recetas: ${err.message}</div>`;
        craftSearchDropdown.classList.remove("hidden");
      }
    }, 220);
  });
}

let mountSearchTimer = null;
const mountSearchInput = document.getElementById("mountSearchInput");
const mountSearchDropdown = document.getElementById("mountSearchDropdown");
if (mountSearchInput && mountSearchDropdown) {
  mountSearchInput.addEventListener("input", () => {
    const q = mountSearchInput.value.trim();
    clearTimeout(mountSearchTimer);
    if (!q) {
      mountSearchDropdown.classList.add("hidden");
      return;
    }
    mountSearchTimer = setTimeout(async () => {
      try {
        const data = await apiGet(`/api/mounts/search?q=${encodeURIComponent(q)}&limit=18`);
        mountSearchDropdown.innerHTML = data.results.length ? data.results.map((r) => `
          <button type="button" data-mpick="${r.output_id}" data-mbreed="${r.has_breeding ? "1" : "0"}" class="w-full text-left px-3 py-2 rounded-xl hover:bg-white/10 flex items-center justify-between gap-2 transition">
            <div class="min-w-0">
              <div class="text-xs font-semibold truncate">${r.name_es} <span class="text-muted font-normal">/ ${r.name_en}</span></div>
              <div class="text-[10px] text-muted">T${r.tier}${r.enchant ? "." + r.enchant : ""} · ${r.has_breeding ? "Cría + Armado" : "Solo Armar"}</div>
            </div>
            <span class="text-[11px] font-mono text-brass shrink-0">Elegir →</span>
          </button>
        `).join("") : `<div class="p-3 text-xs text-muted">Sin monturas encontradas para "${q}".</div>`;
        mountSearchDropdown.classList.remove("hidden");
        mountSearchDropdown.querySelectorAll("[data-mpick]").forEach((b) => b.addEventListener("click", () => {
          state.mountOutputId = b.dataset.mpick;
          state.mountFlow = b.dataset.mbreed === "1" ? "full" : "saddler";
          mountSearchDropdown.classList.add("hidden");
          mountSearchInput.value = "";
          loadCraftingAndMounts();
        }));
      } catch (err) {
        mountSearchDropdown.innerHTML = `<div class="p-3 text-xs text-terracotta">Error buscando monturas: ${err.message}</div>`;
        mountSearchDropdown.classList.remove("hidden");
      }
    }, 220);
  });
}

document.querySelectorAll(".quick-pick").forEach((b) => b.addEventListener("click", () => {
  state.familyKey = b.dataset.quick;
  state.tier = Number(b.dataset.tier);
  state.enchant = Number(b.dataset.ench);
  state.tab = "inspector";
  updateTopControls();
  loadInspector();
}));

document.querySelectorAll(".server-btn").forEach((b) => b.addEventListener("click", () => {
  state.server = b.dataset.server;
  refreshActiveTab();
}));

document.querySelectorAll(".tab-btn").forEach((b) => b.addEventListener("click", () => {
  state.tab = b.dataset.tab;
  refreshActiveTab();
}));

document.getElementById("premiumBtn").addEventListener("click", () => {
  state.premium = !state.premium;
  refreshActiveTab();
});

document.getElementById("syncCatalogBtn").addEventListener("click", async () => {
  const badge = document.getElementById("catalogStatusBadge");
  badge.textContent = "Sincronizando catálogo...";
  try {
    const res = await apiPost("/api/catalog/sync", {});
    if (res.status === "fallback") {
      showNotice(`No se pudo descargar el catálogo completo de ao-bin-dumps (${res.error || "sin conexión"}); usando respaldo local.`, "warn");
    } else {
      showNotice(`Catálogo bilingüe actualizado (${fmt(res.count)} objetos).`, "ok");
    }
  } catch (err) {
    showNotice(`Error sincronizando catálogo desde GitHub: ${err.message}`, "error");
  }
  await loadHealth();
});

document.getElementById("addWatchBtn").addEventListener("click", async () => {
  if (!state.currentItemView) return;
  const it = state.currentItemView.item;
  const target = state.currentItemView.best_buy ? state.currentItemView.best_buy.sell_min : 1000;
  const city = state.currentItemView.best_buy ? state.currentItemView.best_buy.city : "Caerleon";
  try {
    await apiPost("/api/watchlist", {
      server: state.server,
      item_id: it.unique_name,
      item_name: it.name_es,
      city,
      condition: "below",
      target_price: target,
    });
    showNotice(`Alerta guardada para ${it.name_es} en ${city}.`, "ok");
    state.tab = "gold";
    refreshActiveTab({ forceGold: true });
  } catch (err) {
    showNotice(`No se pudo guardar la alerta en SQLite: ${err.message}`, "error");
  }
});

document.querySelectorAll(".arb-tier-btn").forEach((b) => b.addEventListener("click", () => { state.arbTier = b.dataset.arbtier; loadArbitrage(); }));
document.querySelectorAll(".arb-strat-btn").forEach((b) => b.addEventListener("click", () => { state.arbStrategy = b.dataset.arbstrat; loadArbitrage(); }));
document.getElementById("arbBuyModeBtn").addEventListener("click", () => {
  state.arbBuyMode = state.arbBuyMode === "direct" ? "buy_order" : "direct";
  loadArbitrage();
});
["arbCatFilter", "arbAgeFilter", "arbMinVolFilter", "arbReliableOnly", "arbDeepScan", "arbIncludeBrecilien"].forEach((id) => {
  document.getElementById(id)?.addEventListener("change", loadArbitrage);
});
document.getElementById("arbSortMode")?.addEventListener("change", renderArbitrageView);
document.getElementById("arbSnapshotBtn")?.addEventListener("click", triggerArbitrageSnapshot);
let arbBudgetTimer = null;
document.getElementById("arbBudget").addEventListener("input", () => {
  clearTimeout(arbBudgetTimer);
  arbBudgetTimer = setTimeout(loadArbitrage, 250);
});
document.querySelectorAll(".craft-mode-btn").forEach((b) => b.addEventListener("click", () => { state.craftMode = b.dataset.craftmode; loadCraftingAndMounts(); }));
document.querySelectorAll(".mount-flow-btn").forEach((b) => b.addEventListener("click", () => { state.mountFlow = b.dataset.mflow; loadCraftingAndMounts(); }));
["craftRrr", "journalToggle", "mountFocusToggle"].forEach((id) => {
  document.getElementById(id).addEventListener("change", loadCraftingAndMounts);
});
let liveCalcTimer = null;
["craftQty", "craftFee", "mountQty", "mountFee"].forEach((id) => {
  const el = document.getElementById(id);
  el.addEventListener("input", () => {
    clearTimeout(liveCalcTimer);
    liveCalcTimer = setTimeout(loadCraftingAndMounts, 150);
  });
});
document.getElementById("goldInputAmt").addEventListener("input", updateGoldConverter);
document.querySelectorAll(".btype-btn").forEach((b) => b.addEventListener("click", () => { state.buildType = b.dataset.btype; loadBuilds(); }));
document.getElementById("reloadBuildsBtn").addEventListener("click", loadBuilds);
document.getElementById("refreshBtn").addEventListener("click", () => {
  const icon = document.getElementById("refreshSpin");
  icon.style.transform = "rotate(360deg)";
  setTimeout(() => { icon.style.transform = ""; }, 500);
  refreshActiveTab({ forceGold: true });
});

function refreshActiveTab({ forceGold = false } = {}) {
  updateTopControls();
  const goldStale = state.goldLoadedServer !== state.server || (Date.now() - state.goldLoadedAt > 60000);
  if (forceGold || state.tab === "gold" || goldStale) {
    loadGoldAndWatchlist();
  }
  if (state.tab === "inspector") loadInspector();
  else if (state.tab === "arbitrage") loadArbitrage();
  else if (state.tab === "crafting") loadCraftingAndMounts();
  else if (state.tab === "builds") loadBuilds();
}

let resizeTimer = null;
window.addEventListener("resize", () => {
  if (window.innerWidth === state.lastWidth) return;
  state.lastWidth = window.innerWidth;
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(() => {
    requestAnimationFrame(() => {
      if (state.tab === "inspector" && state.currentItemView?.history?.length) {
        const h = state.currentItemView.history;
        drawComboChart("inspHistoryChart", h.map((x) => x.avg_price), h.map((x) => x.item_count), h.map((x) => x.timestamp.slice(5)), "#52b788");
      }
    });
  }, 120);
});

const wifiModal = document.getElementById("wifiModal");
document.getElementById("wifiModalBtn").addEventListener("click", async () => {
  wifiModal.classList.remove("hidden");
  document.getElementById("wifiQrBox").innerHTML = `<span class="text-xs text-muted">Generando QR...</span>`;
  try {
    const info = await apiGet("/api/network-info");
    document.getElementById("wifiQrBox").innerHTML = info.qr_svg;
    document.getElementById("wifiLanUrl").textContent = info.lan_url;
  } catch (err) {
    document.getElementById("wifiQrBox").innerHTML = `<span class="text-xs text-terracotta">${err.message}</span>`;
  }
});
document.getElementById("closeWifiModal").addEventListener("click", () => wifiModal.classList.add("hidden"));
wifiModal.addEventListener("click", (e) => {
  if (e.target === wifiModal) wifiModal.classList.add("hidden");
});
document.getElementById("copyWifiUrlBtn").addEventListener("click", async () => {
  const url = document.getElementById("wifiLanUrl").textContent;
  if (navigator.clipboard && url) {
    await navigator.clipboard.writeText(url);
    document.getElementById("copyWifiUrlBtn").textContent = "Copiado";
    setTimeout(() => { document.getElementById("copyWifiUrlBtn").textContent = "Copiar"; }, 1500);
  }
});

if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("/sw.js").catch(() => {});
}

loadHealth();
refreshActiveTab();

