"""Does trading more often make more money? Weekly vs monthly vs quarterly momentum, after costs and ASK tax.

    python research/trade_frequency.py     # needs Yahoo Finance (run via Actions -> Backtest -> trade_frequency)

Two stock lists: the S&P 100 as it stood in 2011 (little survivorship bias, tested from 2012) and today's
American list (flattering, because today's winners are on it). 10,000 kr, Saxo costs, whole shares, 17% ASK
tax, orders filled at the next open. Results: research/trade_frequency.json and .md.
"""
from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "research"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(OUT))
from trader import markets  # noqa: E402
from trader.costs import CostModel  # noqa: E402
from backtest import simulate, stats  # noqa: E402
from skill_backtest import load_usd  # noqa: E402

FREQ = {"W": "weekly", "M": "monthly", "Q": "quarterly"}
LOOKS = {(252, 21): "12-1 month", (126, 21): "6-1 month", (63, 5): "3 month"}


def main():
    cm = CostModel.from_config(json.loads((ROOT / "config/broker.json").read_text()))
    spec = json.loads((OUT / "universe_sp100_2011.json").read_text())
    uni = json.loads((ROOT / "config/universe.json").read_text())["tickers"]
    lists = {
        "2011 S&P 100": [v["yahoo"] for v in spec["tickers"].values()],
        "Today's American list": [t for t, m in uni.items() if markets.region(t, m) == "Americas"],
    }
    rows = []
    for list_name, tick in lists.items():
        close, opn, fx, have = load_usd(tick)
        print(f"{list_name}: {len(have)} stocks with prices")
        v, c, t = simulate(close, opn, fx, ["SPY"] if "SPY" in close else have[:1], cm, n=1, freq="Y", band=1,
                           lookback=253, skip=0, trend=False)
        for (n, mult), freq, (look, skip), trend in itertools.product(((4, 2), (4, 1), (2, 2), (1, 1)), FREQ,
                                                                      LOOKS, (False, True)):
            band = n * mult
            v, c, t = simulate(close, opn, fx, have, cm, n=n, freq=freq, band=band, lookback=look, skip=skip, trend=trend)
            s = stats(v, 10_000.0, c, t)
            rows.append({"list": list_name, "freq": FREQ[freq], "n": n, "band": band, "look": LOOKS[(look, skip)],
                         "trend": trend, "name": f"{n} stock{'s' if n > 1 else ''}, {FREQ[freq]}, keep top {band}, "
                         f"{LOOKS[(look, skip)]}{', trend filter' if trend else ''}", **s})
            print(f"  {rows[-1]['name']:<60} {s.get('cagr_pct')}%  costs {s.get('costs_pct_per_year')}%/yr")
    (OUT / "trade_frequency.json").write_text(json.dumps(rows, indent=1))
    md = ["# Trading more often: weekly vs monthly vs quarterly", "",
          "10,000 kr, Saxo costs, whole shares, 17% ASK tax, next-open fills. Paper research, not investment advice.", ""]
    for list_name in lists:
        sub = [r for r in rows if r["list"] == list_name]
        md += [f"## {list_name}", "", "Average yearly return by how often it trades (all variants):", ""]
        for f in FREQ.values():
            x = [r["cagr_pct"] for r in sub if r["freq"] == f and r.get("cagr_pct") is not None]
            cst = [r["costs_pct_per_year"] for r in sub if r["freq"] == f and r.get("costs_pct_per_year") is not None]
            md.append(f"- {f}: average {sum(x) / len(x):.1f}% a year, best {max(x):.1f}%, costs {sum(cst) / len(cst):.2f}% a year")
        md += ["", "| Rule | Per year | Worst drop | Costs %/yr |", "|---|---|---|---|"]
        for r in sorted(sub, key=lambda r: -(r.get("cagr_pct") or -99))[:25]:
            md.append(f"| {r['name']} | {r.get('cagr_pct')} | {r.get('max_drawdown_pct')} | {r.get('costs_pct_per_year')} |")
        md.append("")
    (OUT / "trade_frequency.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
