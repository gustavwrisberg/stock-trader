"""Check every ticker in config/universe.json against Yahoo Finance before the bot relies on it.

    python scripts/check_universe.py          # run it from GitHub: Actions -> Check universe

For each ticker: recent prices exist, the currency Yahoo reports matches the one the bot assumes from the
suffix (trader/markets.py), years of price history (the backtest starts in 2011), and whether annual
statements are available for the skill's score. Prints a table and exits non-zero if any ticker is broken.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from trader import markets  # noqa: E402


def main():
    import yfinance as yf

    uni = json.loads((ROOT / "config/universe.json").read_text())["tickers"]
    tickers = list(uni)
    hist = yf.download(tickers, period="max", auto_adjust=True, progress=False, threads=True)["Close"]
    rows, broken = [], []
    for t in tickers:
        s = hist[t].dropna() if t in hist else []
        want = markets.currency(t, uni[t])
        try:
            fi = yf.Ticker(t).fast_info
            got, last = fi.currency, fi.last_price
        except Exception as exc:  # noqa: BLE001
            got, last = f"error: {exc}"[:30], None
        try:
            inc = yf.Ticker(t).income_stmt
            stmts = 0 if inc is None else inc.shape[1]
        except Exception:  # noqa: BLE001
            stmts = 0
        years = round((s.index[-1] - s.index[0]).days / 365.25, 1) if len(s) else 0
        recent = bool(len(s)) and (hist.index[-1] - s.index[-1]).days <= 7
        ok = recent and got == want and stmts > 0
        if not ok:
            broken.append(t)
        rows.append((t, uni[t]["name"], want, got, last, years, stmts, "ok" if ok else "CHECK"))
    print(f"{'ticker':<10} {'name':<32} {'bot':<4} {'yahoo':<6} {'last':>10} {'years':>5} {'stmts':>5}  status")
    for t, n, w, g, last, y, st, status in rows:
        print(f"{t:<10} {n[:32]:<32} {w:<4} {str(g)[:6]:<6} {'-' if last is None else round(last, 2):>10} {y:>5} {st:>5}  {status}")
    print(f"\n{len(tickers)} tickers, {len(broken)} to check: {', '.join(broken) or 'none'}")
    short = [r[0] for r in rows if r[5] < 15]
    print(f"Less than 15 years of history (the backtest only holds them once they have a 12-month record): {', '.join(short) or 'none'}")
    sys.exit(1 if broken else 0)


if __name__ == "__main__":
    main()
