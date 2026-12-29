"""An always-on trader that may hold overnight: which short-term rule survives costs? Daily bars since 2011.

    python research/active_trader.py     # needs Yahoo Finance (Actions -> Backtest -> active_trader)

Long only, shares, 10,000 kr, a normal Saxo account with cash kept in each currency (no currency charge per
trade): commission 0.08% with each exchange's minimum (1 USD, 3 EUR/GBP/CHF, 25 SEK/NOK, 10 DKK) and 0.05%
spread each way. 27% Danish share tax on each year's net gain, losses carried forward. Signals are read at a
day's close and orders fill at the next open; take-profit and stop orders fill during the day at their price
(at the open if the price gapped through it; if both could have filled the same day, the stop is assumed first).

Rules:
  rsi2           Connors' short-term mean reversion: a stock above its 200-day average whose 2-day RSI drops
                 below 10 is bought; it is sold when it closes above its 5-day average, or after 10 days
  rsi2 bracket   the same entry, sold at +4% (take profit) or -6% (stop), or after 10 days
  breakout       a stock above its 200-day average that closes at its highest close in 20 days is bought; it is sold when
                 it closes below its lowest close of the previous 10 days (a trailing exit that lets winners run)
  breakout stop  the same with a -8% stop
At most K positions at a time; when more stocks qualify, rsi2 takes the most oversold and breakout the
strongest over 3 months.

The stock lists are today's, so every rule is flattered (today's winners are on them).
Results: research/active_trader.json and research/active_trader.md.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "research"
sys.path.insert(0, str(ROOT))
from trader import markets  # noqa: E402

CAPITAL = 10_000.0
COMM, SLIP, TAX = 0.0008, 0.0005, 0.27
MIN_FEE = {"USD": 1.0, "EUR": 3.0, "GBP": 3.0, "CHF": 3.0, "SEK": 25.0, "NOK": 25.0, "DKK": 10.0}


def ds(ts) -> str:
    """A bar's date, with the time when the bars are intraday."""
    return ts.strftime("%Y-%m-%d") if ts.hour == 0 and ts.minute == 0 else ts.strftime("%Y-%m-%d %H:%M")


def fee(local, ccy):
    return max(local * COMM, MIN_FEE.get(markets.major(ccy), 3.0) / markets.unit_scale(ccy)) + local * SLIP


def rsi(close: pd.DataFrame, n=2):
    d = close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def indicators(h, l, c):
    """Per-stock indicators on each stock's own trading days, put back on the common calendar as arrays."""
    cols = [t for t in c.columns if c[t].notna().sum() >= 260]
    keys = ("sma200", "sma5", "rsi2", "hi20", "lo10p", "mom63")
    out = {k: pd.DataFrame(index=c.index, columns=cols, dtype=float) for k in keys}
    for t in cols:
        cc = pd.to_numeric(c[t], errors="coerce").dropna()
        vals = {"sma200": cc.rolling(200).mean(), "sma5": cc.rolling(5).mean(), "rsi2": rsi(cc.to_frame()).iloc[:, 0],
                "hi20": cc.rolling(20).max(), "lo10p": cc.rolling(10).min().shift(1), "mom63": cc / cc.shift(63) - 1}
        for k in keys:
            out[k][t] = vals[k].reindex(c.index)
    return cols, {k: v.to_numpy() for k, v in out.items()}


