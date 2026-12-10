/* Max return page. Reads data/dashboard_max.json written by run.py every weekday. */
(() => {
  "use strict";
  const $ = (s) => document.querySelector(s);
  const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  function el(tag, attrs, ...kids) {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v == null || v === false) continue;
      if (k === "class") n.className = v;
      else if (k === "text") n.textContent = v;
      else if (k === "style") n.style.cssText = v;
      else n.setAttribute(k, v === true ? "" : v);
    }
    for (const kid of kids.flat()) if (kid != null && kid !== false) n.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
    return n;
  }
  const svgEl = (tag, attrs) => {
    const n = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [k, v] of Object.entries(attrs || {})) n.setAttribute(k, v);
    return n;
  };
  const money = (v, d = 0) => v == null ? "–" : Number(v).toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d }) + " kr";
  const pct = (v, d = 1) => v == null ? "–" : (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v).toFixed(d) + "%";
  const cls = (v) => v > 0 ? "up" : v < 0 ? "down" : "";
  const fmtDate = (s, o = { day: "numeric", month: "short", year: "numeric" }) => new Date(s + "T12:00:00Z").toLocaleDateString("en-GB", o);
  const eur = (v) => v == null ? "–" : "€" + Number(v).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

  let D;
  fetch("data/dashboard_max.json?v=" + Date.now())
    .then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then((d) => { D = d; render(); })
    .catch((e) => {
      console.error(e);
      $("#stamp").textContent = "No data yet";
      document.querySelectorAll("section.panel, .race, .split").forEach((s) => (s.hidden = true));
      $("#lede").textContent += " It starts after the next daily run.";
    });

  function rebased() {
    // the S&P 500 fund from the America page, scaled to start at the same 10,000 kr on the day Max return started
    const rows = D.equity.filter((r) => r.max != null);
    const base = rows.length && rows[0].sp500 ? rows[0].sp500 : null;
    return rows.map((r) => ({ date: r.date, max: r.max, sp500: base && r.sp500 != null ? r.sp500 / base * D.config.starting_cash : null }));
  }

  function render() {
    const s = D.strategy, st = s.stats || {}, sig = D.signal;
    $("#stamp").replaceChildren(el("span", { class: "live", "aria-hidden": "true" }), `Prices as of ${fmtDate(D.as_of)}`);
    $("#gen").textContent = `Last run ${new Date(D.generated_at).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" })}`;
    if (D.demo) { const b = $("#banner"); b.hidden = false; b.textContent = "Demo data. These numbers are simulated."; }
    const rows = rebased();
    const spNow = rows.length ? rows[rows.length - 1].sp500 : null;
    const spRet = spNow ? (spNow / D.config.starting_cash - 1) * 100 : null;
    const mode = sig.above ? "2x Nasdaq-100" : "plain Nasdaq-100";
    $("#verdict").textContent = !st.days || st.days < 2
      ? `Day one. All ${money(D.config.starting_cash)} goes into ${mode}.`
      : `Max return is ${pct(st.total_return_pct)}` + (spRet != null ? `, against ${pct(spRet)} for the S&P 500 fund.` : ".");

    // race
    const tb = $("#race tbody");
    const spEq = rows.map((r) => r.sp500).filter((v) => v != null);
    const dd = (a) => { let pk = -1e9, w = 0; for (const v of a) { pk = Math.max(pk, v); w = Math.min(w, v / pk - 1); } return w * 100; };
    const spDay = spEq.length > 1 ? (spEq[spEq.length - 1] / spEq[spEq.length - 2] - 1) * 100 : 0;
    tb.replaceChildren(
      el("tr", {}, el("td", {}, el("span", { class: "key", style: "border-color:var(--momentum)" }), "Max return"),
        el("td", { class: "num big", text: money(st.value) }), el("td", { class: "num big " + cls(st.total_return_pct), text: pct(st.total_return_pct, 2) }),
        el("td", { class: "num " + cls(st.day_pct), text: pct(st.day_pct, 2) }), el("td", { class: "num hide-sm", text: money(s.after_tax_value) }),
        el("td", { class: "num hide-sm", text: money(s.costs_total) }), el("td", { class: "num hide-sm", text: pct(st.max_drawdown_pct) })),
      el("tr", {}, el("td", {}, el("span", { class: "key spy", style: "border-color:var(--spy)" }), "S&P 500 index fund, same start"),
        el("td", { class: "num big", text: money(spNow) }), el("td", { class: "num big " + cls(spRet), text: pct(spRet, 2) }),
        el("td", { class: "num " + cls(spDay), text: pct(spDay, 2) }), el("td", { class: "num hide-sm", text: "–" }),
        el("td", { class: "num hide-sm", text: "–" }), el("td", { class: "num hide-sm", text: spEq.length ? pct(dd(spEq)) : "–" })));

    chart(rows);
    holdings(s);
    signal(sig);
    log();
    research();
  }

  function chart(rows) {
    const host = $("#chart"); host.replaceChildren();
    const series = [{ id: "sp500", label: "S&P 500 index fund", c: "--spy", dash: true }, { id: "max", label: "Max return", c: "--momentum" }];
    $("#legend").replaceChildren(...series.slice().reverse().map((s) => el("span", { class: s.dash ? "dash" : "", style: `--c:var(${s.c})`, text: s.label })));
    if (!rows.length) return;
    const W = host.clientWidth || 800, H = host.clientHeight || 340, m = { l: 56, r: 90, t: 10, b: 26 };
    const iw = W - m.l - m.r, ih = H - m.t - m.b, n = rows.length;
    const vals = rows.flatMap((r) => [r.max, r.sp500]).filter((v) => v != null);
    let lo = Math.min(...vals, D.config.starting_cash), hi = Math.max(...vals, D.config.starting_cash);
    const pad = Math.max((hi - lo) * 0.1, 150); lo -= pad; hi += pad;
    const x = (i) => m.l + (n === 1 ? iw / 2 : (i / (n - 1)) * iw), y = (v) => m.t + (1 - (v - lo) / (hi - lo)) * ih;
    const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, "aria-hidden": "true" });
    for (let k = 0; k <= 4; k++) {
      const v = lo + (hi - lo) * k / 4;
      svg.append(svgEl("line", { class: "grid-line", x1: m.l, x2: m.l + iw, y1: y(v), y2: y(v) }));
      const t = svgEl("text", { class: "axis-text", x: m.l - 8, y: y(v) + 4, "text-anchor": "end" }); t.textContent = (v / 1000).toFixed(1) + "k kr"; svg.append(t);
    }
    const ticks = Math.min(4, n);
    for (let k = 0; k < ticks; k++) {
      const i = ticks === 1 ? 0 : Math.round(k / (ticks - 1) * (n - 1));
      const t = svgEl("text", { class: "axis-text", x: x(i), y: H - 6, "text-anchor": ticks === 1 ? "middle" : k === 0 ? "start" : k === ticks - 1 ? "end" : "middle" });
      t.textContent = fmtDate(rows[i].date, { day: "numeric", month: "short" }); svg.append(t);
    }
    const ends = [];
    for (const s of series) {
      const pts = rows.map((r, i) => r[s.id] == null ? null : `${x(i).toFixed(1)},${y(r[s.id]).toFixed(1)}`).filter(Boolean);
      if (!pts.length) continue;
      if (pts.length === 1) { const [cx, cy] = pts[0].split(","); svg.append(svgEl("circle", { cx, cy, r: 4, fill: css(s.c) })); }
      else svg.append(svgEl("polyline", { points: pts.join(" "), fill: "none", stroke: css(s.c), "stroke-width": 2, "stroke-linejoin": "round", "stroke-dasharray": s.dash ? "5 4" : "none" }));
      const last = rows[n - 1][s.id];
      if (last != null) ends.push({ v: last, y: y(last) });
    }
    ends.sort((a, b) => a.y - b.y);
    if (ends.length === 2 && ends[1].y - ends[0].y < 16) { const mid = (ends[0].y + ends[1].y) / 2; ends[0].y = mid - 8; ends[1].y = mid + 8; }
    for (const e of ends) { const t = svgEl("text", { class: "end-label", x: m.l + iw + 8, y: e.y + 4 }); t.textContent = money(e.v); svg.append(t); }
    host.append(svg);
  }

  function holdings(s) {
    const t = $("#holdings");
    t.replaceChildren(el("thead", {}, el("tr", {}, el("th", { text: "Fund" }), el("th", { class: "num", text: "Shares" }), el("th", { class: "num", text: "Value" }), el("th", { class: "num", text: "Return" }))),
      el("tbody", {}, s.holdings.length ? s.holdings.map((h) => el("tr", {},
        el("td", {}, el("span", { class: "tick", text: h.ticker }), el("span", { class: "name", text: h.name })),
        el("td", { class: "num", text: h.shares }), el("td", { class: "num", text: money(h.value) }),
        el("td", { class: "num " + cls(h.pnl_pct), text: pct(h.pnl_pct) }))) : [el("tr", {}, el("td", { colspan: 4, class: "empty", text: "All cash for now. The order below fills at the next market open." }))]));
    const p = $("#pending"); p.replaceChildren();
    if (s.pending.length) {
      p.append(el("h3", { text: "Orders for the next open" }));
      for (const o of s.pending) p.append(el("p", {}, el("b", { class: o.side > 0 ? "up" : "down", text: o.side > 0 ? "Buy " : "Sell " }),
        `${o.ticker}` + (o.budget_dkk ? ` for up to ${money(o.budget_dkk)}` : ""), el("br"), el("span", { class: "out", text: o.reason })));
    }
    const c = s.costs;
    $("#cash-line").textContent = `Cash ${money(s.cash)}. Fees paid so far ${money(s.costs_total)} (commission ${money(c.commission)}, currency ${money(c.fx)}, spread ${money(c.slippage)}). ASK tax building up this year ${money(s.tax_accrued)}.`;
  }

  function signal(sig) {
    const r = D.rules;
    const next = new Date(D.as_of + "T12:00:00Z"); next.setUTCMonth(next.getUTCMonth() + 1, 1);
    const held = (D.strategy.holdings[0] || {}).ticker || ((D.strategy.pending.find((o) => o.side > 0) || {}).ticker);
    const heldLev = held === r.above.ticker ? "2x" : held ? "1x" : null;
    const wants = sig.above ? "2x" : "1x";
    $("#signal").replaceChildren(el("span", { class: sig.above ? "up" : "down", text: sig.above ? "Nasdaq-100 above its average" : "Nasdaq-100 below its average" }));
    $("#signal").after(el("p", { class: "sub", text: !heldLev ? "" : heldLev === wants
      ? `Holding ${heldLev}, which matches today's reading.`
      : `Holding ${heldLev} until the next check. If the index is still ${sig.above ? "above" : "below"} its average then, it switches to ${wants}.` }));
    $("#signal-table").replaceChildren(el("tbody", {}, [
      ["Nasdaq-100 close", `${sig.close.toLocaleString("en-US")} on ${fmtDate(sig.date)}`],
      [`${r.sma_days}-day average`, sig.sma.toLocaleString("en-US")],
      ["Distance", pct(sig.pct_vs_sma)],
      ["Above the average", `${r.above.name}, ${r.above.ter_pct}% a year`],
      ["Below the average", `${sig.above ? r.below[0].name : sig.hold.name}, plain 1x`],
      ["Next check", `First trading day of ${next.toLocaleDateString("en-GB", { month: "long", year: "numeric" })}`],
    ].map(([k, v]) => el("tr", {}, el("th", { scope: "row", text: k }), el("td", { text: v })))));
  }

  function log() {
    const rows = D.trades || [];
    $("#log").replaceChildren(
      el("thead", {}, el("tr", {}, el("th", { text: "Date" }), el("th", { text: "Trade" }), el("th", { class: "num", text: "Amount" }), el("th", { class: "num", text: "Fees" }), el("th", { class: "num hide-sm", text: "Price" }), el("th", { text: "Reason" }))),
      el("tbody", {}, rows.length ? rows.map((t) => el("tr", {},
        el("td", { text: fmtDate(t.date, { day: "numeric", month: "short" }) }),
        el("td", {}, el("b", { text: t.action === "BUY" ? "Buy " : t.action === "SELL" ? "Sell " : t.action + " " }), el("span", { class: "tick", text: t.ticker }), t.shares ? `, ${+t.shares} shares` : ""),
        el("td", { class: "num", text: t.value ? money(t.value) : "–" }), el("td", { class: "num", text: t.fee ? money(t.fee, 2) : "–" }),
        el("td", { class: "num hide-sm", text: t.price ? eur(t.price) : "–" }), el("td", { class: "out", text: t.reason }))) :
        [el("tr", {}, el("td", { colspan: 6, class: "empty", text: "No trades yet. The first order fills at the next market open." }))]));
  }

  function research() {
    $("#why").textContent = D.why || "";
    const R = D.research;
    if (!R || !R.rows) return;
    $("#research-intro").textContent = "Every rule tested, from 10,000 kr with Saxo's fees, currency costs and the 17% ASK tax. Yearly returns. Leveraged funds are simulated before they existed. The stock-picking rows only start in 2012, so they miss the 2000 and 2008 crashes.";
    const chosen = "Nasdaq-100 2x above 200-day average, 1x below, monthly";
    $("#research-table").replaceChildren(
      el("thead", {}, el("tr", {}, el("th", { text: "Rule" }), el("th", { class: "num", text: "1986–2026" }), el("th", { class: "num", text: "2000–2010" }),
        el("th", { class: "num", text: "2011–2026" }), el("th", { class: "num hide-sm", text: "Worst drop" }), el("th", { class: "num hide-sm", text: "Worst year" }))),
      el("tbody", {}, R.rows.map((r) => el("tr", { class: r.name === chosen ? "chosen" : "" },
        el("td", {}, r.name, r.name === chosen ? el("span", { class: "pill", text: "Chosen" }) : null),
        el("td", { class: "num", text: r.cagr_2000_2010_pct == null ? "–" : pct(r.cagr_pct) }),
        el("td", { class: "num", text: pct(r.cagr_2000_2010_pct) }), el("td", { class: "num", text: pct(r.cagr_2011_now_pct) }),
        el("td", { class: "num hide-sm", text: pct(r.max_drawdown_pct, 0) }), el("td", { class: "num hide-sm", text: pct(r.worst_year_pct, 0) })))));
  }
})();
