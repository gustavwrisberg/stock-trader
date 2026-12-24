"""Can a day trader beat buy-and-hold after costs? Backtest of simple intraday rules on two years of hourly bars.

    python research/daytrade.py      # needs Yahoo Finance (Actions -> Backtest -> daytrade)

Every position is opened and closed on the same day: nothing is held overnight. Two sessions, each with half of
10,000 kr: European stocks (Xetra, Paris, London, Zurich, Amsterdam, Milan, Madrid, Nordics) in the European day,
US-listed stocks in the US day. A normal Saxo account with cash kept in each currency, so no currency charge per
trade: commission 0.08% with a minimum (1 USD, 3 EUR, 3 GBP, 3 CHF, 25 SEK/NOK, 10 DKK) plus 0.03% spread and
slippage each way. Danish share tax: 27% of each year's net gain, losses carried forward. Long only (shares).

Rules (N = stocks per session):
  first-hour momentum   at the end of the first hour buy the N stocks up most since the open, sell at the close
  first-hour reversal   the same, but buy the N stocks down most
  gap reversal          at the open buy the N stocks that opened furthest below yesterday's close, sell at the close
  gap momentum          at the open buy the N stocks that opened furthest above yesterday's close
  opening-range break   after the first hour, buy when a stock trades above its first-hour high, sell at the close
  hourly rotation       every hour hold the N stocks that rose most in the last hour (the "trade all the time" rule)
  ... with market filter: only trade on days the session's market is up in the first hour

Yahoo keeps hourly bars for about two years, so this is a short test: one market regime, ~500 trading days.
Results: research/daytrade.json and research/daytrade.md.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "research"
sys.path.insert(0, str(ROOT))
from trader import markets  # noqa: E402

CAPITAL = 10_000.0
COMM = 0.0008
SLIP = 0.0003
MIN_FEE = {"USD": 1.0, "EUR": 3.0, "GBP": 3.0, "CHF": 3.0, "SEK": 25.0, "NOK": 25.0, "DKK": 10.0}
TAX = 0.27
SESSIONS = {"US": "America/New_York", "EU": "Europe/Berlin"}
MARKET = {"US": "SPY", "EU": "EXSA.DE"}  # iShares STOXX Europe 600 (Xetra) as the European market gauge


def pools():
    uni = json.loads((ROOT / "config/universe.json").read_text())["tickers"]
    us = [t for t, m in uni.items() if "." not in t and m.get("currency", "USD") == "USD"]
    eu = [t for t, m in uni.items() if markets.region(t, m) == "Europe" and "." in t]
    return {"US": us, "EU": eu}, {t: markets.currency(t, uni[t]) for t in uni}


def download(tickers):
    import yfinance as yf
    out = {}
    for i in range(0, len(tickers), 60):
        chunk = tickers[i:i + 60]
        df = yf.download(chunk, period="730d", interval="1h", auto_adjust=True, prepost=False,
                         progress=False, threads=True, group_by="column")
        for f in ("Open", "High", "Low", "Close"):
            x = df[f] if f in df.columns.get_level_values(0) else pd.DataFrame()
            if isinstance(x, pd.Series):
                x = x.to_frame(chunk[0])
            out.setdefault(f, []).append(x)
    return {f: pd.concat(v, axis=1) for f, v in out.items()}


def session_days(px, tz):
    """Split hourly bars into trading days in the session's own time zone: {date: frame of bars}."""
    idx = px["Close"].index
    idx = idx.tz_convert(tz) if idx.tz is not None else idx.tz_localize("UTC").tz_convert(tz)
    frames = {f: v.set_axis(idx) for f, v in px.items()}
    days = {}
    for d, rows in frames["Close"].groupby(idx.date):
        days[d] = {f: frames[f].loc[rows.index] for f in frames}
    return days