def simulate(px, ccy, fx, rule, K, costs=True, capital=CAPITAL, log=None, start=None, closed_last=None, state=None,
             fill_after_close=None, ext_slip=0.0015):
    """Day by day: fills at the open, stops/take-profits during the day, signals at the close, then the value.
    Live use (daytrader.py): start = first trading day, closed_last = which stocks' markets have closed on the
    last (possibly unfinished) day, so close signals are only read where the day is over; state, if a dict, gets
    the open positions and orders at the end.
    fill_after_close(ticker, day) -> price or None: when given, an order from a day's close fills right away in
    the after-hours session at that price (paying ext_slip spread instead of the normal one) instead of waiting
    for the next open; None leaves it for the next open."""
    tick, I = indicators(px["High"], px["Low"], px["Close"])
    # float arrays: a stock whose download failed comes back as an all-empty column of type object
    O, H, L, C = (px[f][tick].apply(pd.to_numeric, errors="coerce").to_numpy(dtype=float) for f in ("Open", "High", "Low", "Close"))
    CF = px["Close"][tick].apply(pd.to_numeric, errors="coerce").ffill().to_numpy(dtype=float)
    dates = px["Close"].index
    R = np.array([[fx(ccy[t], d) for t in tick] for d in dates]) if True else None
    cash, pos, pending_buy, pending_sell = capital, {}, [], set()
    year_start, carry, vals, fees_paid, trips = capital, 0.0, [], 0.0, 0
    stop_pct = {"rsi2 bracket": 0.06, "breakout stop": 0.08}.get(rule)
    tp_pct = 0.04 if rule == "rsi2 bracket" else None
    is_rsi = rule.startswith("rsi2")

    def sell(j, price, i, why, extra=0.0):
        nonlocal cash, fees_paid, trips
        p = pos.pop(j)
        local = p["shares"] * price
        f = (fee(local, ccy[tick[j]]) + local * extra) if costs else 0.0
        cash += (local - f) * R[i, j]
        fees_paid += f * R[i, j]
        trips += 1
        if log is not None:
            log.append({"ticker": tick[j], "entry_date": ds(dates[p["i"]]), "exit_date": ds(dates[i]),
                        "entry": p["entry"], "exit": float(price), "return_pct": round((price / p["entry"] - 1) * 100, 2),
                        "why": why, "result_dkk": round((local - f) * R[i, j] - p["cost_dkk"], 2)})

    def buy_after_close(j, pr, i, eq):
        nonlocal cash, fees_paid
        budget = min(cash, eq / K)
        local = budget / R[i, j]
        f = (fee(local, ccy[tick[j]]) + local * ext_slip) if costs else 0.0
        if local - f <= 0:
            return
        cash -= budget
        fees_paid += f * R[i, j]
        pos[j] = {"shares": (local - f) / pr, "entry": float(pr), "i": i, "days": 0, "cost_dkk": budget,
                  "stop": pr * (1 - stop_pct) if stop_pct else None, "tp": pr * (1 + tp_pct) if tp_pct else None}

    first = 0 if start is None else int(np.searchsorted(dates, pd.Timestamp(start)))
    for i in range(len(dates)):
        if i < first:
            continue
        o, hi, lo, c = O[i], H[i], L[i], C[i]
        for j in list(pending_sell):
            if j in pos and o[j] == o[j]:
                sell(j, float(o[j]), i, "signal exit")
                pending_sell.discard(j)
        if pending_buy:
            eq = cash + sum(p["shares"] * CF[i - 1, j] * R[i, j] for j, p in pos.items())
            for j in pending_buy:
                pr = o[j]
                if j in pos or pr != pr or len(pos) >= K:
                    continue
                budget = min(cash, eq / K)
                local = budget / R[i, j]
                f = fee(local, ccy[tick[j]]) if costs else 0.0
                if local - f <= 0:
                    continue
                cash -= budget
                fees_paid += f * R[i, j]
                pos[j] = {"shares": (local - f) / pr, "entry": float(pr), "i": i, "days": 0, "cost_dkk": budget,
                          "stop": pr * (1 - stop_pct) if stop_pct else None, "tp": pr * (1 + tp_pct) if tp_pct else None}
            pending_buy = []
        for j in list(pos):
            p = pos[j]
            if lo[j] != lo[j]:
                continue
            if p["stop"] and o[j] <= p["stop"]:
                sell(j, float(o[j]), i, "stop (gap)")
            elif p["stop"] and lo[j] <= p["stop"]:
                sell(j, p["stop"], i, "stop")
            elif p["tp"] and o[j] >= p["tp"]:
                sell(j, float(o[j]), i, "take profit (gap)")
            elif p["tp"] and hi[j] >= p["tp"]:
                sell(j, p["tp"], i, "take profit")
        last_open = closed_last is not None and i == len(dates) - 1
        done = np.array([bool(closed_last.get(t, False)) for t in tick]) if last_open else np.ones(len(tick), bool)
        for j, p in pos.items():
            if c[j] != c[j] or not done[j]:
                continue
            p["days"] += 1
            if is_rsi and (p["days"] >= 10 or (rule == "rsi2" and c[j] > I["sma5"][i, j])):
                pending_sell.add(j)
            if not is_rsi and c[j] < I["lo10p"][i, j]:
                pending_sell.add(j)
        free = K - len(pos) + len(pending_sell)
        if free > 0:
            up = c > I["sma200"][i]
            if is_rsi:
                sig = up & (I["rsi2"][i] < 10)
                score = I["rsi2"][i]
            else:
                sig = up & (c >= I["hi20"][i])
                score = -I["mom63"][i]
            idx = [j for j in np.where(np.asarray(sig, dtype=bool) & done)[0] if j not in pos]
            pending_buy = sorted(idx, key=lambda j: score[j])[:free]
        if fill_after_close is not None:
            for j in list(pending_sell):
                pr = fill_after_close(tick[j], dates[i]) if j in pos else None
                if pr:
                    sell(j, float(pr), i, "signal exit, sold after the close", ext_slip)
                    pending_sell.discard(j)
            if pending_buy:
                eq = cash + sum(p["shares"] * CF[i, j] * R[i, j] for j, p in pos.items())
                still = []
                for j in pending_buy:
                    pr = fill_after_close(tick[j], dates[i]) if len(pos) < K else None
                    if pr:
                        buy_after_close(j, float(pr), i, eq)
                    else:
                        still.append(j)
                pending_buy = still
        value = cash + sum(p["shares"] * CF[i, j] * R[i, j] for j, p in pos.items())
        if vals and dates[i].year != dates[i - 1].year:
            taxable = vals[-1] - year_start - carry
            tax = max(0.0, taxable) * TAX
            carry = max(0.0, -taxable)
            cash -= tax
            value -= tax
            year_start = value
        vals.append(value)
    if state is not None:
        i = len(dates) - 1
        state.update({"cash": cash, "fees": fees_paid, "tax_year_start": year_start, "loss_carry": carry,
                      "positions": [{"ticker": tick[j], "shares": p["shares"], "entry": p["entry"],
                                     "since": ds(dates[p["i"]]), "price": float(CF[i, j]),
                                     "value_dkk": float(p["shares"] * CF[i, j] * R[i, j]), "stop": p["stop"], "tp": p["tp"],
                                     "currency": ccy[tick[j]]} for j, p in pos.items()],
                      "orders": [{"ticker": tick[j], "side": -1} for j in pending_sell] +
                                [{"ticker": tick[j], "side": 1} for j in pending_buy]})
    return pd.Series(vals[0:], index=dates[first:]), fees_paid, trips


