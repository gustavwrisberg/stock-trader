"""Paper active trader ("Day trader" page): checked every 30 minutes on weekdays (Actions -> Day trader); writes
docs/data/dashboard_daytrade.json for docs/daytrade.html.

    python daytrader.py            # needs Yahoo Finance
    python daytrader.py --reset    # start over today (the old state is archived in data/daytrade/archive/)

Rules (config/strategy.json -> daytrade, tested in research/active_trader.md): it may hold overnight and trades
whenever a signal fires. A US-listed stock that is above its 200-day average and closes at its highest close in
20 days is bought at the next open; it is sold at the next open after it closes below its lowest close of the
previous 10 days. At most 2 stocks at a time; when more qualify, the strongest over 3 months wins.
Costs as on a normal Saxo account with dollars held in the account: 0.08% commission (at least 1 USD) and 0.05%
spread each way, no currency charge; 27% Danish share tax on each year's net gain.

It trades whenever the market is open, extended hours included: an order from a day's close fills straight
away in the after-hours session (at the first 15-minute after-hours price after the close, paying a wider
0.15% spread) instead of waiting for the next morning. Those prices are saved in data/daytrade/fills.json,
because Yahoo only keeps 60 days of 15-minute bars.

Every run replays the rule from its start date over Yahoo's daily bars with the same code as the backtest
(research/active_trader.py), so a run GitHub starts late books exactly what a punctual one would have. Close
signals on the current day are only read after the US close.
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
import active_trader as at  # noqa: E402  research/active_trader.py
from trader import markets  # noqa: E402

STATE_DIR = ROOT / "data/daytrade"
SITE = ROOT / "docs/data/dashboard_daytrade.json"


def load(path, default):
    return json.loads(path.read_text()) if path.exists() else default


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1, ensure_ascii=False, default=float) + "\n")


def early_close(day: dt.date) -> bool:
    """US half days: 3 July, the day after Thanksgiving, 24 December (13:00 close)."""
    thanksgiving = max(d for d in (dt.date(day.year, 11, x) for x in range(22, 29)) if d.weekday() == 3)
    return (day.month, day.day) in ((7, 3), (12, 24)) or day == thanksgiving + dt.timedelta(days=1)


def dk(stamp: str) -> str:
    """'2026-12-28 10:30' New York time -> the same moment in Danish time; plain dates pass through."""
    if " " not in stamp:
        return stamp
    t = pd.Timestamp(stamp).tz_localize("America/New_York").tz_convert("Europe/Copenhagen")
    return t.strftime("%Y-%m-%d %H:%M")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reset", action="store_true")
    args = ap.parse_args()
    cfg = json.loads((ROOT / "config/strategy.json").read_text())["daytrade"]
    uni = json.loads((ROOT / "config/universe.json").read_text())["tickers"]
    now = dt.datetime.now(dt.timezone.utc)
    ny = now.astimezone(ZoneInfo("America/New_York"))

    state_path = STATE_DIR / "state.json"
    st = load(state_path, {})
    if args.reset or st.get("rule_tag") != cfg["rule_tag"]:
        if state_path.exists():  # a new rule starts a new paper account; the old one is kept
            arch = STATE_DIR / "archive" / now.strftime("%Y%m%d-%H%M")
            arch.mkdir(parents=True, exist_ok=True)
            for f in STATE_DIR.glob("*.*"):
                shutil.move(str(f), arch / f.name)
            print(f"Archived the old day-trader state to {arch.relative_to(ROOT)}")
        st = {"rule_tag": cfg["rule_tag"], "started": ny.date().isoformat()}

    ccy = {t: markets.currency(t, m) for t, m in uni.items()}
    pool = [t for t, m in uni.items() if "." not in t and ccy[t] == "USD"]
    import yfinance as yf
    hourly = cfg.get("bars") == "1h"
    unit = "hour" if hourly else "day"
    when = "at the next hour's open" if hourly else "straight after the close, in the after-hours session"
    # enough history before the start for the 200-bar average (and the 260 bars a stock needs to be ranked):
    # 420 calendar days of daily bars, or 80 calendar days of hourly ones (7 bars a trading day)
    start_dl = (dt.date.fromisoformat(st["started"]) - dt.timedelta(days=80 if hourly else 420)).isoformat()
    df = yf.download(pool, start=start_dl, interval="1h" if hourly else "1d", prepost=False, auto_adjust=True,
                     progress=False, threads=False)  # threads make yfinance's cache fail ("database is locked")
    px = {f: df[f].copy() for f in ("Open", "High", "Low", "Close")}
    for f in px:
        idx = pd.to_datetime(px[f].index)
        if hourly:  # New York clock time, without the zone, so the simulation's dates are the market's own
            idx = (idx.tz_convert("America/New_York") if idx.tz is not None else idx.tz_localize("UTC").tz_convert("America/New_York")).tz_localize(None)
        else:
            idx = idx.tz_localize(None).normalize() if idx.tz is not None else idx.normalize()
        px[f].index = idx
    usd = yf.download("DKK=X", start=start_dl, auto_adjust=True, progress=False)["Close"].squeeze()
    usd.index = pd.to_datetime(usd.index).tz_localize(None).normalize()
    usd = usd.ffill()

    def fx(cur, d):
        return float(usd.asof(d)) * markets.unit_scale(cur)

    last_bar = px["Close"].index[-1]
    last_day = last_bar.date()
    if hourly:  # Yahoo stamps an hourly bar with its start; a bar that is still forming gives no signals yet
        us_closed = last_bar + pd.Timedelta(hours=1) <= ny.replace(tzinfo=None) or last_day < ny.date()
    else:
        close_min = (13 if early_close(last_day) else 16) * 60 + 15
        us_closed = last_day < ny.date() or ny.hour * 60 + ny.minute >= close_min

    # after-hours prices: the first 15-minute bar after each day's close, kept once seen
    fills_path = STATE_DIR / "fills.json"
    fills = load(fills_path, {})
    ext = (pd.DataFrame() if hourly else
           yf.download(pool, period="60d", interval="15m", prepost=True, auto_adjust=True, progress=False, threads=True))
    ext_open = ext["Open"] if len(ext) else pd.DataFrame()
    if len(ext_open):
        idx = ext_open.index
        ext_open.index = (idx.tz_convert("America/New_York") if idx.tz is not None
                          else idx.tz_localize("UTC").tz_convert("America/New_York"))

    def fill_after_close(t, day):
        d = day.date()
        key = f"{t}|{d}"
        if key in fills:
            return fills[key]
        if not len(ext_open) or t not in ext_open:
            return None
        close_t = pd.Timestamp(dt.datetime.combine(d, dt.time(13 if early_close(d) else 16, 0)), tz="America/New_York")
        end_t = close_t.normalize() + pd.Timedelta(hours=20)
        s = ext_open[t][(ext_open.index >= close_t) & (ext_open.index < end_t)].dropna()
        if s.empty:
            return None
        fills[key] = round(float(s.iloc[0]), 4)
        return fills[key]
    log, state = [], {}
    v, fees, trips = at.simulate(px, ccy, fx, cfg["rule"], cfg["max_stocks"], True, cfg["capital"], log=log,
                                 start=st["started"], closed_last={t: us_closed for t in pool}, state=state,
                                 fill_after_close=None if hourly else fill_after_close,
                                 ext_slip=cfg.get("after_hours_spread_pct", 0.15) / 100)
    v0, _, _ = at.simulate(px, ccy, fx, cfg["rule"], cfg["max_stocks"], False, cfg["capital"],
                           start=st["started"], closed_last={t: us_closed for t in pool},
                           fill_after_close=None if hourly else fill_after_close)
    write(fills_path, fills)
    if v.empty:
        v = pd.Series([cfg["capital"]], index=[pd.Timestamp(st["started"])])
        v0 = v.copy()
    total, nofee = float(v.iloc[-1]), float(v0.iloc[-1])
    st.update({"last_run": now.isoformat(timespec="seconds"), "value": round(total, 2)})
    write(state_path, st)
    pd.DataFrame(log).to_csv(STATE_DIR / "trades.csv", index=False)
    pd.DataFrame({"value": v.round(2), "nofee": v0.reindex(v.index).round(2)}).to_csv(STATE_DIR / "equity.csv", index_label="date")

    # yardstick: the America page's S&P 500 fund on the same dates
    main_eq = pd.read_csv(ROOT / "data/equity.csv", index_col="date")["index"].dropna() if (ROOT / "data/equity.csv").exists() else None
    # one point per day on the chart (the day's last value), even with hourly bars
    vd = v.groupby(v.index.normalize()).last()
    v0d = v0.groupby(v0.index.normalize()).last()
    equity = []
    for d, x in vd.items():
        sp = None
        if main_eq is not None:
            s = main_eq[main_eq.index <= d.strftime("%Y-%m-%d")]
            sp = float(s.iloc[-1]) if len(s) else None
        equity.append({"date": d.strftime("%Y-%m-%d"), "value": round(float(x), 2), "sp500": sp,
                       "nofee": round(float(v0d.get(d, x)), 2)})

    peak, worst = 0.0, 0.0
    for x in v:
        peak = max(peak, x)
        worst = min(worst, x / peak - 1)
    day_pct = (vd.iloc[-1] / vd.iloc[-2] - 1) * 100 if len(vd) > 1 else 0.0
    gain = total - state.get("tax_year_start", cfg["capital"])
    accrued = max(0.0, gain - state.get("loss_carry", 0.0)) * at.TAX
    name = lambda t: uni.get(t, {}).get("name", t)  # noqa: E731
    holdings = [{"ticker": p["ticker"], "name": f"{name(p['ticker'])}, since {dk(p['since'])}", "shares": round(p["shares"], 2),
                 "value": round(p["value_dkk"], 2), "pnl_pct": round((p["price"] / p["entry"] - 1) * 100, 2)}
                for p in state.get("positions", [])]
    pending = [{"ticker": o["ticker"], "name": name(o["ticker"]), "side": o["side"],
                "budget_dkk": round(total / cfg["max_stocks"], 2) if o["side"] > 0 else None,
                "reason": (f"Closed at its highest close in 20 {unit}s, above its 200-{unit} average" if o["side"] > 0
                           else f"Closed below its lowest close of the previous 10 {unit}s")
                + f". Fills {when}"} for o in state.get("orders", [])]
    rows = []
    for t in reversed(log):
        rows.append({"date": dk(t["exit_date"]), "ticker": t["ticker"], "action": "SELL", "shares": 0, "price": t["exit"],
                     "currency": "USD", "value": None, "fee": None,
                     "reason": f"{t['why'].capitalize()}: {t['return_pct']:+.1f}% since {dk(t['entry_date'])}, {t['result_dkk']:+,.0f} kr"})
        rows.append({"date": dk(t["entry_date"]), "ticker": t["ticker"], "action": "BUY", "shares": 0, "price": t["entry"],
                     "currency": "USD", "value": None, "fee": None, "reason": f"20-{unit} high above the 200-{unit} average"})
    for p in state.get("positions", []):
        rows.insert(0, {"date": dk(p["since"]), "ticker": p["ticker"], "action": "BUY", "shares": round(p["shares"], 2),
                        "price": p["entry"], "currency": "USD", "value": None, "fee": None,
                        "reason": f"20-{unit} high above the 200-{unit} average (still held)"})
    rows.sort(key=lambda r: r["date"], reverse=True)

    # the stocks nearest a buy signal now: above the 200-day average, ranked by how close they are to a 20-day high
    c = px["Close"].ffill()
    sma200, hi20 = c.rolling(200).mean().iloc[-1], c.rolling(20).max().iloc[-1]
    near = ((c.iloc[-1] / hi20 - 1) * 100)[(c.iloc[-1] > sma200)].dropna().sort_values(ascending=False)
    ranking = [{"ticker": t, "name": name(t), "mom_pct": round(float(near[t]), 2), "region": "US"} for t in near.index[:5]]

    research = load(ROOT / "research/active_trader.json", None)
    table = None
    intra = load(ROOT / "research/intraday_active.json", None) if hourly else None
    if intra:
        nof = {r["name"].replace(", NO COSTS", ""): r for r in intra if not r["costs"]}
        cell = lambda x: "–" if x is None else f"{x:+.1f}%"  # noqa: E731
        trs = []
        for r in intra:
            if not r["costs"] or r["session"] not in ("regular hours", "pre- and after-market too", ""):
                continue
            trs.append({"cells": [r["name"], cell(r["cagr_pct"]), cell(nof.get(r["name"], {}).get("cagr_pct")),
                                  cell(r["max_drawdown_pct"]), f"{r['trades_per_day']:.1f}", f"{r['fees_pct_per_year']:.0f}%"],
                        "chosen": r["rule"] == cfg["rule"] and r["K"] == cfg["max_stocks"] and r["session"] == "regular hours"})
        table = {"intro": "Every rule tested on two years of hourly bars of US-listed stocks, yearly returns after Saxo's fees "
                          "and the 27% tax, with the same rule without fees beside it. On hourly bars every rule lost money "
                          "after fees: the minimum commission and the spread on several trades a week cost more than the "
                          "rules earn. The daily breakout rule made money over the same two years. Pre- and after-market "
                          "hours made every rule worse, even before fees. Today's stock list flatters every rule.",
                 "headers": ["Rule", "After fees", "No fees", "Worst drop", "Trades a day", "Fees a year"], "rows": trs}
    elif research:
        nof = {r["name"].replace(", NO COSTS", ""): r for r in research if not r["costs"]}
        cell = lambda x: "–" if x is None else f"{x:+.1f}%"  # noqa: E731
        trs = []
        for r in research:
            if not r["costs"] or r["list"] != "US-listed":
                continue
            trs.append({"cells": [r["name"].replace(", US-listed", ""), cell(r["cagr_pct"]), cell(nof.get(r["name"], {}).get("cagr_pct")),
                                  cell(r["cagr_2012_2018_pct"]), cell(r["cagr_2019_now_pct"]), cell(r["max_drawdown_pct"]),
                                  f"{r['trades_per_week']:.1f}"],
                        "chosen": r["rule"] == cfg["rule"] and r["K"] == cfg["max_stocks"]})
        hold = next((r for r in research if r["rule"] == "hold"), None)
        table = {"intro": "Every rule tested on US-listed stocks from 2012 to 2026, yearly returns after Saxo's fees and "
                          "the 27% tax, with the same rule without fees beside it. The more a rule trades, the more the "
                          "fees take: the mean-reversion rules trade 2-4 times a week and lose most of their edge."
                          + (f" Holding the S&P 500 made {hold['cagr_pct']:+.1f}% a year." if hold else "")
                          + " Today's stock list flatters every rule.",
                 "headers": ["Rule", "After fees", "No fees", "2012–2018", "2019–2026", "Worst drop", "Trades a week"],
                 "rows": trs}

    site = {
        "generated_at": now.isoformat(timespec="seconds").replace("+00:00", "Z"), "as_of": str(last_day), "demo": False,
        "config": {"starting_cash": cfg["capital"]}, "rules": {k: x for k, x in cfg.items() if not k.startswith("_")},
        "why": cfg.get("_note"),
        "strategy": {"id": "daytrade", "label": cfg["label"], "cash": round(state.get("cash", total), 2), "started": st["started"],
                     "stats": {"value": round(total, 2), "total_return_pct": round((total / cfg["capital"] - 1) * 100, 2),
                               "day_pct": round(day_pct, 2), "max_drawdown_pct": round(worst * 100, 1), "days": len(vd)},
                     "holdings": holdings, "pending": pending,
                     "costs": {"commission": round(fees, 2), "fx": 0.0, "slippage": 0.0}, "costs_total": round(fees, 2),
                     "tax_accrued": round(accrued, 2), "after_tax_value": round(total - accrued, 2), "nofee_value": round(nofee, 2)},
        "ranking": ranking, "ranking_title": "Closest to a buy signal", "ranking_label": f"Below 20-{unit} high",
        "ranking_note": (f"A stock is bought when it closes at its highest close in 20 {unit}s while above its "
                         f"200-{unit} average (0% in this list)"
                         + (", and sold after it closes below its lowest close of the previous 10 hours or falls 8% "
                            "below its buying price. It looks every hour of the US trading day (15:30-22:00 Danish "
                            "time) and trades at the next hour's open; the page is updated every 30 minutes."
                            if hourly else
                            ", and sold after it closes below its lowest close of the previous 10 days. Signals are read "
                            "at the US close and traded straight away in the after-hours session; the page is updated "
                            "every 30 minutes.")),
        "equity": equity, "trades": rows, "research_table": table,
    }
    write(SITE, site)
    print(f"Value {total:,.0f} kr (without fees {nofee:,.0f} kr), {trips} trades, holding "
          f"{[p['ticker'] for p in state.get('positions', [])]}, orders {[(o['ticker'], o['side']) for o in state.get('orders', [])]}")


if __name__ == "__main__":
    main()
