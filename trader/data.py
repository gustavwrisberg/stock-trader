"""Market data: daily closes and annual statements (yfinance), plus an offline demo feed."""
from __future__ import annotations

import time
from typing import Any, Dict, List

import numpy as np
import pandas as pd


FIELDS = ("Open", "Close", "Adj Close", "Dividends", "Stock Splits")


def fetch_market(tickers: List[str], period: str = "2y", batch: int = 150) -> Dict[str, pd.DataFrame]:
    """Raw (split-adjusted, not dividend-adjusted) Open/Close for trading and valuation, Adj Close
    (total return) for momentum signals, plus dividends and splits so they can be booked explicitly.
    Downloads in batches (Yahoo throttles one huge request) and retries tickers that came back empty."""
    import time
    import yfinance as yf

    def one(chunk):
        df = yf.download(chunk, period=period, auto_adjust=False, actions=True, progress=False, threads=True)
        got = {}
        for f in FIELDS:
            x = df[f] if len(df) and f in df.columns.get_level_values(0) else pd.DataFrame(index=df.index, columns=chunk)
            if isinstance(x, pd.Series):
                x = x.to_frame(name=chunk[0])
            x = x.reindex(columns=chunk)
            x.index = pd.to_datetime(x.index).tz_localize(None).normalize()
            got[f] = x
        return got

    parts = [one(tickers[i:i + batch]) for i in range(0, len(tickers), batch)]
    out = {f: pd.concat([p[f] for p in parts], axis=1).sort_index() for f in FIELDS}
    empty = [t for t in tickers if out["Close"][t].dropna().empty]
    if empty:
        time.sleep(5)
        retry = one(empty)
        for f in FIELDS:
            out[f] = out[f].drop(columns=empty).join(retry[f], how="outer").sort_index()
        still = [t for t in empty if out["Close"][t].dropna().empty]
        print(f"Retried {len(empty)} empty series; still empty: {', '.join(still) or 'none'}")
    out = {f: x.loc[:, ~x.columns.duplicated()] for f, x in out.items()}
    out["Dividends"] = out["Dividends"].fillna(0.0)
    out["Stock Splits"] = out["Stock Splits"].fillna(0.0)
    return out


def fetch_statements(ticker: str) -> Dict[str, Any]:
    import yfinance as yf

    for attempt in range(3):
        try:
            t = yf.Ticker(ticker)
            frames = {"income": t.income_stmt, "balance": t.balance_sheet, "cashflow": t.cashflow}
            try:
                info = t.info or {}
            except Exception:
                info = {}
            keep = {k: info.get(k) for k in ("marketCap", "enterpriseValue", "sharesOutstanding", "trailingPE",
                                         "priceToBook", "enterpriseToEbitda", "currentPrice", "regularMarketPrice",
                                         "currency", "financialCurrency", "longName", "sector", "industry")}
            return {"frames": frames, "info": keep}
        except Exception as exc:  # network hiccup / rate limit
            if attempt == 2:
                raise
            print(f"  retry {ticker}: {exc}")
            time.sleep(3 * (attempt + 1))
    return {"frames": {}, "info": {}}


# ── Offline demo feed (used with --demo; lets the pipeline and site run without network) ──