def fee(value_local, ccy):
    """Commission (with the exchange's minimum, converted to the quote unit, e.g. pence) plus spread, in the quote unit."""
    minimum = MIN_FEE.get(markets.major(ccy), 3.0) / markets.unit_scale(ccy)
    return max(value_local * COMM, minimum) + value_local * SLIP


ENTERS_AT_OPEN = ("gap reversal", "gap momentum")


def run_rule(days, tickers, ccy, fx, rule, n, filt, market, costs=True, budget=CAPITAL / 2, log=None, trade_from=None):
    """Returns a daily series of the session's value in kroner (no tax) and the number of round trips.
    log: a list that gets one dict per round trip. trade_from: earlier days only provide yesterday's close.
    An account that the fees have emptied stops trading (value is floored at zero)."""
    if filt and rule in ENTERS_AT_OPEN:
        raise ValueError("a first-hour market filter is not known yet at the open: that would be look-ahead")
    value, trips, out = budget, 0, {}
    prev_close = None
    for d in sorted(days):
        if trade_from is not None and d < trade_from:
            c0 = days[d]["Close"].reindex(columns=tickers)
            prev_close = c0.iloc[-1] if len(c0) else prev_close
            continue
        D = days[d]
        o, h, l, c = (D[f].reindex(columns=tickers) for f in ("Open", "High", "Low", "Close"))
        if len(c) < 4:
            prev_close = c.iloc[-1] if len(c) else prev_close
            out[d] = value
            continue
        rate = {t: fx(ccy[t], d) for t in tickers}
        day_open, first_close, day_close = o.iloc[0], c.iloc[0], c.iloc[-1]
        # data checks: a stock is skipped for the day if its bars look broken (pence/pound flips, a missing
        # first bar, or a move of more than 25% open-to-close or 15% overnight, which in big caps is almost
        # always a data error or news no rule could trade)
        ok = day_open.notna() & first_close.notna() & day_close.notna() & (day_open > 0)
        ok &= ((day_close / day_open - 1).abs() < 0.25) & ((first_close / day_open - 1).abs() < 0.15)
        if prev_close is not None:
            gap = day_open / prev_close.reindex(day_open.index) - 1
            ok &= gap.abs().fillna(0) < 0.15
        ok &= c.notna().sum() >= len(c) - 1
        bad = [t for t in tickers if not ok.get(t, False)]
        day_open, first_close, day_close = (x.drop(index=bad, errors="ignore") for x in (day_open, first_close, day_close))
        if filt and market in D["Close"]:
            m = D["Close"][market]
            mo = D["Open"][market].iloc[0]
            if not (m.iloc[0] > mo):
                prev_close = c.iloc[-1]
                out[d] = value
                continue
        picks = []  # (ticker, entry price, exit price)
        if rule == "first-hour momentum" or rule == "first-hour reversal":
            r = (first_close / day_open - 1).dropna()
            r = r.sort_values(ascending=(rule == "first-hour reversal"))
            picks = [(t, first_close[t], day_close[t]) for t in r.index[:n]]
        elif rule in ("gap reversal", "gap momentum") and prev_close is not None:
            g = (day_open / prev_close.reindex(day_open.index) - 1).dropna()
            g = g.sort_values(ascending=(rule == "gap reversal"))
            picks = [(t, day_open[t], day_close[t]) for t in g.index[:n]]
        elif rule == "opening-range break":
            r = (first_close / day_open - 1).dropna().sort_values(ascending=False)
            for t in r.index[: 3 * n]:
                hi = h[t].iloc[0]
                later = h[t].iloc[1:]
                if (later > hi).any() and len(picks) < n:
                    picks.append((t, hi, day_close[t]))
        elif rule == "hourly rotation":
            # every hour: hold the n biggest risers of the last hour; trades are the changes in the holding
            held, day_val = [], value
            for k in range(1, len(c) - 1):
                last = (c.iloc[k] / c.iloc[k - 1] - 1).dropna().sort_values(ascending=False)
                want = list(last.index[:n])
                for t in [t for t in want if t not in held] + [t for t in held if t not in want]:
                    if costs:
                        day_val -= fee(day_val / n / rate[t], ccy[t]) * rate[t]
                    trips += 0.5
                held = want
                ret = np.nanmean([c.iloc[k + 1][t] / c.iloc[k][t] - 1 for t in held]) if held else 0.0
                day_val *= 1 + (0 if math.isnan(ret) else ret)
            for t in held:
                if costs:
                    day_val -= fee(day_val / n / rate[t], ccy[t]) * rate[t]
                trips += 0.5
            value = day_val
            prev_close = c.iloc[-1]
            out[d] = value
            continue
        picks = [(t, e, x) for t, e, x in picks if e == e and x == x and e > 0]
        if value <= 0:
            picks = []
        if picks:
            per = value / len(picks)
            new = 0.0
            for t, e, x in picks:
                local = per / rate[t]
                gross = local * (x / e)
                f = (fee(local, ccy[t]) + fee(gross, ccy[t])) if costs else 0.0
                gross -= f
                new += gross * rate[t]
                trips += 1
                if log is not None:
                    log.append({"date": str(d), "ticker": t, "currency": ccy[t], "entry": float(e), "exit": float(x),
                                "invested_dkk": round(per, 2), "result_dkk": round(gross * rate[t] - per, 2),
                                "fee_dkk": round(f * rate[t], 2), "return_pct": round((x / e - 1) * 100, 2)})
            value = max(new, 0.0)
        prev_close = c.iloc[-1]
        out[d] = value
    return pd.Series(out), trips


