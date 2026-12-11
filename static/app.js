"use strict";
const I18N = {
  en: {
    title: "Solana DCA Paper-Trading Backtester",
    subtitle: "DCA vs lump sum vs stablecoin — same budget, real CoinGecko history, risk shown first.",
    token: "Token (Solana ecosystem)", period: "Period",
    amount: "Amount per buy (USD)", freq: "Buy every (days)",
    cost: "Fee + slippage (bps/buy)", run: "Run backtest", running: "Running…",
    chart: "Equity curves — identical total budget",
    dca: "DCA (periodic buys + cash reserve)", lump: "Lump sum (all in day one)",
    stable: "Stablecoin (cash, 0% yield)", results: "Results",
    risk: "Risk panel — read before the returns",
    pool: "Solana on-chain context (GeckoTerminal)",
    buys: "DCA buy ledger", journal: "Decision journal",
    "journal-note": "The run is logged automatically. Add your own reasoning — would you start this plan, and what would make you stop? Saved only in your browser.",
    export: "Export journal (.md)", saved: "saved locally",
    disclaimer: "Paper-trading backtest for research and education only. Past performance does not predict future results. Not financial advice. No wallet, no orders, no real funds.",
    live: "● LIVE DATA", sample: "● SAMPLE DATA", stale: "◐ STALE DATA",
    budget: "Total budget (all strategies)", buys_n: "DCA buys",
    final: "final value", ret: "return on budget", dd: "max drawdown",
    units: "units held", avgcost: "DCA average cost",
    price_move: "Token price over period", vol: "Annualized volatility (daily log returns)",
    worst30: "Worst 30-day price move", worst_dd: "Worst equity drawdown (lump sum)",
    date: "Date", price: "Price", amt: "Buy", got: "Units", cum: "Cum. units", avg: "Avg cost",
    assumptions: (bps) => `Assumptions shown with every result: each buy pays ${bps} bps fee+slippage; stablecoin leg earns 0% yield; daily CoinGecko prices; no taxes; paper trading only.`,
    meta: (m, r) => `${m.coin.symbol} · ${r.start_date} → ${r.end_date} · price $${fmt(r.start_price)} → $${fmt(r.end_price)} (${pct(r.price_change_pct)}) · source: ${m.source.toUpperCase()} · fetched ${m.fetched_at.slice(0, 19).replace("T", " ")} UTC`,
    pool_line: (p) => `Highest-liquidity Solana pool in search results: ${esc(p.name)} on ${esc(p.dex)} — liquidity $${fmt(p.reserve_usd)}, 24h volume $${fmt(p.volume_24h_usd)} (${esc(String(p.source).toUpperCase())}) · pool address ${esc(p.address || "—")} (identity unverified — verify before trusting)`,
    journal_entry: (m, r) => `[${new Date().toISOString().slice(0, 19).replace("T", " ")} UTC] ${m.coin.symbol} ${m.days}d, $${m.amount} every ${m.freq_days}d, cost ${m.cost_bps}bps, source ${m.source.toUpperCase()} → DCA ${pct(r.strategies.dca.return_pct)} (DD ${pct(r.strategies.dca.max_drawdown_pct)}), lump ${pct(r.strategies.lump.return_pct)} (DD ${pct(r.strategies.lump.max_drawdown_pct)}), stable ${pct(r.strategies.stable.return_pct)}. Budget $${fmt(r.budget)}, ${r.n_buys} buys, avg cost $${fmt(r.avg_cost_dca)}.`,
  },
  zh: {
    title: "Solana 定投紙上交易回測器",
    subtitle: "定期定額 vs 一次投入 vs 持有穩定幣——相同總預算、CoinGecko 真實歷史價格、風險先行。",
    token: "代幣（Solana 生態）", period: "期間",
    amount: "每期金額（USD）", freq: "買入間隔（天）",
    cost: "手續費＋滑點（bps/次）", run: "執行回測", running: "回測中…",
    chart: "權益曲線——三策略總預算相同",
    dca: "定期定額（分批買入＋現金儲備）", lump: "一次投入（第一天全買）",
    stable: "持有穩定幣（現金，0% 收益）", results: "回測結果",
    risk: "風險面板——先看風險再看報酬",
    pool: "Solana 鏈上脈絡（GeckoTerminal）",
    buys: "定投買入明細", journal: "決策日誌",
    "journal-note": "每次回測會自動記錄。寫下你的判斷——你會啟動這個計畫嗎？什麼情況會讓你停？只存在你的瀏覽器。",
    export: "匯出日誌（.md）", saved: "已存本機",
    disclaimer: "紙上交易回測，僅供研究與教育。過去績效不代表未來結果。非投資建議。無錢包、無下單、無真實資金。",
    live: "● 即時數據", sample: "● 範例數據", stale: "◐ 舊數據 STALE",
    budget: "總預算（三策略相同）", buys_n: "定投次數",
    final: "期末價值", ret: "預算報酬率", dd: "最大回撤",
    units: "持有單位", avgcost: "定投平均成本",
    price_move: "期間代幣價格變化", vol: "年化波動率（日對數報酬）",
    worst30: "最差 30 天價格變化", worst_dd: "最差權益回撤（一次投入）",
    date: "日期", price: "價格", amt: "金額", got: "買入單位", cum: "累計單位", avg: "平均成本",
    assumptions: (bps) => `假設與結果一併顯示：每次買入扣 ${bps} bps 手續費＋滑點；穩定幣腿 0% 收益；CoinGecko 日價格；不含稅；純紙上交易。`,
    meta: (m, r) => `${m.coin.symbol} · ${r.start_date} → ${r.end_date} · 價格 $${fmt(r.start_price)} → $${fmt(r.end_price)}（${pct(r.price_change_pct)}）· 來源：${m.source.toUpperCase()} · 抓取 ${m.fetched_at.slice(0, 19).replace("T", " ")} UTC`,
    pool_line: (p) => `搜尋結果中流動性最高的 Solana 池：${esc(p.name)}（${esc(p.dex)}）——流動性 $${fmt(p.reserve_usd)}，24h 交易量 $${fmt(p.volume_24h_usd)}（${esc(String(p.source).toUpperCase())}）· 池地址 ${esc(p.address || "—")}（身分未驗證，使用前請核對）`,
    journal_entry: (m, r) => `[${new Date().toISOString().slice(0, 19).replace("T", " ")} UTC] ${m.coin.symbol} ${m.days}天，每 ${m.freq_days} 天 $${m.amount}，成本 ${m.cost_bps}bps，來源 ${m.source.toUpperCase()} → 定投 ${pct(r.strategies.dca.return_pct)}（回撤 ${pct(r.strategies.dca.max_drawdown_pct)}）、一次投入 ${pct(r.strategies.lump.return_pct)}（回撤 ${pct(r.strategies.lump.max_drawdown_pct)}）、穩定幣 ${pct(r.strategies.stable.return_pct)}。預算 $${fmt(r.budget)}，${r.n_buys} 次買入，平均成本 $${fmt(r.avg_cost_dca)}。`,
  },
};
let lang = "en", last = null, journalLog = [];
const $ = (id) => document.getElementById(id);
const t = () => I18N[lang];
function fmt(v) {
  if (v === null || v === undefined) return "—";
  const a = Math.abs(v);
  const d = a >= 1000 ? 0 : a >= 1 ? 2 : a >= 0.01 ? 4 : 8;
  return v.toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d });
}
function pct(v) { return (v >= 0 ? "+" : "") + v.toFixed(1) + "%"; }
// Escape untrusted text (e.g. on-chain pool names anyone can create)
// before it enters innerHTML — stored-XSS guard (audit D1).
function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function applyLang() {
  document.documentElement.lang = lang === "zh" ? "zh-Hant" : "en";
  $("t-title").textContent = t().title;
  $("t-subtitle").textContent = t().subtitle;
  document.querySelectorAll("[data-i]").forEach((el) => {
    const k = el.dataset.i;
    if (t()[k]) el.textContent = t()[k];
  });
  $("run").textContent = t().run;
  $("journal-export").textContent = t().export;
  $("lang-en").classList.toggle("active", lang === "en");
  $("lang-zh").classList.toggle("active", lang === "zh");
  if (last) render(last.meta, last.result, last.pool, false);
}