def demo_prices(tickers: List[str], days: int = 520, seed: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range(end=pd.Timestamp.today().normalize(), periods=days)
    out = {}
    for i, t in enumerate(tickers):
        drift = rng.normal(0.0004, 0.0005)
        vol = rng.uniform(0.010, 0.025)
        out[t] = 100 * np.exp(np.cumsum(rng.normal(drift, vol, days)))
        if t.endswith("=X"):  # FX rate in DKK, low volatility; EUR is pegged
            base = {"EUR": 7.46, "GBP": 8.6, "CHF": 8.0, "SEK": 0.68, "NOK": 0.62, "JPY": 0.043, "HKD": 0.83,
                    "SGD": 4.9, "ZAR": 0.36}.get(t[:3], 6.5)
            if t == "CNY=X":  # yuan per US dollar
                base = 7.1
            out[t] = base * np.exp(np.cumsum(rng.normal(0, 0.0003 if t.startswith("EUR") else 0.004, days)))
    return pd.DataFrame(out, index=idx)


def demo_market(tickers: List[str], days: int = 520, seed: int = 7) -> Dict[str, pd.DataFrame]:
    close = demo_prices(tickers, days, seed)
    rng = np.random.default_rng(seed + 1)
    opn = close.shift(1) * np.exp(rng.normal(0, 0.004, close.shape))
    opn.iloc[0] = close.iloc[0]
    divs = pd.DataFrame(0.0, index=close.index, columns=close.columns)
    for t in tickers:
        if not t.endswith("=X"):
            for d in close.index[60::63]:  # quarterly dividend ~0.4%
                divs.at[d, t] = round(float(close.at[d, t]) * 0.004, 4)
    return {"Open": opn, "Close": close, "Adj Close": close, "Dividends": divs,
            "Stock Splits": pd.DataFrame(0.0, index=close.index, columns=close.columns)}


def demo_statements(ticker: str, seed: int) -> Dict[str, Any]:
    rng = np.random.default_rng(seed)
    years = pd.to_datetime([f"{y}-12-31" for y in (2025, 2024, 2023, 2022)])
    rev0 = rng.uniform(20e9, 300e9)
    g = rng.uniform(-0.02, 0.25)
    rev = np.array([rev0 / (1 + g) ** i for i in range(4)])
    opm = rng.uniform(0.05, 0.45)
    ni = rev * opm * 0.78
    cfo = ni * rng.uniform(0.4, 1.4)
    ta = rev * rng.uniform(0.8, 2.0)

    def frame(rows):
        return pd.DataFrame({k: v for k, v in rows.items()}, index=years).T

    income = frame({
        "Total Revenue": rev, "Gross Profit": rev * min(opm + rng.uniform(0.1, 0.4), 0.9),
        "Operating Income": rev * opm, "EBIT": rev * opm, "EBITDA": rev * (opm + 0.05),
        "Net Income": ni, "Pretax Income": ni / 0.78, "Tax Provision": ni / 0.78 * 0.22,
        "Interest Expense": rev * rng.uniform(0.002, 0.03), "Diluted EPS": ni / 1e9,
        "Diluted Average Shares": np.array([1e9 * (1 - 0.01 * i) for i in range(4)]),
    })
    balance = frame({
        "Total Assets": ta, "Current Assets": ta * 0.4, "Current Liabilities": ta * rng.uniform(0.2, 0.35),
        "Stockholders Equity": ta * rng.uniform(0.3, 0.6), "Total Debt": ta * rng.uniform(0.05, 0.4),
        "Cash Cash Equivalents And Short Term Investments": ta * rng.uniform(0.03, 0.2),
        "Ordinary Shares Number": np.array([1e9] * 4),
    })
    cashflow = frame({"Operating Cash Flow": cfo, "Free Cash Flow": cfo * 0.7, "Capital Expenditure": -cfo * 0.3})
    return {"frames": {"income": income, "balance": balance, "cashflow": cashflow},
            "info": {"sharesOutstanding": 1e9, "currentPrice": 100.0, "trailingPE": float(100e9 / ni[0]),
                     "enterpriseToEbitda": float(100e9 / (rev[0] * (opm + 0.05))), "priceToBook": 4.0}}


# ── Cleaning Yahoo's price glitches ──────────────────────────────────────────

def clean_prices(close: pd.DataFrame, opn: pd.DataFrame | None, ccy: Dict[str, str], log=print):
    """Fix the two Yahoo errors that matter for a multi-currency universe, in place-safe copies:
    1. London and Johannesburg prices that jump between pence/cents and pounds/rand for a stretch (a 100x step) are put back in pence.
    2. Isolated bad prints (a close or open far from the surrounding prices, e.g. an open of 0) become gaps.
    A stock's own big moves survive: only prices more than 3x away from the 11-day median are touched,
    and opens more than 2x away from that day's surroundings."""
    close = close.copy()
    opn = opn.copy() if opn is not None else None
    fixed = {}
    for t in close.columns:
        s = close[t]
        if s.dropna().empty:
            continue
        n = 0
        if ccy.get(t) in ("GBp", "ZAc"):
            # a step of ~100x between two trading days is a units switch, not a price move:
            # count the switches and scale every stretch to the units of the latest price
            v = s.dropna()
            step = np.log10(v / v.shift(1))
            k = (-(step / 2).round()).where(step.abs() > 1.5, 0).fillna(0).cumsum()
            if (k != 0).any():
                factor = (100.0 ** (k - k.iloc[-1])).reindex(s.index).ffill().bfill()
                n += int((factor != 1).sum())
                s = s * factor
                if opn is not None and t in opn:
                    opn[t] = opn[t] * factor
        med = s.rolling(11, center=True, min_periods=3).median()
        bad = (s <= 0) | (s / med > 3) | (s / med < 1 / 3)
        if bad.any():
            n += int(bad.sum())
            s = s.mask(bad)
        close[t] = s
        if opn is not None and t in opn:
            ref = s.ffill().rolling(5, center=True, min_periods=1).median()
            o = opn[t]
            bad_o = (o <= 0) | (o / ref > 2) | (o / ref < 0.5)
            if bad_o.any():
                n += int(bad_o.sum())
                opn[t] = o.mask(bad_o)
        if n:
            fixed[t] = n
    if fixed:
        log("Cleaned price glitches (count per ticker): " + ", ".join(f"{k} {v}" for k, v in sorted(fixed.items())))
    return close, opn