def after_tax(v: pd.Series):
    v = v.copy()
    idx = pd.to_datetime(v.index)
    v.index = idx
    out, carry, base = [], 0.0, float(v.iloc[0])
    adj = 0.0
    for i, (d, x) in enumerate(v.items()):
        if i > 0 and d.year != idx[i - 1].year:
            gain = out[-1] - base
            taxable = gain - carry
            t = max(0.0, taxable) * TAX
            carry = max(0.0, -taxable)
            adj += t
            base = out[-1] - t
        out.append(x - adj)
    return pd.Series(out, index=idx)


def summarize(name, v, trips, costs_on=True):
    v = after_tax(v) if costs_on else v
    v.index = pd.to_datetime(v.index)
    yrs = max((v.index[-1] - v.index[0]).days / 365.25, 0.1)
    v = v.clip(lower=0.0)
    if v.iloc[-1] <= 0:
        return {"name": name, "cagr_pct": -100.0, "total_pct": -100.0, "max_drawdown_pct": -100.0,
                "trips_per_day": round(trips / max(1, len(v)), 2), "from": str(v.index[0].date()), "to": str(v.index[-1].date())}
    dd = float((v / v.cummax() - 1).min()) * 100
    return {"name": name, "cagr_pct": round(((v.iloc[-1] / v.iloc[0]) ** (1 / yrs) - 1) * 100, 1),
            "total_pct": round((v.iloc[-1] / v.iloc[0] - 1) * 100, 1), "max_drawdown_pct": round(dd, 1),
            "trips_per_day": round(trips / max(1, len(v)), 2), "from": str(v.index[0].date()), "to": str(v.index[-1].date())}