function drawChart(chart, source) {
  const c = $("chart"), ctx = c.getContext("2d");
  const W = c.width, H = c.height, padL = 90, padR = 30, padT = 30, padB = 50;
  ctx.clearRect(0, 0, W, H);
  const vals = chart.flatMap((p) => [p.dca, p.lump, p.stable]);
  let lo = Math.min(...vals), hi = Math.max(...vals);
  const span = (hi - lo) || 1; lo -= span * 0.08; hi += span * 0.08;
  const X = (i) => padL + (W - padL - padR) * i / (chart.length - 1);
  const Y = (v) => padT + (H - padT - padB) * (1 - (v - lo) / (hi - lo));
  ctx.strokeStyle = "#22305c"; ctx.fillStyle = "#8fa1c4"; ctx.font = "20px sans-serif";
  for (let g = 0; g <= 4; g++) {
    const v = lo + (hi - lo) * g / 4, y = Y(v);
    ctx.beginPath(); ctx.moveTo(padL, y); ctx.lineTo(W - padR, y); ctx.stroke();
    ctx.fillText("$" + fmt(v), 8, y + 6);
  }
  ctx.fillText(chart[0].date, padL, H - 14);
  const lastDate = chart[chart.length - 1].date;
  ctx.fillText(lastDate, W - padR - ctx.measureText(lastDate).width, H - 14);
  const series = [["stable", "#f5c542"], ["lump", "#9945ff"], ["dca", "#14f195"]];
  for (const [key, color] of series) {
    ctx.strokeStyle = color; ctx.lineWidth = key === "dca" ? 4 : 3;
    ctx.beginPath();
    chart.forEach((p, i) => i ? ctx.lineTo(X(i), Y(p[key])) : ctx.moveTo(X(i), Y(p[key])));
    ctx.stroke();
  }
  ctx.lineWidth = 1;
  if (source && source !== "live") {  // honest-data watermark (audit D3)
    ctx.save();
    ctx.font = "bold 120px sans-serif";
    ctx.fillStyle = "rgba(255,92,122,0.16)";
    ctx.textAlign = "center";
    ctx.fillText(source.toUpperCase(), W / 2, H / 2 + 40);
    ctx.restore();
  }
}

