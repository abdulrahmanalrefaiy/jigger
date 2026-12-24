(function () {
  if (document.getElementById("jgos-style")) return;
  const STORE_KEY = "barmx_jgos_v1";
  const defaultState = {
    activeDept: "All",
    range: "3M",
    deptItems: [
      { id: "d1", dept: "Kitchen", name: "Chicken Breast", unit: "kg", qty: 8, par: 15, cost: 6.5 },
      { id: "d2", dept: "Kitchen", name: "Cooking Oil", unit: "L", qty: 6, par: 10, cost: 3.2 },
      { id: "d3", dept: "Coffee & Prep", name: "Oat Milk", unit: "L", qty: 4, par: 12, cost: 3.8 },
      { id: "d4", dept: "Cleaning", name: "Dish Soap", unit: "L", qty: 2, par: 6, cost: 2.5 },
    ],
    snapshots: [
      { date: "2026-01", inv: 4200, margin: 72.1, costPct: 27.9, waste: 290 },
      { date: "2026-03", inv: 4550, margin: 73.8, costPct: 26.2, waste: 245 },
      { date: "2026-06", inv: 4820, margin: 75.4, costPct: 24.6, waste: 210 },
      { date: "2026-09", inv: 5100, margin: 76.2, costPct: 23.8, waste: 195 },
      { date: "2026-12", inv: 5450, margin: 77.6, costPct: 22.4, waste: 160 },
    ],
  };
  let st = JSON.parse(localStorage.getItem(STORE_KEY) || "null") || defaultState;
  const saveSt = () => localStorage.setItem(STORE_KEY, JSON.stringify(st));
  const fmtMoney = (n) => "$" + Number(n || 0).toFixed(2);

  const style = document.createElement("style");
  style.id = "jgos-style";
  style.textContent = `
    .jgos-btn { background:#0b5f86; color:#fff; border:none; padding:8px 12px; border-radius:9px; font-weight:700; cursor:pointer; font-size:0.82rem; }
    .jgos-btn.gold { background:#d99a26; color:#0b1c26; }
    .jgos-btn.dark { background:#0b1c26; color:#e5e7eb; border:1px solid #1e3a4c; }
    .jgos-btn.sm { padding:5px 9px; font-size:0.76rem; }
    .jgos-row { display:flex; justify-content:space-between; align-items:center; gap:8px; padding:10px; border:1px solid #e2e8f0; border-radius:10px; margin-bottom:8px; flex-wrap:wrap; }
    .jgos-chip { padding:6px 11px; border-radius:999px; border:1px solid #cbd5e1; background:#fff; cursor:pointer; font-weight:700; font-size:0.78rem; }
    .jgos-chip.active { background:#0b1c26; color:#d99a26; border-color:#0b1c26; }
    .jgos-kpi-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(135px,1fr)); gap:8px; margin-bottom:12px; }
    .jgos-kpi { background:#0b1c26; color:#fff; border-radius:11px; padding:10px 12px; border:1px solid #1b3a4b; }
    .jgos-kpi small { display:block; font-size:0.72rem; color:#94a3b8; }
    .jgos-kpi strong { font-size:1.15rem; color:#d99a26; }
    .jgos-up { color:#22c55e; font-weight:800; font-size:0.78rem; }
    .jgos-dn { color:#ef4444; font-weight:800; font-size:0.78rem; }
    .jgos-chart-wrap { background:#0b1c26; border-radius:14px; padding:12px; border:1px solid #1b3a4b; }
  `;
  document.head.appendChild(style);

  const tabsBar = document.querySelector(".tabs");
  const container = document.querySelector(".wrap") || document.body;
  if (!tabsBar) return;

  const newTabs = [
    { id: "jgos-depts", label: "Kitchen & Depts" },
    { id: "jgos-health", label: "Health (1M-1Y)" },
    { id: "jgos-share", label: "Share & Export" },
  ];

  function hideAllPanels() {
    document.querySelectorAll("section.panel").forEach((s) => s.classList.add("hidden"));
    document.querySelectorAll(".tabs button").forEach((b) => b.classList.remove("active"));
  }

  newTabs.forEach((t) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.textContent = t.label;
    btn.dataset.jgosTab = t.id;
    btn.addEventListener("click", () => {
      hideAllPanels();
      btn.classList.add("active");
      document.getElementById(t.id).classList.remove("hidden");
      if (t.id === "jgos-health") renderChart();
    });
    tabsBar.appendChild(btn);

    const sec = document.createElement("section");
    sec.id = t.id;
    sec.className = "panel hidden";
    container.appendChild(sec);
  });

  // Hide our addon panels when any original tab button is clicked
  tabsBar.querySelectorAll("button:not([data-jgos-tab])").forEach((b) => {
    b.addEventListener("click", () => {
      newTabs.forEach((t) => document.getElementById(t.id)?.classList.add("hidden"));
    });
  });

  function renderDepts() {
    const sec = document.getElementById("jgos-depts");
    const depts = ["All", "Bar", "Kitchen", "Coffee & Prep", "Cleaning"];
    const baseItems = (() => {
      try {
        const raw = JSON.parse(localStorage.getItem("jigger_v2_data") || "null") || {};
        return (raw.items || []).map((i) => ({ ...i, dept: "Bar", _isBar: true }));
      } catch { return []; }
    })();
    const all = [...baseItems, ...st.deptItems];
    const shown = st.activeDept === "All" ? all : all.filter((x) => x.dept === st.activeDept);
    const lows = shown.filter((x) => Number(x.qty) < Number(x.par));
    const estOrder = lows.reduce((s, x) => s + Math.max(0, x.par - x.qty) * Number(x.cost || 0), 0);

    sec.innerHTML = `
      <div class="card">
        <h2 style="margin:0 0 10px;">Full Restaurant Departments & Quick Count</h2>
        <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:12px;">
          ${depts.map((d) => `<button type="button" class="jgos-chip ${st.activeDept === d ? "active" : ""}" data-dept="${d}">${d}</button>`).join("")}
        </div>
        <div class="jgos-kpi-grid">
          <div class="jgos-kpi"><small>Items Shown</small><strong>${shown.length}</strong></div>
          <div class="jgos-kpi"><small>Below Par</small><strong>${lows.length}</strong></div>
          <div class="jgos-kpi"><small>Est. Restock</small><strong>${fmtMoney(estOrder)}</strong></div>
        </div>
        <div id="jgos-dept-list">
          ${shown.map((x) => {
            const pct = x.par > 0 ? Math.min(100, Math.round((x.qty / x.par) * 100)) : 100;
            const col = pct >= 100 ? "#16a34a" : pct >= 50 ? "#d97706" : "#dc2626";
            return `<div class="jgos-row">
              <div>
                <strong>${x.name}</strong> <small style="color:#64748b;">(${x.dept})</small><br>
                <small style="color:${col};font-weight:700;">${x.qty} / ${x.par} ${x.unit || ""} (${pct}%)</small>
              </div>
              ${x._isBar ? `<small style="color:#64748b;">Edit in Stock tab</small>` : `
              <div style="display:flex;gap:4px;">
                <button type="button" class="jgos-btn dark sm" data-adj="${x.id}" data-d="-0.5">-0.5</button>
                <button type="button" class="jgos-btn dark sm" data-adj="${x.id}" data-d="0.5">+0.5</button>
                <button type="button" class="jgos-btn sm" data-adj="${x.id}" data-d="1">+1</button>
              </div>`}
            </div>`;
          }).join("")}
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:10px;">
          <button type="button" class="jgos-btn gold" id="jgos-wa-order">Send Daily Order (WhatsApp)</button>
          <button type="button" class="jgos-btn" id="jgos-add-dept-item">+ Add Kitchen/Dept Item</button>
        </div>
      </div>
      <div class="card">
        <h2 style="margin:0 0 10px;">Kitchen Dish Food Cost % Calculator</h2>
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:8px;">
          <label>Ingredients Cost ($)<input id="jgos-fc-cost" type="number" step="0.1" value="4.20"></label>
          <label>Menu Price ($)<input id="jgos-fc-price" type="number" step="0.5" value="15.00"></label>
        </div>
        <div id="jgos-fc-out" style="margin-top:8px;font-weight:800;"></div>
      </div>
    `;

    sec.querySelectorAll("[data-dept]").forEach((b) => b.onclick = () => { st.activeDept = b.dataset.dept; saveSt(); renderDepts(); });
    sec.querySelectorAll("[data-adj]").forEach((b) => b.onclick = () => {
      const it = st.deptItems.find((i) => i.id === b.dataset.adj);
      if (it) { it.qty = Math.max(0, Math.round((Number(it.qty) + Number(b.dataset.d)) * 100) / 100); saveSt(); renderDepts(); }
    });
    sec.querySelector("#jgos-add-dept-item").onclick = () => {
      const name = prompt("Item name (e.g. Salmon Fillet):");
      if (!name) return;
      const dept = prompt("Department (Kitchen / Coffee & Prep / Cleaning):", "Kitchen") || "Kitchen";
      const unit = prompt("Unit (kg / L / box / jar):", "kg") || "kg";
      const par = Number(prompt("Par level:", "10")) || 10;
      const qty = Number(prompt("Current qty:", "4")) || 0;
      const cost = Number(prompt("Unit cost ($):", "5")) || 0;
      st.deptItems.push({ id: "d_" + Date.now(), dept, name, unit, qty, par, cost });
      saveSt(); renderDepts();
    };
    sec.querySelector("#jgos-wa-order").onclick = () => {
      const lines = lows.map((i) => `- ${i.name} [${i.dept}]: ${(Math.max(0, i.par - i.qty)).toFixed(2)} ${i.unit || ""}`);
      const msg = `Daily Restock Order (${st.activeDept}):\n` + (lines.length ? lines.join("\n") : "All items above par!") + `\nEst. Total: ${fmtMoney(estOrder)}`;
      window.open("https://wa.me/?text=" + encodeURIComponent(msg), "_blank");
    };
    const calcFc = () => {
      const c = Number(sec.querySelector("#jgos-fc-cost").value) || 0;
      const p = Number(sec.querySelector("#jgos-fc-price").value) || 0;
      const pct = p > 0 ? (c / p) * 100 : 0;
      const tag = pct <= 30 ? "Ideal <=30%" : pct <= 35 ? "Watch 30-35%" : "High >35%";
      const col = pct <= 30 ? "#16a34a" : pct <= 35 ? "#d97706" : "#dc2626";
      sec.querySelector("#jgos-fc-out").innerHTML = `Food Cost: <span style="color:${col};">${pct.toFixed(1)}% (${tag})</span> | Gross Profit: ${fmtMoney(p - c)}`;
    };
    sec.querySelector("#jgos-fc-cost").oninput = calcFc;
    sec.querySelector("#jgos-fc-price").oninput = calcFc;
    calcFc();
  }

  let chartObj = null;
  function renderHealthShell() {
    const sec = document.getElementById("jgos-health");
    const last = st.snapshots[st.snapshots.length - 1] || { inv: 0, margin: 0, costPct: 0, waste: 0 };
    const first = st.snapshots[0] || last;
    const diff = (last.margin - first.margin).toFixed(1);
    sec.innerHTML = `
      <div class="card">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px;">
          <h2 style="margin:0;">Business Health Chart (Stock-Style)</h2>
          <div style="display:flex;gap:5px;">
            ${["1M", "3M", "6M", "1Y"].map((r) => `<button type="button" class="jgos-chip ${st.range === r ? "active" : ""}" data-range="${r}">${r}</button>`).join("")}
          </div>
        </div>
        <div class="jgos-kpi-grid">
          <div class="jgos-kpi"><small>Gross Margin</small><strong>${last.margin}%</strong> <span class="${diff >= 0 ? "jgos-up" : "jgos-dn"}">${diff >= 0 ? "+" : ""}${diff}%</span></div>
          <div class="jgos-kpi"><small>Cost %</small><strong>${last.costPct}%</strong></div>
          <div class="jgos-kpi"><small>Inventory Value</small><strong>${fmtMoney(last.inv)}</strong></div>
          <div class="jgos-kpi"><small>Waste</small><strong>${fmtMoney(last.waste)}</strong></div>
        </div>
        <div class="jgos-chart-wrap"><canvas id="jgos-chart" height="120"></canvas></div>
        <div style="display:flex;gap:8px;margin-top:10px;flex-wrap:wrap;">
          <button type="button" class="jgos-btn gold" id="jgos-log-snap">+ Log Monthly Snapshot</button>
        </div>
      </div>`;
    sec.querySelectorAll("[data-range]").forEach((b) => b.onclick = () => { st.range = b.dataset.range; saveSt(); renderHealthShell(); renderChart(); });
    sec.querySelector("#jgos-log-snap").onclick = () => {
      const date = new Date().toISOString().slice(0, 7);
      const inv = Number(prompt("Inventory value ($):", String(last.inv))) || last.inv;
      const costPct = Number(prompt("Avg Pour/Food Cost %:", String(last.costPct))) || last.costPct;
      const waste = Number(prompt("Total waste this month ($):", String(last.waste))) || last.waste;
      const margin = Math.round((100 - costPct) * 10) / 10;
      st.snapshots.push({ date, inv, margin, costPct, waste });
      saveSt(); renderHealthShell(); renderChart();
    };
  }

  function renderChart() {
    const draw = () => {
      const canvas = document.getElementById("jgos-chart");
      if (!canvas || !window.Chart) return;
      const limit = { "1M": 2, "3M": 3, "6M": 6, "1Y": 12 }[st.range] || 12;
      const rows = st.snapshots.slice(-limit);
      if (chartObj) chartObj.destroy();
      chartObj = new window.Chart(canvas, {
        type: "line",
        data: {
          labels: rows.map((r) => r.date),
          datasets: [
            { label: "Gross Margin %", data: rows.map((r) => r.margin), borderColor: "#22c55e", backgroundColor: "rgba(34,197,94,0.12)", fill: true, tension: 0.35, borderWidth: 2.5 },
            { label: "Pour/Food Cost %", data: rows.map((r) => r.costPct), borderColor: "#d99a26", backgroundColor: "rgba(217,154,38,0.08)", fill: true, tension: 0.35, borderWidth: 2.5 },
          ],
        },
        options: {
          responsive: true,
          plugins: { legend: { labels: { color: "#e2e8f0" } } },
          scales: { x: { ticks: { color: "#94a3b8" } }, y: { ticks: { color: "#94a3b8" } } },
        },
      });
    };
    if (window.Chart) draw();
    else {
      const sc = document.createElement("script");
      sc.src = "https://cdn.jsdelivr.net/npm/chart.js@4.4.4/dist/chart.umd.min.js";
      sc.onload = draw;
      document.head.appendChild(sc);
    }
  }

  function renderShare() {
    const sec = document.getElementById("jgos-share");
    sec.innerHTML = `
      <div class="card">
        <h2 style="margin:0 0 10px;">Owner Sharing, CSV & Backup</h2>
        <p style="font-size:0.84rem;color:#64748b;margin-top:0;">Share a live snapshot with your owner/partner or export full records for accounting.</p>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button type="button" class="jgos-btn gold" id="jgos-share-wa">Share Owner Report (WhatsApp)</button>
          <button type="button" class="jgos-btn" id="jgos-exp-csv">Export Snapshots (CSV)</button>
          <button type="button" class="jgos-btn dark" id="jgos-exp-json">Download Full Backup (JSON)</button>
        </div>
      </div>`;
    sec.querySelector("#jgos-share-wa").onclick = () => {
      const last = st.snapshots[st.snapshots.length - 1] || {};
      const msg = `JIGGER Owner Health Report (${last.date || "Today"})\nGross Margin: ${last.margin}%\nCost %: ${last.costPct}%\nInventory Value: ${fmtMoney(last.inv)}\nWaste: ${fmtMoney(last.waste)}`;
      window.open("https://wa.me/?text=" + encodeURIComponent(msg), "_blank");
    };
    sec.querySelector("#jgos-exp-csv").onclick = () => {
      const csv = "date,inventory_usd,gross_margin_pct,cost_pct,waste_usd\n" + st.snapshots.map((r) => `${r.date},${r.inv},${r.margin},${r.costPct},${r.waste}`).join("\n");
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
      a.download = "jigger_health_report.csv";
      a.click();
    };
    sec.querySelector("#jgos-exp-json").onclick = () => {
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([JSON.stringify(st, null, 2)], { type: "application/json" }));
      a.download = "jigger_full_backup.json";
      a.click();
    };
  }

  renderDepts();
  renderHealthShell();
  renderShare();
})();