def stats(name, v, fees_paid, trips):
    v = v[v.index >= v.index[0] + pd.Timedelta(days=300)]
    v = v / v.iloc[0] * CAPITAL
    yrs = (v.index[-1] - v.index[0]).days / 365.25

    def cagr(s):
        s = s.dropna()
        if len(s) < 2:
            return None
        y = (s.index[-1] - s.index[0]).days / 365.25
        return round(((s.iloc[-1] / s.iloc[0]) ** (1 / y) - 1) * 100, 1) if y > 0.5 and s.iloc[0] > 0 else None

    return {"name": name, "cagr_pct": cagr(v), "cagr_2012_2018_pct": cagr(v[v.index < "2019-01-01"]),
            "cagr_2019_now_pct": cagr(v[v.index >= "2019-01-01"]),
            "max_drawdown_pct": round(float((v / v.cummax() - 1).min()) * 100, 1),
            "trades_per_week": round(trips / yrs / 52, 2), "fees_pct_per_year": round(fees_paid / float(v.mean()) / yrs * 100, 2)}


def load(tickers):
    import yfinance as yf
    parts = {f: [] for f in ("Open", "High", "Low", "Close")}
    for i in range(0, len(tickers), 80):
        df = yf.download(tickers[i:i + 80], start="2011-01-01", auto_adjust=True, progress=False, threads=True)
        for f in parts:
            parts[f].append(df[f])
    px = {f: pd.concat(v, axis=1) for f, v in parts.items()}
    for f in px:
        px[f].index = pd.to_datetime(px[f].index).tz_localize(None).normalize()
        px[f] = px[f].loc[:, ~px[f].columns.duplicated()]
    # unit flips and bad prints: drop days where a stock jumps >40% and comes straight back
    c = px["Close"]
    jump = (c / c.shift(1) - 1).abs()
    back = (c.shift(-1) / c - 1).abs()
    bad = (jump > 0.4) & (back > 0.3)
    for f in px:
        px[f] = px[f].mask(bad)
    return px


