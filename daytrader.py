"""Paper day trader: runs every 30 minutes on weekdays (Actions -> Day trader) and writes
docs/data/dashboard_daytrade.json for docs/daytrade.html.

    python daytrader.py            # needs Yahoo Finance
    python daytrader.py --reset    # start over (the old state is archived in data/daytrade/archive/)

Rules (config/strategy.json -> daytrade): two sessions with half the money each, European stocks in the European
day and US-listed stocks in the US day. At the end of each session's first hour it buys the stock that rose most
since the open and sells it at the close. Nothing is held overnight. Costs as on a normal Saxo account with cash
kept in each currency: commission 0.08% with each exchange's minimum, 0.03% spread each way, no currency charge;
27% Danish share tax on each year's net gain.

A finished session day is booked from the day's hourly bars with the same code as the backtest
(research/daytrade.py), so a run that GitHub starts late books exactly what a punctual one would have. While a
session is open, the page shows what the rule holds right now.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
import daytrade as bt  # noqa: E402  research/daytrade.py
from trader import markets  # noqa: E402

STATE_DIR = ROOT / "data/daytrade"
SITE = ROOT / "docs/data/dashboard_daytrade.json"
CLOSE = {"US": (16, 0), "EU": (17, 35)}  # local close (Xetra 17:30; London 16:30 UK = 17:30 Berlin)
OPEN = {"US": (9, 30), "EU": (9, 0)}


def load(path, default):
    return json.loads(path.read_text()) if path.exists() else default


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1, ensure_ascii=False, default=str) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reset", action="store_true")
    args = ap.parse_args()
    cfg = json.loads((ROOT / "config/strategy.json").read_text())["daytrade"]
    uni = json.loads((ROOT / "config/universe.json").read_text())["tickers"]
    rule, n = cfg["rule"], cfg["per_session"]
    now = dt.datetime.now(dt.timezone.utc)

    state_path = STATE_DIR / "state.json"
    if args.reset and state_path.exists():
        arch = STATE_DIR / "archive" / now.strftime("%Y%m%d-%H%M")
        arch.mkdir(parents=True, exist_ok=True)
        for f in STATE_DIR.glob("*.*"):
            shutil.move(str(f), arch / f.name)
    half = cfg["capital"] / 2
    st = load(state_path, None) or {
        "started": now.date().isoformat(), "year": now.year, "year_start_value": cfg["capital"], "loss_carry": 0.0,
        "tax_paid": 0.0, "fees": 0.0, "sessions": {s: {"value": half, "nofee": half, "done": None} for s in CLOSE}}

    pool, ccy = bt.pools()
    import yfinance as yf
    fx_syms = markets.fx_symbols({ccy[t] for p in pool.values() for t in p} | {"USD"})
    fxd = yf.download(fx_syms, period="1mo", interval="1d", auto_adjust=True, progress=False)["Close"]
    fxd.index = pd.to_datetime(fxd.index).tz_localize(None).normalize()
    rates = {c: s.ffill() for c, s in markets.dkk_rates(fxd).items()}

    def fx(c, d):
        if c == "DKK":
            return 1.0
        return float(rates[markets.major(c)].asof(pd.Timestamp(d))) * markets.unit_scale(c)

    trades_path = STATE_DIR / "trades.csv"
    trades = pd.read_csv(trades_path) if trades_path.exists() else pd.DataFrame()
    new_trades, live, movers = [], {}, {}
    started = dt.date.fromisoformat(st["started"])
    for sess, tickers in pool.items():
        tz = ZoneInfo(bt.SESSIONS[sess])
        px = bt.download(tickers + [bt.MARKET[sess]])
        days = bt.session_days({f: v.loc[:, ~v.columns.duplicated()] for f, v in px.items()}, bt.SESSIONS[sess])
        have = [t for t in tickers if t in px["Close"]]
        local_now = now.astimezone(tz)
        closed_at = local_now.replace(hour=CLOSE[sess][0], minute=CLOSE[sess][1], second=0, microsecond=0)
        S = st["sessions"][sess]
        done = dt.date.fromisoformat(S["done"]) if S["done"] else started - dt.timedelta(days=1)
        todo = [d for d in sorted(days) if d > done and d >= started and
                (d < local_now.date() or (d == local_now.date() and local_now >= closed_at + dt.timedelta(minutes=20)))]
        for d in todo:
            # year-end tax on the whole account before the first day of a new year is booked
            if d.year > st["year"]:
                total = sum(x["value"] for x in st["sessions"].values())
                taxable = total - st["year_start_value"] - st["loss_carry"]
                tax = max(0.0, taxable) * bt.TAX
                st["loss_carry"] = max(0.0, -taxable)
                for x in st["sessions"].values():  # paid pro rata from both sessions' cash
                    x["value"] -= tax * x["value"] / total if total else 0
                st["tax_paid"] += tax
                st["year"], st["year_start_value"] = d.year, total - tax
            sub = {k: days[k] for k in sorted(days) if k <= d}
            log = []
            v, _ = bt.run_rule(sub, have, ccy, fx, rule, n, cfg.get("filter", False), bt.MARKET[sess], True,
                               S["value"], log=log, trade_from=d)
            v0, _ = bt.run_rule(sub, have, ccy, fx, rule, n, cfg.get("filter", False), bt.MARKET[sess], False,
                                S["nofee"], trade_from=d)
            S["value"], S["nofee"], S["done"] = float(v.iloc[-1]), float(v0.iloc[-1]), d.isoformat()
            for t in log:
                st["fees"] += t["fee_dkk"]
                new_trades.append({**t, "session": sess, "name": uni.get(t["ticker"], {}).get("name", t["ticker"])})
            print(f"{sess} {d}: {[(t['ticker'], t['return_pct']) for t in log]} -> {S['value']:,.0f} kr")
        # today: what the rule holds right now, and the biggest movers since the open
        today = local_now.date()
        if today in days and today >= started and today.isoformat() != S["done"]:
            D = days[today]
            o, c = D["Open"].reindex(columns=have), D["Close"].reindex(columns=have)
            # the bar that is still forming is left out: Yahoo stamps hourly bars by their start
            complete = [ts for ts in c.index if ts + pd.Timedelta(hours=1) <= local_now]
            if complete:
                first = c.loc[complete[0]]
                r = (first / o.iloc[0] - 1).dropna().sort_values(ascending=False)
                movers[sess] = [{"ticker": t, "name": uni.get(t, {}).get("name", t), "mom_pct": round(r[t] * 100, 2),
                                 "region": sess} for t in r.index[:5]]
                if rule == "first-hour momentum" and len(r):
                    t = r.index[0]
                    last = float(c.loc[complete[-1], t])
                    entry = float(first[t])
                    live[sess] = {"ticker": t, "name": uni.get(t, {}).get("name", t), "shares": None,
                                  "value": round(S["value"] * last / entry, 2), "pnl_pct": round((last / entry - 1) * 100, 2),
                                  "entry": entry, "last": last, "currency": ccy[t]}

    if new_trades:
        trades = pd.concat([trades, pd.DataFrame(new_trades)], ignore_index=True)
        trades.to_csv(trades_path, index=False)
    write(state_path, st)

    # equity: one row per date a session finished
    eq_path = STATE_DIR / "equity.csv"
    eq = pd.read_csv(eq_path, index_col="date") if eq_path.exists() else pd.DataFrame(columns=["value", "nofee"])
    last_done = max((x["done"] for x in st["sessions"].values() if x["done"]), default=None)
    total = sum(x["value"] for x in st["sessions"].values())
    nofee = sum(x["nofee"] for x in st["sessions"].values())
    if last_done:
        eq.loc[last_done] = [round(total, 2), round(nofee, 2)]
        eq.sort_index().to_csv(eq_path, index_label="date")
    elif eq.empty:
        eq.loc[st["started"]] = [total, nofee]

    # the S&P 500 index fund from the America page, same dates, for comparison
    main_eq = pd.read_csv(ROOT / "data/equity.csv", index_col="date") if (ROOT / "data/equity.csv").exists() else None
    equity = []
    for d, r in eq.sort_index().iterrows():
        sp = None
        if main_eq is not None and "index" in main_eq:
            s = main_eq["index"].dropna()
            s = s[s.index <= d]
            sp = float(s.iloc[-1]) if len(s) else None
        equity.append({"date": d, "value": r["value"], "sp500": sp, "nofee": r["nofee"]})

    vals = [e["value"] for e in equity]
    peak, worst = 0.0, 0.0
    for v in vals:
        peak = max(peak, v)
        worst = min(worst, v / peak - 1 if peak else 0)
    day_pct = (vals[-1] / vals[-2] - 1) * 100 if len(vals) > 1 else 0.0
    gain = total - st["year_start_value"]
    accrued = max(0.0, gain - st["loss_carry"]) * bt.TAX
    holdings = [{"ticker": h["ticker"], "name": f"{h['name']} ({'Europe' if s == 'EU' else 'US'} session)",
                 "shares": f"in at {h['entry']:.2f}", "value": h["value"], "pnl_pct": h["pnl_pct"]}
                for s, h in live.items()]
    recent = trades.tail(300).iloc[::-1] if not trades.empty else pd.DataFrame()
    log_rows = []
    for _, t in recent.iterrows():
        why = f"{'Europe' if t['session'] == 'EU' else 'US'} session: biggest riser in the first hour"
        log_rows.append({"date": t["date"], "ticker": t["ticker"], "action": "SELL", "shares": 0, "price": t["exit"],
                         "currency": t["currency"], "value": round(t["invested_dkk"] + t["result_dkk"], 2),
                         "fee": round(t["fee_dkk"] / 2, 2), "reason": f"Sold at the close: {t['return_pct']:+.2f}% on the day"})
        log_rows.append({"date": t["date"], "ticker": t["ticker"], "action": "BUY", "shares": 0, "price": t["entry"],
                         "currency": t["currency"], "value": t["invested_dkk"], "fee": round(t["fee_dkk"] / 2, 2), "reason": why})
    research = load(ROOT / "research/daytrade.json", None)
    table = None
    if research:
        by = {}
        for r in research:
            if r["rule"] == "hold":
                continue
            key = (r["rule"], r["n"], r["filter"])
            by.setdefault(key, {})["nofee" if not r["costs"] else int(r.get("capital", 10000))] = r
        rows = []
        for (rl, k, f), d in sorted(by.items(), key=lambda kv: -(kv[1].get("nofee", {}).get("cagr_pct", -999))):
            name = f"{rl}, {k} per session" + (", market filter" if f else "")
            cell = lambda x: "–" if x is None else f"{x:+.1f}%"  # noqa: E731
            rows.append({"cells": [name, cell(d.get("nofee", {}).get("cagr_pct")), cell(d.get(100000, {}).get("cagr_pct")),
                                   cell(d.get(10000, {}).get("cagr_pct")), cell(d.get(10000, {}).get("max_drawdown_pct"))],
                         "chosen": rl == rule and k == n and f == cfg.get("filter", False)})
        hold = next((r for r in research if r["rule"] == "hold"), None)
        table = {"intro": "Every rule tested on two years of hourly bars, yearly returns. The first column is the rule "
                          "with no fees at all: its raw edge. The others pay Saxo's commission with its minimum per "
                          "trade and the spread, and the 27% tax."
                          + (f" Holding the two markets without trading made {hold['cagr_pct']:+.1f}% a year." if hold else ""),
                 "headers": ["Rule", "No fees", "100,000 kr", "10,000 kr", "Worst drop at 10,000 kr"], "rows": rows}
    site = {
        "generated_at": now.isoformat(timespec="seconds").replace("+00:00", "Z"), "as_of": last_done or st["started"],
        "demo": False, "config": {"starting_cash": cfg["capital"]}, "rules": {k: v for k, v in cfg.items() if not k.startswith("_")},
        "why": cfg.get("_note"),
        "strategy": {"id": "daytrade", "label": cfg["label"], "cash": round(total, 2), "started": st["started"],
                     "stats": {"value": round(total, 2), "total_return_pct": round((total / cfg["capital"] - 1) * 100, 2),
                               "day_pct": round(day_pct, 2), "max_drawdown_pct": round(worst * 100, 1), "days": len(vals)},
                     "holdings": holdings, "pending": [],
                     "costs": {"commission": round(st["fees"], 2), "fx": 0.0, "slippage": 0.0},
                     "costs_total": round(st["fees"], 2), "tax_paid": round(st["tax_paid"], 2),
                     "tax_accrued": round(accrued, 2), "after_tax_value": round(total - accrued, 2), "nofee_value": round(nofee, 2)},
        "ranking": movers.get("US") or movers.get("EU") or [],
        "ranking_title": "Biggest risers in today's first hour",
        "ranking_label": "Since the open",
        "ranking_note": ("The rule buys the top stock of each session at the end of its first hour (10:00 Danish time "
                         "for Europe, 16:30 for the US) and sells it at that session's close. The list shows the "
                         + ("US" if movers.get("US") else "European") + " session."),
        "equity": equity, "trades": log_rows, "research_table": table,
    }
    write(SITE, site)
    print(f"Value {total:,.0f} kr (without fees {nofee:,.0f} kr), {len(new_trades)} new round trips, live: {list(live)}")


if __name__ == "__main__":
    main()
