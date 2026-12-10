"""Which rule would have made the most money? Backtest of high-risk candidates for the "Max return" page.

    python research/max_return.py      # needs Yahoo Finance access (run it via Actions -> Backtest)

Candidates (all with Saxo costs, whole-account ASK tax of 17% a year with losses carried forward, 10,000 kr):

A. Leveraged index rotation (the "leverage rotation strategy" from Gayed & Bilello, 2016, and the r/LETFs
   200-day rule): hold a daily-reset 2x Nasdaq-100 fund while the Nasdaq-100 closes above its 200-day
   average, cash below it. Tested on a synthetic 2x fund built from the index back to 1986, so the dot-com
   crash and 2008 are in the sample. Synthetic daily return = 2 x index return - borrowing at the T-bill
   rate - the fund's 0.60% fee. Checked against the real Amundi fund (LQQ) since 2007.
B. The same without the trend rule (buy and hold 2x), 3x versions for reference (no 3x fund is allowed on
   an aktiesparekonto), and the S&P 500 at 2x.
C. Concentrated stock momentum: the 1, 2 or 3 strongest stocks, rebalanced monthly, picked from the
   S&P 100 as it stood in 2011 (less survivorship bias than today's list).

Results go to research/max_return.json and research/max_return.md.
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
sys.path.insert(0, str(OUT))
from trader.costs import CostModel, ask_tax  # noqa: E402
from inflation import last_10y  # noqa: E402

CAPITAL = 10_000.0
TRADE_COST = 0.0008 + 0.0005  # commission 0.08% + spread on a market order
MIN_FEE_DKK = 3 * 7.46  # 3 EUR minimum on Euronext / Xetra
FX_FEE = 0.0025  # the fund trades in EUR, the account is in DKK


def yahoo(symbols, start):
    import yfinance as yf
    raw = yf.download(symbols, start=start, auto_adjust=True, progress=False, threads=False)
    c = raw["Close"]
    c.index = pd.to_datetime(c.index).tz_localize(None).normalize()
    return c


def leveraged(r: pd.Series, lev: float, cash_daily: pd.Series, ter: float) -> pd.Series:
    """Daily returns of a daily-reset leveraged fund: lev x index, minus borrowing for (lev-1) and the fee."""
    return lev * r - (lev - 1) * cash_daily - ter / 252


def rotation(idx: pd.Series, fund_r: pd.Series, sma_days=200, band=0.0, trend=True, monthly=False,
             below_r: pd.Series | None = None) -> tuple:
    """Run a hold-the-fund-above-the-average rule on daily data with costs and ASK tax.
    The signal is read at the close and acted on at the next close (one day of delay, no look-ahead).
    monthly: only look at the signal on the last trading day of each month.
    below_r: hold this (e.g. the 1x fund) below the average instead of cash.
    Returns (daily value in kr, number of switches)."""
    month_end = pd.Series(idx.index, index=idx.index).groupby([idx.index.year, idx.index.month]).transform("max") == idx.index
    sma = idx.rolling(sma_days).mean()
    above = idx > sma * (1 + band)
    below = idx < sma * (1 - band)
    value, invested, switches = CAPITAL, False, 0
    year_start, loss_carry, out = CAPITAL, 0.0, []
    want = False
    dates = idx.index
    for i, d in enumerate(dates):
        if i > 0 and invested:
            value *= 1 + float(fund_r.iloc[i])
        elif i > 0 and below_r is not None:
            value *= 1 + float(below_r.iloc[i])
        if i > 0 and d.year != dates[i - 1].year:
            tax, loss_carry = ask_tax(value - year_start, loss_carry, 0.17)
            value -= tax
            year_start = value
        # trade at this close on yesterday's signal
        if invested != want:
            fee = max(value * TRADE_COST, MIN_FEE_DKK) + value * FX_FEE
            value -= fee
            invested, switches = want, switches + 1
        out.append(value)
        if i >= sma_days - 1 and (not monthly or month_end.iloc[i]):
            if not trend:
                want = True
            elif above.iloc[i]:
                want = True
            elif below.iloc[i]:
                want = False
    return pd.Series(out, index=dates), switches


def summary(v: pd.Series, name: str, note: str = "", switches=None) -> dict:
    v = v.dropna()
    v = v[v.index >= v.index[0] + pd.Timedelta(days=300)]  # after the 200-day warm-up
    v = v / v.iloc[0] * CAPITAL
    yrs = (v.index[-1] - v.index[0]).days / 365.25
    r = v.pct_change().dropna()

    def cagr(s):
        s = s.dropna()
        if len(s) < 250:
            return None
        y = (s.index[-1] - s.index[0]).days / 365.25
        return round(((s.iloc[-1] / s.iloc[0]) ** (1 / y) - 1) * 100, 1)

    yearly = v.resample("YE").last().pct_change().dropna()
    return {
        "name": name, "note": note, "from": str(v.index[0].date()), "years": round(yrs, 1),
        "cagr_pct": cagr(v),
        "cagr_2000_now_pct": cagr(v[v.index >= "2000-01-01"]),
        "cagr_2011_now_pct": cagr(v[v.index >= "2011-01-01"]),
        "cagr_2000_2010_pct": cagr(v[(v.index >= "2000-01-01") & (v.index < "2011-01-01")]),
        "max_drawdown_pct": round(float((v / v.cummax() - 1).min()) * 100, 1),
        "worst_year_pct": round(float(yearly.min()) * 100, 1) if len(yearly) else None,
        "volatility_pct": round(float(r.std()) * math.sqrt(252) * 100, 1),
        "switches_per_year": round(switches / yrs, 1) if switches is not None else None,
        "end_value_kr": round(float(v.iloc[-1])),
        **last_10y(v),
    }


def main():
    rows, notes = [], []
    px = yahoo(["^NDX", "^GSPC", "^IRX", "EURUSD=X", "LQQ.PA", "L8I7.DE"], "1985-01-01")
    ndx, spx = px["^NDX"].dropna(), px["^GSPC"].dropna()
    days = ndx.index.intersection(spx.index)
    ndx, spx = ndx.reindex(days), spx.reindex(days)
    cash = (px["^IRX"].reindex(days).ffill().bfill() / 100 / 252)
    r_ndx, r_spx = ndx.pct_change().fillna(0), spx.pct_change().fillna(0)
    print(f"Nasdaq-100 from {days[0].date()} to {days[-1].date()}")

    # check the synthetic 2x against the real fund (in EUR, since the fund applies its leverage to euro returns)
    eur = px["EURUSD=X"].reindex(days).ffill()
    for real in ("LQQ.PA", "L8I7.DE"):
        s = px[real].dropna() if real in px else pd.Series(dtype=float)
        jump = s / s.shift(1)
        for d, j in jump[(jump < 0.2) | (jump > 5)].items():  # an unadjusted share split
            s[s.index < d] = s[s.index < d] * j
            notes.append(f"{real}: adjusted an unadjusted split of {1 / j:.0f}:1 on {d.date()}")
        if len(s) > 500:
            ndx_eur = (ndx / eur).dropna()
            syn = (1 + leveraged(ndx_eur.pct_change().fillna(0), 2, cash.reindex(ndx_eur.index).ffill(), 0.006)).cumprod()
            common = s.index.intersection(syn.index)
            a, b = s.reindex(common), syn.reindex(common)
            y = (common[-1] - common[0]).days / 365.25
            notes.append(f"{real}: real fund {((a.iloc[-1] / a.iloc[0]) ** (1 / y) - 1) * 100:.1f}%/yr vs synthetic "
                         f"{((b.iloc[-1] / b.iloc[0]) ** (1 / y) - 1) * 100:.1f}%/yr over {common[0].date()} to "
                         f"{common[-1].date()}; last price {a.iloc[-1]:.2f} EUR")
    print("\n".join(notes))

    for idx_name, idx, r, ter2 in (("Nasdaq-100", ndx, r_ndx, 0.006), ("S&P 500", spx, r_spx, 0.006)):
        one = leveraged(r, 1, cash, 0.002)
        two = leveraged(r, 2, cash, ter2)
        three = leveraged(r, 3, cash, 0.0095)
        if idx_name == "Nasdaq-100":
            v, k = rotation(idx, one, trend=False)
            rows.append(summary(v, "Nasdaq-100, buy and hold", "1x index fund, the plain benchmark", k))
            v, k = rotation(idx, two, trend=False)
            rows.append(summary(v, "Nasdaq-100 2x, buy and hold", "Amundi LQQ never sold", k))
            for band in (0.0, 0.02, 0.05):
                v, k = rotation(idx, two, band=band)
                lab = "Nasdaq-100 2x above 200-day average" + (f", {band:.0%} band" if band else "")
                rows.append(summary(v, lab, "cash below the average", k))
            v, k = rotation(idx, two, monthly=True)
            rows.append(summary(v, "Nasdaq-100 2x above 200-day average, checked monthly", "cash below the average", k))
            v, k = rotation(idx, two, band=0.02, below_r=one)
            rows.append(summary(v, "Nasdaq-100 2x above 200-day average, 1x below, 2% band",
                                "never in cash: steps down to the plain fund", k))
            v, k = rotation(idx, two, monthly=True, below_r=one)
            rows.append(summary(v, "Nasdaq-100 2x above 200-day average, 1x below, monthly", "never in cash", k))
            v, k = rotation(idx, one)
            rows.append(summary(v, "Nasdaq-100 1x above 200-day average", "cash below the average", k))
            v, k = rotation(idx, three)
            rows.append(summary(v, "Nasdaq-100 3x above 200-day average", "reference only: no 3x fund is allowed on an ASK", k))
            v, k = rotation(idx, three, trend=False)
            rows.append(summary(v, "Nasdaq-100 3x, buy and hold", "reference only (TQQQ-like)", k))
        else:
            v, k = rotation(idx, one, trend=False)
            rows.append(summary(v, "S&P 500, buy and hold", "the index fund the other pages hold", k))
            v, k = rotation(idx, two)
            rows.append(summary(v, "S&P 500 2x above 200-day average", "cash below the average", k))

    # C. concentrated stock momentum on the 2011 S&P 100 list (starts 2012)
    try:
        from backtest import simulate, stats  # noqa: E402
        from skill_backtest import load_usd  # noqa: E402
        cm = CostModel.from_config(json.loads((ROOT / "config/broker.json").read_text()))
        spec = json.loads((OUT / "universe_sp100_2011.json").read_text())
        close, opn, fx, have = load_usd([v["yahoo"] for v in spec["tickers"].values()])
        for n in (1, 2, 3):
            for look, lab in ((252, "12-1 month"), (126, "6-1 month")):
                v, cp, tr = simulate(close, opn, fx, have, cm, n=n, freq="M", lookback=look, skip=21, trend=True)
                s = stats(v, CAPITAL, cp, tr)
                vv = v[v.index >= v.index[look]]
                row = summary(vv, f"Top {n} stock{'s' if n > 1 else ''}, {lab} momentum, monthly",
                              "2011 S&P 100 list, trend filter")
                row["max_drawdown_pct"], row["costs_pct_per_year"] = s["max_drawdown_pct"], s["costs_pct_per_year"]
                rows.append(row)
    except Exception as exc:  # noqa: BLE001
        notes.append(f"Stock momentum part failed: {exc}")
        print(notes[-1])

    rows.sort(key=lambda r: -(r["cagr_2000_now_pct"] if r["cagr_2000_2010_pct"] is not None else -99))
    res = {"generated": pd.Timestamp.now().strftime("%Y-%m-%d"), "notes": notes, "rows": rows}
    (OUT / "max_return.json").write_text(json.dumps(res, indent=1))
    cols = ["name", "from", "cagr_pct", "cagr_2000_now_pct", "cagr_2000_2010_pct", "cagr_2011_now_pct",
            "max_drawdown_pct", "worst_year_pct", "switches_per_year", "value_of_80k_after_10y_real_kr"]
    md = ["# Max return candidates", "", "After Saxo costs and 17% ASK tax, from 10,000 kr. Synthetic leveraged funds "
          "before their launch. Paper research, not investment advice.", "", *[f"- {n}" for n in notes], "",
          "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    md += ["| " + " | ".join(str(r.get(c, "")) for c in cols) + " |" for r in rows]
    (OUT / "max_return.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