function render(meta, r, pool, logIt = true) {
  last = { meta, result: r, pool };
  const badge = $("badge");
  badge.textContent = meta.source === "live" ? t().live
    : meta.source === "stale" ? t().stale : t().sample;
  badge.classList.toggle("sample", meta.source !== "live");
  $("assumptions").textContent = t().assumptions(meta.cost_bps);
  $("meta-line").textContent = t().meta(meta, r);
  $("attribution").textContent = meta.attribution + " · " + meta.fetched_at.slice(0, 19).replace("T", " ") + " UTC";
  drawChart(r.chart, meta.source);
  const names = { dca: t().dca, lump: t().lump, stable: t().stable };
  $("cards").innerHTML = ["dca", "lump", "stable"].map((k) => {
    const s = r.strategies[k];
    return `<div class="card"><h4>${names[k]}</h4>
      <div class="big">$${fmt(s.final_value)}</div>
      <div class="ret ${s.return_pct >= 0 ? "pos" : "neg"}">${pct(s.return_pct)} <span style="color:#8fa1c4;font-weight:400">${t().ret}</span></div>
      <p>${t().budget}: $${fmt(r.budget)}<br>${t().dd}: ${pct(s.max_drawdown_pct)}<br>${t().units}: ${fmt(s.units)} ${esc(meta.coin.symbol)}</p></div>`;
  }).join("");
  $("risk-list").innerHTML = [
    `${t().price_move}: <b>${pct(r.price_change_pct)}</b> ($${fmt(r.start_price)} → $${fmt(r.end_price)})`,
    `${t().vol}: <b>${r.risk.annualized_vol_pct.toFixed(1)}%</b>`,
    `${t().worst30}: <b>${r.risk.worst_30d_pct === null ? "—" : pct(r.risk.worst_30d_pct)}</b>`,
    `${t().worst_dd}: <b>${pct(r.strategies.lump.max_drawdown_pct)}</b> · DCA ${pct(r.strategies.dca.max_drawdown_pct)}`,
    `${t().avgcost}: <b>$${fmt(r.avg_cost_dca)}</b> · ${t().buys_n}: <b>${r.n_buys}</b>`,
  ].map((x) => `<li>${x}</li>`).join("");
  if (pool) $("pool-line").innerHTML =
    t().pool_line(pool) + (pool.url ? ` · <a href="${esc(pool.url)}" target="_blank" rel="noopener noreferrer" style="color:#14f195">GeckoTerminal</a>` : "");
  $("buys").innerHTML =
    `<tr><th>${t().date}</th><th>${t().price}</th><th>${t().amt}</th><th>${t().got}</th><th>${t().cum}</th><th>${t().avg}</th></tr>` +
    r.buys.map((b) => `<tr><td>${esc(b.date)}</td><td>$${fmt(b.price)}</td><td>$${fmt(b.amount)}</td><td>${fmt(b.units)}</td><td>${fmt(b.cum_units)}</td><td>$${fmt(b.avg_cost)}</td></tr>`).join("");
  if (logIt) {
    journalLog.push(t().journal_entry(meta, r));
    $("journal-log").textContent = journalLog.join("\n\n");
  }
}

