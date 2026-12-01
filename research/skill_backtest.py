"""Backtest of the stock-analysis skill's score, using only the annual reports filed at each date.

    python research/skill_backtest.py     # needs Yahoo Finance and SEC EDGAR (run it via Actions -> Backtest)

The question: does the skill's score add anything on top of momentum? So the live rules (4 stocks, quarterly,
keep while ranked in the top 8, 50% skill score + 50% momentum, skip companies scoring below 5 or vetoed by a
red-flag gate) are compared with momentum alone on exactly the same stocks.

How the score is rebuilt at each quarterly rebalance
- Statements: SEC EDGAR company facts (research/edgar.py). Only numbers filed on or before the rebalance day
  are used, as first reported. Four fiscal years, like the live bot gets from Yahoo.
- Metrics: the live code (trader/fundamentals.py); score: the skill's own score.py, unmodified.
- Valuation: market value at the rebalance day = today's market value scaled by the price change and the
  share-count change since (stock splits taken out), converted to the reporting currency at that day's rate.
- Manual red flags (config/flags.json) are left out: they were written with today's knowledge.

Limits
- Only companies listed in the US file with the SEC: the European listings are not covered. Foreign companies
  (TSM, BABA, SONY...) filed machine-readable 20-F reports only from about 2018, so before that they have no
  score and the skill strategy cannot pick them; the fair control ("momentum, same scored stocks") has the same
  restriction.
- The universe is today's companies (survivorship bias), and that bias works AGAINST the skill: the stock list
  only holds companies that turned out well, including ones that were unprofitable or expensive for years
  (Tesla, Nvidia...). Momentum rode those; the skill's quality and valuation screens avoided them. The companies
  the skill would have saved you from -- the ones that went bust or shrank -- are not in the list. So this test
  understates what the skill's filter is worth, and the gap to momentum should be read as an upper bound.
- Valuation for some US-listed Asian companies (ADRs) is anchored on Yahoo's market value, which is wrong for a
  few (SMFG, Baidu); the "without valuation" variant shows the result does not hinge on that.
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
import edgar  # noqa: E402
from backtest import load, simulate, stats  # noqa: E402
from trader import fundamentals  # noqa: E402
from trader.costs import CostModel  # noqa: E402
from trader.fundamentals import FINANCIAL_SECTORS, compute_metrics  # noqa: E402
from trader.scoring import score_company  # noqa: E402

fundamentals.SOURCE = "SEC EDGAR XBRL, as filed at the time"
OUT = ROOT / "research"
SCORE_CACHE = OUT / ".cache" / "skill_scores.json"
N, BAND, LOOKBACK, SKIP = 4, 8, 252, 21


def _m(v, period, note):
    if v is None or v != v or abs(v) == float("inf"):
        return None
    return {"value": round(float(v), 2), "source": fundamentals.SOURCE, "period": period, "note": note}


class Valuer:
    """Market value of a company on a past day, in its reporting currency."""

    def __init__(self, co: edgar.Company, raw_close: pd.Series, mcap_now_usd, fx_usd_to_rep: pd.Series):
        self.co, self.px, self.fx = co, raw_close.dropna(), fx_usd_to_rep
        self.shares = co.shares_series()
        self.factors = dict(edgar.split_factors(self.shares))
        self.k = None
        if mcap_now_usd and self.shares and len(self.px):
            s_now = self.shares[-1][1] * self.factors[self.shares[-1][0]]
            self.k = mcap_now_usd / (float(self.px.iloc[-1]) * s_now)  # ADR ratio etc.; 1.0 for US shares

    def debug(self, day: pd.Timestamp) -> dict:
        known = [(fl, v) for fl, v in self.shares if fl <= day.strftime("%Y-%m-%d")]
        p = self.px[self.px.index <= day]
        fx = self.fx[self.fx.index <= day].dropna() if self.fx is not None else None
        return {"k": self.k, "price": float(p.iloc[-1]) if len(p) else None,
                "shares": known[-1][1] if known else None, "split_factor": self.factors.get(known[-1][0]) if known else None,
                "fx": float(fx.iloc[-1]) if fx is not None and len(fx) else None, "mcap_rep": self.mcap(day)}

    def mcap(self, day: pd.Timestamp):
        if self.k is None:
            return None
        known = [(fl, v) for fl, v in self.shares if fl <= day.strftime("%Y-%m-%d")]
        p = self.px[self.px.index <= day]
        if not known or not len(p):
            return None
        fl, s = known[-1]
        usd = self.k * float(p.iloc[-1]) * s * self.factors[fl]
        if self.co.currency == "USD":
            return usd
        fx = self.fx[self.fx.index <= day].dropna() if self.fx is not None else None
        return usd * float(fx.iloc[-1]) if fx is not None and len(fx) else None


def valuation(frames, sector, mcap, period):
    out = {}
    if not mcap or not frames:
        return out
    f = frames["income"]

    def latest(label):
        if label not in f.index:
            return None
        v = f.loc[label].iloc[0]
        return None if v != v else float(v)

    ni, eq, ebitda = latest("Net Income Common Stockholders"), latest("Stockholders Equity"), latest("EBITDA")
    fcf, debt = latest("Free Cash Flow"), latest("Total Debt") or 0.0
    cash = latest("Cash Cash Equivalents And Short Term Investments") or 0.0
    cand = [("pe_x", mcap / ni if ni and ni > 0 else None, "market value / net income (last annual report)")]
    if sector in FINANCIAL_SECTORS:
        cand.append(("pb_x", mcap / eq if eq and eq > 0 else None, "market value / book equity"))
    else:
        cand.append(("fcf_yield_pct", fcf / mcap * 100 if fcf is not None else None, "free cash flow / market value"))
        cand.append(("ev_ebitda_x", (mcap + debt - cash) / ebitda if ebitda and ebitda > 0 else None, "EV / EBITDA"))
    for key, v, note in cand:
        m = _m(v, period, note)
        if m:
            out[key] = m
    return out


def load_usd(tickers):
    """Total-return prices for US-listed stocks plus SPY, and USD/DKK. A stock that stopped trading keeps its
    last price (its holders are treated as cashed out at that price)."""
    import yfinance as yf
    from trader.data import clean_prices

    raw = yf.download(list(tickers) + ["SPY", "DKK=X"], start="2011-01-01", auto_adjust=True, progress=False, threads=True)
    close, opn = raw["Close"].copy(), raw["Open"].copy()
    # yfinance's threaded download sometimes drops a ticker ("database is locked"): retry those one by one
    for t in [t for t in tickers if t not in close.columns or close[t].notna().sum() < 300]:
        one = yf.download(t, start="2011-01-01", auto_adjust=True, progress=False, threads=False)
        if len(one):
            c, o = one["Close"], one["Open"]
            close[t] = (c.iloc[:, 0] if hasattr(c, "columns") else c).reindex(close.index)
            opn[t] = (o.iloc[:, 0] if hasattr(o, "columns") else o).reindex(opn.index)
    for df in (close, opn):
        df.index = pd.to_datetime(df.index).tz_localize(None).normalize()
    close, opn = clean_prices(close, opn, {**{t: "USD" for t in close.columns}, "DKK=X": "FX"})
    fx = close.pop("DKK=X").ffill()
    opn = opn.drop(columns=["DKK=X"])
    keep = close["SPY"].notna()
    have = [t for t in tickers if t in close.columns and close[t].notna().sum() > 300]
    return close[keep].ffill(), opn[keep], fx.reindex(close.index[keep]).ffill().bfill(), have


def main(universe_file: str = None, out_name: str = "skill_backtest"):
    """universe_file: a research/universe_*.json list to test instead of the live stock list."""
    import yfinance as yf

    cfg = json.loads((ROOT / "config/strategy.json").read_text())
    sk = cfg["skill_strategy"]
    cm = CostModel.from_config(json.loads((ROOT / "config/broker.json").read_text()))

    no_prices, excluded = [], {}
    if universe_file:
        spec = json.loads((OUT / universe_file).read_text())
        uni = {v["yahoo"]: {"name": v["name"], "sector": v["sector"], "was": k} for k, v in spec["tickers"].items()}
        excluded = dict(spec.get("excluded", {}))
        close, opn, fx, all_tickers = load_usd(list(uni))
        no_prices = [t for t in uni if t not in all_tickers]
        for t in no_prices:
            excluded[uni[t]["was"]] = f"{uni[t]['name']}: no price history on Yahoo any more"
    else:
        uni = json.loads((ROOT / "config/universe.json").read_text())["tickers"]
        close, opn, fx, all_tickers = load()
    us_listed = [t for t in all_tickers if "." not in t]
    companies, missing = {}, []
    for t in us_listed:
        co = edgar.Company.load(t, uni[t]["name"])
        if co is None or not co.first_filed:
            print(f"  {t}: {'no SEC ID found' if co is None else 'no annual figures in EDGAR'}")
            missing.append(t)
        else:
            companies[t] = co
    tickers = [t for t in all_tickers if t in companies and t in close.columns]
    print(f"EDGAR: {len(tickers)} of {len(all_tickers)} stocks covered; not on EDGAR: {missing}; no prices: {no_prices}")

    # split-adjusted prices without dividends reinvested, for market values; today's market value as anchor
    raw = yf.download(tickers, start="2011-01-01", auto_adjust=False, progress=False, threads=True)["Close"]
    raw.index = pd.to_datetime(raw.index).tz_localize(None).normalize()
    ccys = sorted({companies[t].currency for t in tickers} - {"USD"})
    fxr = yf.download([f"USD{c}=X" for c in ccys], start="2011-01-01", auto_adjust=False, progress=False)["Close"] if ccys else None
    if fxr is not None:
        fxr.index = pd.to_datetime(fxr.index).tz_localize(None).normalize()
    valuers, anchors = {}, {}
    for t in tickers:
        info = {}
        try:
            info = yf.Ticker(t).info or {}
        except Exception as exc:
            print(f"  {t}: no Yahoo info ({exc})")
        c = companies[t].currency
        fx_s = fxr[f"USD{c}=X"] if fxr is not None and c != "USD" and f"USD{c}=X" in fxr else None
        valuers[t] = Valuer(companies[t], raw[t], info.get("marketCap"), fx_s)
        anchors[t] = {"yahoo_pe": info.get("trailingPE"), "currency": c}

    # rebalance days, exactly as simulate() picks them: first day of each quarter after the warm-up
    days, last = [], None
    for i, d in enumerate(close.index):
        if i >= LOOKBACK and (d.year, (d.month - 1) // 3) != last:
            last = (d.year, (d.month - 1) // 3)
            days.append(d)

    cache = json.loads(SCORE_CACHE.read_text()) if SCORE_CACHE.exists() else {}
    cache_key = edgar.YEARS

    def score_one(job):
        t, d, with_val = job
        key = f"{cache_key}|{'v' if with_val else 'nv'}|{t}|{d.date()}"
        if key in cache:
            return key, cache[key]
        co = companies[t]
        as_of = d.strftime("%Y-%m-%d")
        frames = co.frames_as_of(as_of)
        if not frames:
            return key, None
        sector = uni[t]["sector"]
        comp = compute_metrics(frames, {}, sector)
        if with_val:
            comp["metrics"].update(valuation(frames, sector, valuers[t].mcap(d), comp["period"]))
        f = frames["income"]
        ni = f.loc["Net Income Common Stockholders"].iloc[0] if "Net Income Common Stockholders" in f.index else None
        r = score_company(t, uni[t]["name"], sector, as_of, comp, {}, sk.get("weight_preset", "default"))
        if r.get("error"):
            return key, {"error": r["error"]}
        return key, {"composite": r["composite"], "vetoed": r["vetoed"], "coverage": r["category_coverage"],
                     "period": r["period"], "filed": co.last_filed(as_of),
                     "gates": [g["id"] for g in r["gates"]], "n_metrics": len(r["metrics"]),
                     "pe": (comp["metrics"].get("pe_x") or {}).get("value"),
                     "ni": None if ni is None or ni != ni else float(ni)}

    jobs = [(t, d, v) for v in (True, False) for d in days for t in tickers]
    print(f"scoring {len(jobs)} company-quarters with the skill's score.py ...")
    with ThreadPoolExecutor(8) as ex:
        for key, r in ex.map(score_one, jobs):
            cache[key] = r
    SCORE_CACHE.parent.mkdir(parents=True, exist_ok=True)
    SCORE_CACHE.write_text(json.dumps(cache))
    scores = {d: {t: cache.get(f"{cache_key}|v|{t}|{d.date()}") for t in tickers} for d in days}
    scores_nv = {d: {t: cache.get(f"{cache_key}|nv|{t}|{d.date()}") for t in tickers} for d in days}

    def ok(r):
        return r is not None and r.get("composite") is not None

    def pct(values: dict):
        return pd.Series(values, dtype=float).rank(pct=True).to_dict() if values else {}

    def skill_rank(qw, mw, src=None):
        def fn(d, mom, px):
            sc = (src or scores).get(d, {})
            comp = {t: r["composite"] for t, r in sc.items() if ok(r)}
            q_pct, m_pct = pct(comp), pct(mom.to_dict())
            elig = {t: qw * q_pct[t] + mw * m_pct.get(t, 0) for t in comp
                    if t in m_pct and not sc[t]["vetoed"] and comp[t] >= sk["min_composite"]}
            return sorted(elig, key=elig.get, reverse=True)
        return fn

    def momentum_scored(d, mom, px):
        sc = scores.get(d, {})
        m = mom[[t for t in mom.index if ok(sc.get(t))]]
        return list(m.sort_values(ascending=False).index)

    def momentum_filtered(d, mom, px):
        """Momentum ranking, with the skill only as a safety filter: drop vetoed stocks and scores below the minimum."""
        sc = scores.get(d, {})
        m = mom[[t for t in mom.index if ok(sc.get(t)) and not sc[t]["vetoed"] and sc[t]["composite"] >= sk["min_composite"]]]
        return list(m.sort_values(ascending=False).index)

    runs = {
        "Skill score + momentum (the live rules)": dict(rank_fn=skill_rank(sk["quality_weight"], sk["momentum_weight"])),
        "Momentum only, same scored stocks (fair control)": dict(rank_fn=momentum_scored),
        "Momentum only, all covered stocks": dict(),
        "Skill score only (no momentum)": dict(rank_fn=skill_rank(1.0, 0.0)),
        "Momentum, skill used only as a filter (skip vetoed and scores below 5)": dict(rank_fn=momentum_filtered),
        "25% skill score + 75% momentum": dict(rank_fn=skill_rank(0.25, 0.75)),
        "Skill score without valuation + momentum": dict(rank_fn=skill_rank(sk["quality_weight"], sk["momentum_weight"], scores_nv)),
    }
    rows = []
    for capital in (10_000.0, 100_000.0):
        for name, kw in runs.items():
            v, c, t = simulate(close, opn, fx, tickers, cm, n=N, freq="Q", band=BAND, trend=False,
                               lookback=LOOKBACK, skip=SKIP, capital=capital, **kw)
            rows.append({"name": name, "capital": capital, **stats(v, capital, c, t)})
        etf_cm = CostModel(**{**cm.__dict__, "whole_shares": False})
        v, c, t = simulate(close, opn, fx, ["SPY"], etf_cm, n=1, freq="Y", band=1, lookback=LOOKBACK + 1, skip=0,
                           trend=False, capital=capital)
        rows.append({"name": "S&P 500 index fund, held", "capital": capital, **stats(v, capital, c, t)})
        v, c, t = simulate(close, opn, fx, tickers, cm, n=len(tickers), freq="Y", band=len(tickers),
                           lookback=LOOKBACK + 1, skip=0, trend=False, capital=capital)
        rows.append({"name": f"Same {len(tickers)} stocks, equal weight, held", "capital": capital, **stats(v, capital, c, t)})
        print(f"capital {capital:,.0f}: done")

    # how many stocks had a score at each rebalance, and how often the skill vetoed or cut one
    cover = []
    for d in days:
        sc = scores[d]
        cover.append({"date": str(d.date()), "scored": sum(ok(r) for r in sc.values()),
                      "eligible": sum(ok(r) and not r["vetoed"] and r["composite"] >= sk["min_composite"] for r in sc.values()),
                      "vetoed": sum(ok(r) and r["vetoed"] for r in sc.values())})
    last_d = days[-1]
    checks = []
    for t in tickers:
        r = scores[last_d].get(t) or {}
        checks.append({"ticker": t, "reports_in": anchors[t]["currency"], "first_filing": companies[t].first_filed,
                       "score_now": r.get("composite"), "score_no_valuation": (scores_nv[last_d].get(t) or {}).get("composite"),
                       "pe_backtest": r.get("pe"), "pe_yahoo": anchors[t]["yahoo_pe"], "net_income": r.get("ni"),
                       "period": r.get("period"), **valuers[t].debug(last_d)})
    # what each strategy would buy at the latest rebalance, to see the difference in practice
    mom_last = (close[tickers].shift(SKIP) / close[tickers].shift(LOOKBACK) - 1).loc[last_d].dropna()
    picks = {name: (kw.get("rank_fn") or (lambda d, m, px: list(m.sort_values(ascending=False).index)))(last_d, mom_last, None)[:8]
             for name, kw in runs.items()}

    out = {"generated": pd.Timestamp.utcnow().isoformat(), "period": [str(close.index[LOOKBACK].date()), str(close.index[-1].date())],
           "covered": tickers, "not_covered_us": missing, "not_covered_europe": [t for t in all_tickers if "." in t],
           "universe": universe_file or "config/universe.json", "excluded": excluded,
           "names": {t: uni[t]["name"] for t in tickers},
           "rules": {"holdings": N, "rebalance": "quarterly", "keep_while_rank_within": BAND, **sk},
           "notes": __doc__, "rows": rows, "coverage": cover, "checks": checks, "latest_top8": picks}
    (OUT / f"{out_name}.json").write_text(json.dumps(out, indent=1, default=str))
    df = pd.DataFrame(rows)
    md = ["# Skill score backtest (point-in-time, SEC EDGAR)", "", f"Stock list: {out['universe']}", "", __doc__.strip(), "",
          *(["## Left out (no price history)", ""] + [f"- {k}: {v}" for k, v in excluded.items()] + [""] if excluded else []),
          f"Period {out['period'][0]} to {out['period'][1]}. {len(tickers)} stocks covered.", ""]
    for capital in (10_000.0, 100_000.0):
        md += [f"## {capital:,.0f} kr", "", df[df.capital == capital][["name", "cagr_pct", "cagr_2012_2018_pct", "cagr_2019_now_pct",
               "sharpe", "max_drawdown_pct", "worst_year_pct", "costs_pct_per_year", "value_of_80k_after_10y_real_kr"]].to_markdown(index=False), ""]
    md += ["## Stocks with a score at each rebalance", "", pd.DataFrame(cover).iloc[::4].to_markdown(index=False), "",
           "## Sanity check on the latest rebalance: P/E rebuilt from EDGAR vs Yahoo's trailing P/E", "",
           pd.DataFrame(checks).to_markdown(index=False), ""]
    (OUT / f"{out_name}.md").write_text("\n".join(md))
    print("\n".join(md[:40]))


if __name__ == "__main__":
    main()