def main():
    uni = json.loads((ROOT / "config/universe.json").read_text())["tickers"]
    ccy = {t: markets.currency(t, m) for t, m in uni.items()}
    us = [t for t, m in uni.items() if "." not in t and ccy[t] == "USD"]
    eu = [t for t, m in uni.items() if markets.region(t, m) == "Europe" and "." in t]
    import yfinance as yf
    fx_syms = markets.fx_symbols({ccy[t] for t in us + eu} | {"USD"})
    fxd = yf.download(fx_syms, start="2010-06-01", auto_adjust=True, progress=False)["Close"]
    fxd.index = pd.to_datetime(fxd.index).tz_localize(None).normalize()
    rates = {k: s.ffill() for k, s in markets.dkk_rates(fxd).items()}
    cache = {}

    def fx(cur, d):
        key = (cur, d)
        if key not in cache:
            cache[key] = 1.0 if cur == "DKK" else float(rates[markets.major(cur)].asof(d)) * markets.unit_scale(cur)
        return cache[key]

    data = {"US-listed": load(us), "US + Europe": load(us + eu)}
    rows = []
    for list_name, px in data.items():
        for rule in ("rsi2", "rsi2 bracket", "breakout", "breakout stop"):
            for K in (2, 4):
                for costs in (True, False):
                    v, f, k = simulate(px, ccy, fx, rule, K, costs)
                    name = f"{rule}, max {K} stocks, {list_name}" + ("" if costs else ", NO COSTS")
                    rows.append({**stats(name, v, f, k), "rule": rule, "K": K, "list": list_name, "costs": costs})
                    print(f"  {name:<52} {rows[-1]['cagr_pct']}%/yr  dd {rows[-1]['max_drawdown_pct']}%  "
                          f"{rows[-1]['trades_per_week']}/week  fees {rows[-1]['fees_pct_per_year']}%/yr")
    spy = yf.download("SPY", start="2011-01-01", auto_adjust=True, progress=False)["Close"].squeeze()
    spy.index = pd.to_datetime(spy.index).tz_localize(None).normalize()
    usd = rates["USD"].reindex(spy.index).ffill()
    rows.append({**stats("S&P 500 buy and hold (yardstick)", spy * usd, 0.0, 0), "rule": "hold", "K": 0, "list": "", "costs": True})
    rows.sort(key=lambda r: -(r["cagr_pct"] or -99))
    (OUT / "active_trader.json").write_text(json.dumps(rows, indent=1))
    md = ["# Always-on trader: short-term rules that may hold overnight", "",
          "Daily bars 2011-2026, 10,000 kr, normal Saxo account (no currency charge per trade), commission with "
          "minimums, 0.05% spread, 27% tax. Today's stock lists, so every rule is flattered. Paper research, not "
          "investment advice.", "",
          "| Rule | Per year | 2012-2018 | 2019-2026 | Worst drop | Trades a week | Fees a year |", "|---|---|---|---|---|---|---|"]
    md += [f"| {r['name']} | {r['cagr_pct']}% | {r['cagr_2012_2018_pct']}% | {r['cagr_2019_now_pct']}% | "
           f"{r['max_drawdown_pct']}% | {r['trades_per_week']} | {r['fees_pct_per_year']}% |" for r in rows]
    (OUT / "active_trader.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