async function run() {
  $("run").textContent = t().running;
  const coin = $("coin").value;
  const symbol = $("coin").selectedOptions[0].dataset.symbol;
  const qs = new URLSearchParams({
    coin, days: $("days").value, amount: $("amount").value,
    freq: $("freq").value, cost_bps: $("cost").value,
  });
  try {
    const [bt, pool] = await Promise.all([
      fetch("/api/backtest?" + qs).then((r) => r.json()),
      fetch("/api/pool?symbol=" + encodeURIComponent(symbol)).then((r) => r.json()).catch(() => null),
    ]);
    render(bt.meta, bt.result, pool);
  } finally {
    $("run").textContent = t().run;
  }
}

async function init() {
  const { tokens } = await fetch("/api/tokens").then((r) => r.json());
  $("coin").innerHTML = tokens.map((x) =>
    `<option value="${esc(x.id)}" data-symbol="${esc(x.symbol)}">${esc(x.symbol)} — ${esc(x.name)}</option>`).join("");
  $("journal-text").value = localStorage.getItem("dca-journal") || "";
  $("journal-text").addEventListener("input", (e) => {
    localStorage.setItem("dca-journal", e.target.value);
    $("journal-saved").textContent = t().saved;
  });
  $("journal-export").addEventListener("click", () => {
    const md = "# Decision journal — Solana DCA Paper-Trading Backtester\n\n" +
      journalLog.join("\n\n") + "\n\n## My reasoning\n\n" + $("journal-text").value + "\n";
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([md], { type: "text/markdown" }));
    a.download = "dca-decision-journal.md"; a.click();
    URL.revokeObjectURL(a.href);
  });
  $("run").addEventListener("click", run);
  $("lang-en").addEventListener("click", () => { lang = "en"; applyLang(); });
  $("lang-zh").addEventListener("click", () => { lang = "zh"; applyLang(); });
  applyLang();
  await run();
}
init();