def main():
    pool, ccy = pools()
    fx_syms = markets.fx_symbols({ccy[t] for p in pool.values() for t in p} | {"USD"})
    import yfinance as yf
    fxd = yf.download(fx_syms, period="3y", interval="1d", auto_adjust=True, progress=False)["Close"]
    fxd.index = pd.to_datetime(fxd.index).tz_localize(None).normalize()
    rates = {c: s.ffill() for c, s in markets.dkk_rates(fxd).items()}

    def fx(c, d):
        if c == "DKK":
            return 1.0
        s = rates[markets.major(c)]
        return float(s.asof(pd.Timestamp(d))) * markets.unit_scale(c)

    rows = []
    sess_data = {}
    for sess, tickers in pool.items():
        px = download(tickers + [MARKET[sess]])
        sess_data[sess] = (session_days(px, SESSIONS[sess]), [t for t in tickers if t in px["Close"]])
        print(f"{sess}: {len(sess_data[sess][1])} stocks, {len(sess_data[sess][0])} days")
        ccy.setdefault(MARKET[sess], "USD" if sess == "US" else "EUR")

    rules = ["first-hour momentum", "first-hour reversal", "gap reversal", "gap momentum", "opening-range break",
             "hourly rotation"]
    for rule in rules:
        for n in (1, 2):
            for filt in ((False,) if rule == "hourly rotation" or rule in ENTERS_AT_OPEN else (False, True)):
                for capital in (10_000.0, 100_000.0):
                    for costs in (True, False):
                        if not costs and capital > CAPITAL:
                            continue  # without costs the account size doesn't matter
                        parts, trips, sess_rows = [], 0, {}
                        for sess, (days, tickers) in sess_data.items():
                            v, k = run_rule(days, tickers, ccy, fx, rule, n, filt, MARKET[sess], costs, capital / 2)
                            parts.append(v)
                            trips += k
                            sess_rows[sess] = summarize(sess, v, k, costs)["cagr_pct"]
                        both = pd.concat(parts, axis=1).sort_index().ffill().dropna().sum(axis=1)
                        name = (f"{rule}, {n} per session" + (", market filter" if filt else "")
                                + (", NO COSTS" if not costs else f", {capital:,.0f} kr"))
                        rows.append({**summarize(name, both, trips, costs), "rule": rule, "n": n, "filter": filt,
                                     "costs": costs, "capital": capital, "us_cagr_pct": sess_rows["US"], "eu_cagr_pct": sess_rows["EU"]})
                        print(f"  {name:<62} {rows[-1]['cagr_pct']:>7}%/yr  US {sess_rows['US']}  EU {sess_rows['EU']}  dd {rows[-1]['max_drawdown_pct']}%")
    # buy and hold yardstick over the same days: half in each market gauge
    parts = []
    for sess, (days, _t) in sess_data.items():
        m = MARKET[sess]
        closes = {d: D["Close"][m].iloc[-1] for d, D in days.items() if m in D["Close"] and len(D["Close"])}
        s = pd.Series(closes).sort_index().dropna()
        parts.append(s / s.iloc[0] * CAPITAL / 2 * pd.Series([fx(ccy[m], d) for d in s.index], index=s.index) / fx(ccy[m], s.index[0]))
    hold = pd.concat(parts, axis=1).sort_index().ffill().dropna().sum(axis=1)
    rows.append({**summarize("Buy and hold: half S&P 500, half STOXX Europe 600 (not day trading)", hold, 0, True),
                 "rule": "hold", "n": 0, "filter": False, "costs": True})
    rows.sort(key=lambda r: -r["cagr_pct"])
    (OUT / "daytrade.json").write_text(json.dumps(rows, indent=1))
    md = ["# Day trading backtest", "",
          "Two years of hourly bars, 10,000 kr split between a European and a US session, normal Saxo account (no "
          "currency charge per trade), commission with minimums, 0.03% spread each way, 27% Danish share tax on yearly "
          "net gains. Nothing held overnight. Paper research, not investment advice.", "",
          "| Rule | Per year | US session | EU session | Worst drop | Round trips a day |", "|---|---|---|---|---|---|"]
    md += [f"| {r['name']} | {r['cagr_pct']}% | {r.get('us_cagr_pct', '')} | {r.get('eu_cagr_pct', '')} | {r['max_drawdown_pct']}% | {r['trips_per_day']} |" for r in rows]
    (OUT / "daytrade.md").write_text("\n".join(md) + "\n")
    print("\n".join(md[:40]))


if __name__ == "__main__":
    main()
