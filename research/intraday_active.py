"""A day trader that trades all day: the always-on rules from research/active_trader.py run on hourly bars.

    python research/intraday_active.py     # needs Yahoo Finance (Actions -> Backtest -> intraday_active)

The same simulation code as research/active_trader.py, but every "day" is one hour: a breakout is a 20-hour high
above the 200-hour average (about a month), the exit a 10-hour low; RSI-2 mean reversion buys after two weak
hours and sells on the bounce. Orders fill at the next hour's open, so the rule can trade every hour the market
is open and holds overnight when it wants to.

Two versions of the market day: regular hours only (15:30-22:00 Danish time, 0.05% spread), and with pre- and
after-market hours too (10:00-02:00 Danish time, 0.15% spread, since those hours are thinly traded). Yahoo keeps
hourly bars for about two years. US-listed stocks, 10,000 kr, normal Saxo account with dollars held (no
currency charge), commission 0.08% (at least 1 USD), 27% tax. Today's stock list flatters every rule.
Results: research/intraday_active.json and research/intraday_active.md.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "research"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(OUT))
import active_trader as at  # noqa: E402
from trader import markets  # noqa: E402


def hourly(tickers, prepost):
    import yfinance as yf
    parts = {f: [] for f in ("Open", "High", "Low", "Close")}
    for i in range(0, len(tickers), 40):
        df = yf.download(tickers[i:i + 40], period="730d", interval="1h", prepost=prepost, auto_adjust=True,
                         progress=False, threads=True)
        for f in parts:
            parts[f].append(df[f])
    px = {f: pd.concat(v, axis=1) for f, v in parts.items()}
    for f in px:
        idx = px[f].index
        idx = idx.tz_convert("America/New_York") if idx.tz is not None else idx.tz_localize("UTC").tz_convert("America/New_York")
        px[f].index = idx.tz_localize(None)
        px[f] = px[f].loc[:, ~px[f].columns.duplicated()].sort_index()
    c = px["Close"]
    bad = ((c / c.shift(1) - 1).abs() > 0.3) & ((c.shift(-1) / c - 1).abs() > 0.25)
    return {f: v.mask(bad) for f, v in px.items()}


def stats(name, v, fees, trips, bars_per_day):
    v = v.dropna()
    v = v.iloc[min(len(v) - 2, 220):]  # after the 200-bar warm-up
    v = v / v.iloc[0] * at.CAPITAL
    days = (v.index[-1] - v.index[0]).days
    yrs = max(days / 365.25, 0.1)
    return {"name": name, "cagr_pct": round(((v.iloc[-1] / v.iloc[0]) ** (1 / yrs) - 1) * 100, 1) if v.iloc[-1] > 0 else -100.0,
            "total_pct": round((v.iloc[-1] / v.iloc[0] - 1) * 100, 1),
            "max_drawdown_pct": round(float((v / v.cummax() - 1).min()) * 100, 1),
            "trades_per_day": round(trips / max(1, days * 252 / 365), 2),
            "fees_pct_per_year": round(fees / float(v.mean()) / yrs * 100, 1), "from": str(v.index[0].date())}


def main():
    uni = json.loads((ROOT / "config/universe.json").read_text())["tickers"]
    ccy = {t: markets.currency(t, m) for t, m in uni.items()}
    pool = [t for t in uni if "." not in t and ccy[t] == "USD"]
    import yfinance as yf
    usd = yf.download("DKK=X", period="3y", auto_adjust=True, progress=False)["Close"].squeeze()
    usd.index = pd.to_datetime(usd.index).tz_localize(None).normalize()
    usd = usd.ffill()
    cache = {}

    def fx(cur, d):
        k = d.date()
        if k not in cache:
            cache[k] = float(usd.asof(pd.Timestamp(k)))
        return cache[k]

    rows = []
    for label, prepost, slip, bars in (("regular hours", False, 0.0005, 7), ("pre- and after-market too", True, 0.0015, 16)):
        px = hourly(pool, prepost)
        print(f"{label}: {px['Close'].shape[1]} stocks, {len(px['Close'])} hourly bars")
        at.SLIP = slip
        for rule in ("breakout", "breakout stop", "rsi2", "rsi2 bracket"):
            for K in (2, 4):
                for costs in (True, False):
                    v, f, k = at.simulate(px, ccy, fx, rule, K, costs)
                    name = f"{rule} on hourly bars, max {K} stocks, {label}" + ("" if costs else ", NO COSTS")
                    rows.append({**stats(name, v, f, k, bars), "rule": rule, "K": K, "session": label, "costs": costs})
                    r = rows[-1]
                    print(f"  {name:<70} {r['cagr_pct']}%/yr  dd {r['max_drawdown_pct']}%  {r['trades_per_day']}/day  fees {r['fees_pct_per_year']}%/yr")
    # yardsticks over the same two years: the daily breakout rule and the S&P 500
    at.SLIP = 0.0005
    daily = at.load(pool)
    start = pd.Timestamp(rows[0]["from"]) if rows else None
    v, f, k = at.simulate(daily, ccy, fx, "breakout", 2, True, start=start)
    rows.append({**stats("Daily breakout, max 2 stocks (the rule before this one)", v, f, k, 1), "rule": "daily", "K": 2,
                 "session": "", "costs": True})
    spy = yf.download("SPY", period="3y", auto_adjust=True, progress=False)["Close"].squeeze().dropna()
    spy.index = pd.to_datetime(spy.index).tz_localize(None).normalize()
    if len(spy):
        spy = spy[spy.index >= start]
        rows.append({**stats("S&P 500 buy and hold", spy * usd.reindex(spy.index).ffill(), 0, 0, 1), "rule": "hold", "K": 0,
                     "session": "", "costs": True})
    rows.sort(key=lambda r: -r["cagr_pct"])
    (OUT / "intraday_active.json").write_text(json.dumps(rows, indent=1))
    md = ["# A day trader that trades all day: hourly bars", "",
          "Two years of hourly bars, US-listed stocks, 10,000 kr, commission 0.08% (at least 1 USD), 0.05% spread in "
          "regular hours and 0.15% in pre- and after-market hours, 27% tax. Today's stock list. Paper research, not "
          "investment advice.", "", "| Rule | Per year | Total | Worst drop | Trades a day | Fees a year |", "|---|---|---|---|---|---|"]
    md += [f"| {r['name']} | {r['cagr_pct']}% | {r['total_pct']}% | {r['max_drawdown_pct']}% | {r['trades_per_day']} | {r['fees_pct_per_year']}% |" for r in rows]
    (OUT / "intraday_active.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
