"""Daily paper-trading run, modelled on a real Saxo aktiesparekonto.

    python run.py            # live run (what GitHub Actions runs every weekday after the US close)
    python run.py --demo     # offline run on synthetic data, writes to demo/

Each run: fetch prices -> book splits and dividends -> fill yesterday's orders at today's open ->
pay ASK tax at the turn of the year -> refresh fundamentals weekly -> score every company with the
stock-analysis skill -> rank -> queue orders for the next open -> write site data -> email.
"""
from __future__ import annotations

import argparse
import copy
import datetime as dt
import json
import os
import shutil
from pathlib import Path

import pandas as pd

from trader import data as feed
from trader import markets
from trader import portfolio as pf
from trader.costs import CostModel
from trader.engine import decide_orders, perf_stats, price_signals, rank_universe
from trader.fundamentals import SOURCE, compute_metrics, valuation_metrics
from trader.scoring import SKILL_DIR, score_company

ROOT = Path(__file__).resolve().parent
SCHEMA = 2
# Two books of three portfolios each. "America" ranks only American stocks (region Americas) and holds the
# S&P 500 fund; "Worldwide" ranks every stock on the list and spreads its index money over regional funds.
STRATS = ("skill", "momentum", "index", "w_skill", "w_momentum", "w_index", "max", "wk_skill", "weekly")
# one-portfolio pages: portfolio id -> its section in config/strategy.json
SINGLES = {"max": "max_return"}
LABELS = {"skill": "Skill-scored", "momentum": "Momentum only", "index": "S&P 500 index fund",
          "w_skill": "Skill-scored worldwide", "w_momentum": "Momentum worldwide", "w_index": "World index funds",
          "max": "Max return", "wk_skill": "Skill-scored weekly", "weekly": "Momentum weekly"}
BOOKS = {"america": ("skill", "momentum", "index"), "world": ("w_skill", "w_momentum", "w_index"),
         # the Weekly page shows the Worldwide page's index portfolio as its yardstick
         "weekly": ("wk_skill", "weekly", "w_index")}
# a book's settings that differ from the main ones (section of config/strategy.json)
BOOK_CFG = {"weekly": "weekly"}
# bump a portfolio's rule tag when its rules change: unfilled orders from the old rules are then dropped
RULE_TAG = {"wk_skill": "weekly-world-v1", "weekly": "weekly-world-v1"}


def kind(sid: str) -> str:
    """skill, momentum or index, whichever book the portfolio is in."""
    if sid == "weekly":
        return "momentum"
    return sid.split("_", 1)[1] if sid.startswith(("w_", "wk_")) else sid


def load_json(path: Path, default):
    return json.loads(path.read_text()) if path.exists() else default


def _clean(o):
    """JSON has no NaN/Infinity: turn them into null (pandas uses NaN for missing numbers)."""
    if isinstance(o, float):
        return None if o != o or o in (float("inf"), float("-inf")) else o
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if hasattr(o, "item"):  # numpy scalars
        return _clean(o.item())
    return o


def write_json(path: Path, obj, indent=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(_clean(obj), indent=indent, allow_nan=False))


def skill_version() -> str:
    try:
        return (SKILL_DIR / "VERSION").read_text().strip()
    except OSError:
        return "vendored"


def world_index_orders(p, total, as_of, day, spec, mk, est_cost_fund):
    """Orders that keep the world-index portfolio at its target weights: buy every fund on the first day,
    then once a year (first run of a new year) sell what has drifted more than drift_pct above its target
    and buy what has drifted below it. Pending orders block new ones."""
    if p["pending"]:
        return []
    funds = spec["funds"]
    first = not p["positions"]
    yearly = p.get("last_period") != str(day.year)
    if not first and not yearly:
        return []
    p["last_period"] = str(day.year)
    weights = {f["ticker"]: f["weight_pct"] / 100 for f in funds}
    value = {t: pos["shares"] * (mk.last_close(t, day) or pos["entry_price"]) * mk.rate(mk.ccy.get(t, "EUR"), day)
             for t, pos in p["positions"].items()}
    orders = []
    if first:
        for f in funds:
            orders.append({"ticker": f["ticker"], "side": 1, "placed": as_of, "budget_dkk": round(p["cash"] * weights[f["ticker"]], 2),
                           "reason": f"Start: {f['weight_pct']}% in {f['region']} ({f['name']})"})
        return orders
    drift = spec.get("drift_pct", 5) / 100
    for t, v in value.items():  # funds no longer in the spec are sold
        if t not in weights:
            orders.append({"ticker": t, "side": -1, "placed": as_of, "reason": "Yearly rebalance: fund no longer in the mix"})
    for f in funds:
        t, w = f["ticker"], weights[f["ticker"]]
        now_w = value.get(t, 0) / total if total else 0
        gap_dkk = (w - now_w) * total
        unit = est_cost_fund(t)
        if not unit:
            continue
        if now_w - w > drift:
            n = int(-gap_dkk // unit)
            if n > 0:
                orders.append({"ticker": t, "side": -1, "shares": n, "placed": as_of,
                               "reason": f"Yearly rebalance: {now_w * 100:.0f}% vs target {w * 100:.0f}%"})
        elif w - now_w > drift:
            orders.append({"ticker": t, "side": 1, "placed": as_of, "budget_dkk": round(gap_dkk, 2),
                           "reason": f"Yearly rebalance: {now_w * 100:.0f}% vs target {w * 100:.0f}%"})
    return orders


def single_orders(p, ranked, rows, mcfg, total, est_cost, as_of, day, rebalance):
    """A one-portfolio page: momentum ranking of its own pool, checked on the first run of each week or month
    (and on day one). Orders for something no longer in the pool are dropped."""
    p["pending"] = [o for o in p["pending"] if o["ticker"] in rows]
    iso = day.isocalendar()
    pk = f"{iso[0]}-W{iso[1]:02d}" if rebalance == "weekly" else f"{day.year}-{day.month:02d}"
    new_period = p.get("last_period") != pk or not p["positions"]
    if p["pending"] or not new_period:
        return []
    orders = decide_orders(p, ranked, rows, mcfg, "momentum", total, est_cost, as_of, True)
    for o in orders:
        o["reason"] = o["reason"].replace("top 1 ", "top ")
    p["last_period"] = pk
    return orders


def research_table(sid: str):
    """The backtest table a one-portfolio page shows, from the research file behind its rule."""
    pct = lambda v, d=1: "–" if v is None else f"{v:+.{d}f}%"  # noqa: E731
    if sid == "max":
        R = load_json(ROOT / "research/max_return.json", None)
        if not R:
            return None
        chosen = "Top 1 stock, 12-1 month momentum, monthly"
        return {"intro": "Every rule tested, from 10,000 kr with Saxo's fees, currency costs and the 17% ASK tax. Yearly returns. "
                         "Leveraged funds are simulated before they existed. The stock-picking rows only start in 2012, so they "
                         "miss the 2000 and 2008 crashes.",
                "headers": ["Rule", "1986–2026", "2000–2010", "2011–2026", "Worst drop", "Worst year"],
                "rows": [{"cells": [r["name"], pct(r["cagr_pct"]) if r.get("cagr_2000_2010_pct") is not None else "–",
                                    pct(r.get("cagr_2000_2010_pct")), pct(r.get("cagr_2011_now_pct")),
                                    pct(r.get("max_drawdown_pct"), 0), pct(r.get("worst_year_pct"), 0)],
                          "chosen": r["name"] == chosen,
                          "tag": "Leveraged: left out" if any(x in r["name"] for x in ("2x", "3x")) else None}
                         for r in R["rows"]]}
    if sid == "weekly":
        R = load_json(ROOT / "research/trade_frequency.json", None)
        if not R:
            return None
        chosen = "2 stocks, weekly, keep top 4, 12-1 month"
        a = {r["name"]: r for r in R if r["list"] == "2011 S&P 100"}
        b = {r["name"]: r for r in R if r["list"] != "2011 S&P 100"}
        avg = {f: sum(r["cagr_pct"] for r in a.values() if r["freq"] == f) / max(1, sum(1 for r in a.values() if r["freq"] == f))
               for f in ("weekly", "monthly", "quarterly")}
        names = sorted(a, key=lambda n: -a[n]["cagr_pct"])[:15]
        if chosen not in names:
            names.append(chosen)
        return {"intro": f"72 momentum rules tested from 2012 with Saxo's fees and the 17% ASK tax. On the 2011 S&P 100 list the "
                         f"average weekly rule made {avg['weekly']:.1f}% a year, monthly {avg['monthly']:.1f}% and quarterly "
                         f"{avg['quarterly']:.1f}%: trading weekly mostly pays the broker. Below, the 15 best rules and the one used here. "
                         "Today's American list flatters every rule because today's winners are on it.",
                "headers": ["Rule", "2011 S&P 100 list", "Today's American list", "Worst drop", "Costs a year"],
                "rows": [{"cells": [n, pct(a[n]["cagr_pct"]), pct(b.get(n, {}).get("cagr_pct")),
                                    pct(a[n]["max_drawdown_pct"], 0), f"{a[n]['costs_pct_per_year']:.1f}%"],
                          "chosen": n == chosen} for n in names]}
    return None


def period_key(day: pd.Timestamp, rebalance: str) -> str:
    if rebalance == "weekly":
        iso = day.isocalendar()
        return f"{iso[0]}-W{iso[1]:02d}"
    return f"{day.year}-Q{(day.month - 1) // 3 + 1}" if rebalance == "quarterly" else f"{day.year}-{day.month:02d}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true", help="offline synthetic data; writes to demo/")
    ap.add_argument("--refresh-fundamentals", action="store_true")
    ap.add_argument("--no-email", action="store_true")
    ap.add_argument("--skip-if-done", action="store_true",
                    help="exit without changes if every portfolio already ran for the latest trading day (backup schedules)")
    ap.add_argument("--demo-offset", type=int, default=0, help=argparse.SUPPRESS)
    args = ap.parse_args()

    universe = load_json(ROOT / "config/universe.json", {})
    cfg = load_json(ROOT / "config/strategy.json", {})
    broker = load_json(ROOT / "config/broker.json", {})
    manual_flags = load_json(ROOT / "config/flags.json", {}).get("flags", {})
    tickers = list(universe["tickers"])
    etf = broker["etf"]["ticker"]
    cm = CostModel.from_config(broker)
    pf.set_cost_model(cm)

    state_dir = ROOT / ("demo/data" if args.demo else "data")
    site_json = ROOT / ("demo/dashboard.json" if args.demo else "docs/data/dashboard.json")
    site_json_world = site_json.with_name("dashboard_world.json")
    world_funds = broker["world_index"]["funds"]
    state_dir.mkdir(parents=True, exist_ok=True)

    # ── 1. Market data ────────────────────────────────────────────────────────
    ccy = {t: markets.currency(t, universe["tickers"][t]) for t in tickers}
    ccy.update({"SPY": "USD", etf: broker["etf"]["currency"]})
    ccy.update({f["ticker"]: f["currency"] for f in world_funds})
    country = {t: markets.country(t, universe["tickers"][t]) for t in tickers}
    fx_syms = markets.fx_symbols(set(ccy.values()) | {"USD", "EUR"})
    want = list(dict.fromkeys(tickers + [etf, "SPY"] + [f["ticker"] for f in world_funds] + fx_syms))
    print(f"Fetching {len(want)} series")
    mkt = feed.demo_market(want) if args.demo else feed.fetch_market(want)
    if args.demo and args.demo_offset:
        mkt = {k: v.iloc[:-args.demo_offset] for k, v in mkt.items()}
    mkt["Close"], mkt["Open"] = feed.clean_prices(mkt["Close"], mkt["Open"], ccy)
    close_all = mkt["Close"]
    # the run happens after the US close, so the US-listed stocks date it; European stocks are valued at
    # their latest close (Yahoo sometimes posts European closes late, and holidays differ)
    us = [t for t in tickers if ccy[t] == "USD"]
    cov = close_all[us].notna().sum(axis=1)
    print("US-listed stocks with a close, last 4 days: " + ", ".join(f"{d.date()} {int(n)}/{len(us)}" for d, n in cov.tail(4).items()))
    full = cov[cov >= 0.8 * len(us)]
    # a run before the US close sees today's half-finished prices: use the last finished day instead
    from zoneinfo import ZoneInfo
    ny_now = dt.datetime.now(ZoneInfo("America/New_York"))
    closed = ny_now.replace(hour=16, minute=15, second=0, microsecond=0)
    if not args.demo and len(full) > 1 and full.index[-1].date() >= ny_now.date() and ny_now < closed:
        print(f"US market still open ({ny_now:%H:%M} New York): using {full.index[-2].date()}, not today's partial prices")
        full = full.iloc[:-1]
    as_of_ts = full.index[-1]
    as_of = as_of_ts.strftime("%Y-%m-%d")
    if args.skip_if_done:
        done = load_json(state_dir / "portfolios.json", {})
        last = load_json(ROOT / "docs/data/dashboard.json", {}).get("generated_at", "")
        close_utc = dt.datetime.combine(as_of_ts.date(), dt.time(16, 15), ZoneInfo("America/New_York")).astimezone(dt.timezone.utc)
        after_close = bool(last) and dt.datetime.fromisoformat(last.rstrip("Z")).replace(tzinfo=dt.timezone.utc) >= close_utc
        if after_close and all(done.get(sid, {}).get("last_run") == as_of for sid in STRATS):
            print(f"Already ran for {as_of} after the close; nothing to do.")
            return
    trim = {k: v[v.index <= as_of_ts] for k, v in mkt.items()}
    fx = {}
    for cur, ser in markets.dkk_rates(trim["Close"]).items():
        if ser.dropna().empty and cur in markets.PEGGED:
            ser = pd.Series(markets.PEGGED[cur], index=ser.index)
        if ser.dropna().empty:
            raise SystemExit(f"No {cur}/DKK rate available; aborting so nothing is mispriced")
        fx[cur] = ser
    index_ticker, index_ccy = etf, broker["etf"]["currency"]
    if trim["Close"][etf].dropna().empty:
        print(f"! {etf} has no prices; using SPY as the index-fund proxy")
        index_ticker, index_ccy = "SPY", "USD"
    mk = pf.Market(trim["Open"], trim["Close"], trim["Dividends"], trim["Stock Splits"], fx, ccy, country)
    fx_today = mk.rate("USD", as_of_ts)
    fx_now = {c: round(mk.rate(c, as_of_ts), 6) for c in sorted(set(ccy.values()))}
    print(f"Prices as of {as_of}; DKK per unit: {fx_now}")

    adj = trim["Adj Close"][tickers]
    to_dkk = pd.DataFrame({t: fx[markets.major(ccy[t])].reindex(adj.index).ffill() * markets.unit_scale(ccy[t])
                           if ccy[t] != "DKK" else pd.Series(1.0, index=adj.index) for t in tickers})
    sig = price_signals(adj, cfg, as_of=as_of_ts, prices_dkk=adj * to_dkk)
    raw_px = {t: mk.last_close(t, as_of_ts) for t in tickers}

    # ── 2. Fundamentals (weekly, cached) and the skill's scores ──────────────
    fcache_path = state_dir / "fundamentals.json"
    fcache = load_json(fcache_path, {})
    max_age = dt.timedelta(days=cfg.get("fundamentals_refresh_days", 7))
    cap = cfg.get("fundamentals_max_per_run", 120)
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)

    def age(t):  # never fetched (or sector changed) first, then the stalest
        e = fcache.get(t)
        if not e or e.get("sector") != universe["tickers"][t]["sector"]:
            return dt.timedelta(days=10_000)
        return now - dt.datetime.fromisoformat(e["fetched_at"])

    due = [t for t in tickers if args.refresh_fundamentals or age(t) >= max_age]
    due.sort(key=age, reverse=True)
    if not args.refresh_fundamentals and len(due) > cap:
        print(f"  {len(due)} companies due for new statements; fetching the {cap} oldest now, the rest on later runs")
        due = due[:cap]
    idx = {t: i for i, t in enumerate(tickers)}
    for t in due:
        meta = universe["tickers"][t]
        print(f"  fundamentals {t}")
        try:
            raw = feed.demo_statements(t, seed=idx[t]) if args.demo else feed.fetch_statements(t)
            fcache[t] = {"fetched_at": now.isoformat(timespec="seconds"), "sector": meta["sector"],
                         **compute_metrics(raw["frames"], raw["info"], meta["sector"])}
        except Exception as exc:
            print(f"    ! failed ({exc})")
    write_json(fcache_path, fcache, indent=1)

    rows = {}
    for t in tickers:
        meta = universe["tickers"][t]
        row = {"ticker": t, "name": meta["name"], **sig.get(t, {})}
        row["price"] = raw_px.get(t)
        f = fcache.get(t)
        if f:
            metrics = dict(f.get("metrics") or {})
            metrics.update(valuation_metrics(f.get("val_inputs") or {}, raw_px.get(t)))
            sc = score_company(t, meta["name"], meta["sector"], as_of,
                               {"metrics": metrics, "flags": f.get("flags"), "period": f.get("period")},
                               manual_flags.get(t, {}), cfg["skill_strategy"].get("weight_preset", "default"))
            if "error" in sc:
                print(f"  ! score.py failed for {t}: {sc['error']}")
            else:
                row.update(sc)
                row["fundamentals_fetched"] = f["fetched_at"][:10]
        rows[t] = row
    # each book ranks its own pool, so a rank and percentile mean "among the stocks this book can buy"
    region_of = {t: markets.region(t, universe["tickers"][t]) for t in tickers}
    book_rows = {"america": {t: dict(r) for t, r in rows.items() if region_of[t] == "Americas"},
                 "world": {t: dict(r) for t, r in rows.items()},
                 "weekly": {t: dict(r) for t, r in rows.items()}}
    book_cfg = {}
    for book in BOOKS:
        bc = copy.deepcopy(cfg)
        bc.update({k: v for k, v in cfg.get(BOOK_CFG.get(book, ""), {}).items() if not k.startswith("_")})
        book_cfg[book] = bc
    order, rows_of, cfg_of = {}, {}, {}
    for book, sids in BOOKS.items():
        o = rank_universe(book_rows[book], book_cfg[book])
        for sid in sids:
            if sid in rows_of:  # a portfolio shown on two pages belongs to the first
                continue
            rows_of[sid], cfg_of[sid] = book_rows[book], book_cfg[book]
            if kind(sid) in o:
                order[sid] = o[kind(sid)]

    # ── 3. Portfolios ─────────────────────────────────────────────────────────
    ports_path = state_dir / "portfolios.json"
    ports = load_json(ports_path, {})
    if ports and ports.get("schema") != SCHEMA:
        arch = state_dir / "archive" / f"{as_of}-v1"
        arch.mkdir(parents=True, exist_ok=True)
        for name in ("portfolios.json", "equity.csv", "trades.csv", "rank_history.csv"):
            if (state_dir / name).exists():
                shutil.move(str(state_dir / name), str(arch / name))
        print(f"Archived the previous model's state to {arch.relative_to(ROOT)}")
        ports = {}
    ports["schema"] = SCHEMA
    start_cash = float(cfg["starting_cash"])
    for sid in STRATS:
        ports.setdefault(sid, pf.new_portfolio(start_cash, as_of))

    eq_path = state_dir / "equity.csv"
    eq = pd.read_csv(eq_path, index_col="date") if eq_path.exists() else pd.DataFrame(columns=list(STRATS) + ["fx"])
    eq = eq.reindex(columns=list(STRATS) + ["fx"])  # portfolios added later have blank history before their start

    est_cost = {}
    for t in tickers:
        px = raw_px.get(t)
        if px:
            r = mk.rate(ccy[t], as_of_ts)
            est_cost[t] = px * r * (1 + cm.fx_pct(ccy[t]) + cm.slippage_pct) + \
                cm.min_commission_dkk(ccy[t], r, mk.rate("EUR", as_of_ts))

    # one-portfolio pages: each ranks its own pool on momentum alone
    single = {}
    for sid, key in SINGLES.items():
        sc = cfg[key]
        mcfg = copy.deepcopy(cfg)
        mcfg.update({"holdings": sc["holdings"], "keep_while_rank_within": sc["keep_while_rank_within"]})
        mcfg["momentum"]["trend_filter"] = sc.get("trend_filter", False)
        pool = {t: dict(r) for t, r in rows.items() if t not in sc.get("exclude", {})
                and (sc.get("pool", "all") == "all" or region_of[t] == sc["pool"])}
        ranked = rank_universe(pool, mcfg)["momentum"]
        pick = [{"ticker": t, "name": pool[t].get("name"), "mom_pct": round(pool[t]["mom_pct"], 1),
                 "region": region_of[t], "currency": ccy.get(t)} for t in ranked[:5]]
        single[sid] = {"cfg": sc, "mcfg": mcfg, "rows": pool, "ranked": ranked, "pick": pick}
        print(f"{LABELS[sid]} ranking: " + ", ".join(f"{x['ticker']} {x['mom_pct']:+.0f}%" for x in pick))

    def est_cost_fund(t):
        px = mk.last_close(t, as_of_ts)
        if not px:
            return None
        r = mk.rate(ccy[t], as_of_ts)
        return px * r * (1 + cm.fx_pct(ccy[t]) + cm.slippage_pct) + cm.min_commission_dkk(ccy[t], r, mk.rate("EUR", as_of_ts))

    events = []
    for sid in STRATS:
        p, label = ports[sid], LABELS[sid]
        if p["last_run"] == as_of:
            continue  # re-run on the same day: nothing new can have happened
        since = pd.Timestamp(p["last_run"]) if p["last_run"] else as_of_ts
        for e in pf.apply_corporate_actions(p, mk, since, as_of_ts):
            events.append({"strategy": label, **e})
        if sid in SINGLES:  # orders for something that isn't a stock on the list (an earlier rule's fund) are not filled
            p["pending"] = [o for o in p["pending"] if o["ticker"] in universe["tickers"]]
        if sid in RULE_TAG and p.get("rule") != RULE_TAG[sid]:  # rules changed: start over from the new ranking
            if p["pending"]:
                print(f"  {label}: rules changed, dropping unfilled orders {[o['ticker'] for o in p['pending']]}")
            p["pending"], p["last_period"], p["rule"] = [], None, RULE_TAG[sid]
        events += pf.fill_pending(p, mk, label)
        if as_of_ts.year > p["year"]:
            prev = eq[eq.index < f"{as_of_ts.year}-01-01"][sid].dropna() if sid in eq else pd.Series(dtype=float)
            if len(prev):
                events.append(pf.year_end_tax(p, float(prev.iloc[-1]), as_of_ts.year, label, as_of))
            else:
                p["year"], p["year_start_value"] = as_of_ts.year, pf.value(p, mk, as_of_ts)
        cover = pf.tax_cover_order(p, mk, as_of_ts, as_of)
        if cover:
            p["pending"].append(cover)
        total = pf.value(p, mk, as_of_ts)
        if sid in SINGLES:
            g = single[sid]
            new = single_orders(p, g["ranked"], g["rows"], g["mcfg"], total, est_cost, as_of, as_of_ts,
                                g["cfg"].get("rebalance", "monthly"))  # may drop stale orders
            p["pending"] = p["pending"] + new
        elif sid == "w_index":
            p["pending"] += world_index_orders(p, total, as_of, as_of_ts, broker["world_index"], mk, est_cost_fund)
        elif sid == "index":
            if not p["positions"] and not p["pending"]:
                p["pending"] = [{"ticker": index_ticker, "side": 1, "placed": as_of, "budget_dkk": p["cash"],
                                 "reason": "Buy and hold: the index fund a Danish investor can actually buy"}]
        else:
            bc = cfg_of[sid]
            pk = period_key(as_of_ts, bc.get("rebalance", "monthly"))
            new_period = p["last_period"] != pk
            pending_t = {o["ticker"] for o in p["pending"]}
            orders = []
            for o in decide_orders(p, order[sid], rows_of[sid], bc, kind(sid), total, est_cost, as_of, new_period):
                if o["ticker"] in pending_t and o["side"] < 0:  # a full exit replaces a partial tax-cover sale
                    p["pending"] = [x for x in p["pending"] if x["ticker"] != o["ticker"]]
                elif o["ticker"] in pending_t:
                    continue
                orders.append(o)
            p["pending"] += orders
            if new_period:
                p["last_period"] = pk
        p["last_run"] = as_of
    write_json(ports_path, ports, indent=1)

    trades_path = state_dir / "trades.csv"
    tdf = pd.read_csv(trades_path) if trades_path.exists() else pd.DataFrame()
    if events:
        tdf = pd.concat([tdf, pd.DataFrame(events)], ignore_index=True)
        tdf.to_csv(trades_path, index=False)

    vals = {sid: pf.value(ports[sid], mk, as_of_ts) for sid in STRATS}
    eq.loc[as_of] = [round(vals[s], 2) for s in STRATS] + [round(fx_today, 5)]
    eq = eq.sort_index()
    eq.index.name = "date"
    eq.to_csv(eq_path)
    eq_dt = eq.copy()
    eq_dt.index = pd.to_datetime(eq_dt.index)

    # ── 4. Alerts ─────────────────────────────────────────────────────────────
    drop = cfg["alerts"]["daily_drop_pct"]
    held = {t for sid in STRATS if kind(sid) != "index" for t in ports[sid]["positions"] if t in rows}
    alerts = []
    for t in sorted(held):
        s = sig.get(t, {})
        if s.get("day_pct") is not None and s["day_pct"] <= drop:
            alerts.append(f"{t} fell {abs(s['day_pct']):.1f}% today")
        if rows[t].get("vetoed"):
            alerts.append(f"{t} hit a red-flag veto in the skill's gates; it will be sold at the next open")

    # ── 5. Site data ──────────────────────────────────────────────────────────
    def holding_rows(p, total):
        out = []
        for t, pos in p["positions"].items():
            c = mk.ccy.get(t, "USD")
            px = mk.last_close(t, as_of_ts) or pos.get("entry_price")
            v = pos["shares"] * px * mk.rate(c, as_of_ts)
            r = rows.get(t, {})
            fund_name = {f["ticker"]: f["name"] for f in world_funds} | {etf: broker["etf"]["name"]}
            out.append({"ticker": t, "name": fund_name.get(t) or r.get("name", t),
                        "shares": pos["shares"], "price": round(px, 2), "currency": c, "value": round(v, 2),
                        "weight_pct": round(v / total * 100, 1) if total else 0, "entry_price": round(pos["entry_price"], 2),
                        "entry_date": pos["entry_date"], "cost_dkk": round(pos["cost_dkk"], 2),
                        "pnl_pct": round((v / pos["cost_dkk"] - 1) * 100, 2) if pos["cost_dkk"] else 0,
                        "day_pct": round(r.get("day_pct", 0) or 0, 2), "composite": r.get("composite"), "grade": r.get("grade")})
        return sorted(out, key=lambda h: -h["value"])

    fund_names = {f["ticker"]: f["name"] for f in world_funds} | {etf: broker["etf"]["name"]}
    strategies = []
    for sid in STRATS:
        p, total = ports[sid], vals[sid]
        accrued = pf.accrued_tax(p, total)
        costs = {k: round(v, 2) for k, v in p["costs"].items()}
        strategies.append({
            "id": sid, "kind": kind(sid), "label": LABELS[sid], "cash": round(p["cash"], 2), "started": p["started"],
            "stats": perf_stats(eq_dt[sid]), "holdings": holding_rows(p, total),
            "pending": [{**o, "name": fund_names.get(o["ticker"]) or rows.get(o["ticker"], {}).get("name") or o["ticker"]}
                        for o in p["pending"]],
            "costs": costs, "costs_total": round(sum(costs.values()) - costs["tax"], 2), "tax_paid": costs["tax"],
            "dividends_net": round(p["dividends_net"], 2), "tax_accrued": round(accrued, 2),
            "after_tax_value": round(total - accrued, 2),
            "next_rebalance": cfg[SINGLES[sid]].get("rebalance", "monthly") if sid in SINGLES else ("yearly" if sid == "w_index" else None) if kind(sid) == "index"
            else cfg_of.get(sid, cfg).get("rebalance", "monthly"),
        })

    def clean(r, sids):
        out = {k: v for k, v in r.items() if k not in ("sma200",)}
        for k in ("price", "day_pct", "mom_pct"):
            if out.get(k) is not None:
                out[k] = round(out[k], 2)
        out["held_by"] = [kind(s) for s in sids if kind(s) != "index" and r["ticker"] in ports[s]["positions"]]
        out["share_cost_dkk"] = round(est_cost[r["ticker"]]) if r["ticker"] in est_cost else None
        out["currency"] = ccy.get(r["ticker"], "USD")
        out["country"] = country.get(r["ticker"], "US")
        out["region"] = region_of.get(r["ticker"], "Americas")
        return out

    research = load_json(ROOT / "research/decision.json", None)
    base = {
        "generated_at": now.isoformat(timespec="seconds") + "Z",
        "as_of": as_of, "demo": args.demo, "data_source": SOURCE,
        "currency": "DKK", "fx_usd": round(fx_today, 4), "fx": fx_now,
        "broker": {k: v for k, v in broker.items() if not k.startswith("_") and k != "alternatives"},
        "skill": {"name": "stock-analysis", "repo": "https://github.com/alirezarezvani/claude-skills",
                  "path": "finance/skills/stock-analysis", "version": skill_version()},
        "config": {k: v for k, v in cfg.items() if not k.startswith("_")},
        "research": research,
    }
    for book, sids in BOOKS.items():
        labels = {LABELS[s] for s in sids}
        # the site addresses a book's portfolios as skill / momentum / index whichever book it is
        strats = [{**s, "id": s["kind"]} for s in strategies if s["id"] in sids]
        bt = tdf[tdf["strategy"].isin(labels)] if not tdf.empty and "strategy" in tdf else pd.DataFrame()
        recent = bt.tail(400).iloc[::-1].to_dict(orient="records") if not bt.empty else []
        book_alerts = [a for a in alerts if any(a.startswith(t + " ") for s in sids for t in ports[s]["positions"])]
        eq_book = eq[list(sids)].dropna(how="all")
        dashboard = {**base, "book": book, "strategies": strats,
                     "config": {k: v for k, v in book_cfg[book].items() if not k.startswith("_")},
                     "equity": [{"date": d, **{kind(k): (None if pd.isna(v) else v) for k, v in r.items()}}
                                for d, r in eq_book.iterrows()],
                     "trades": recent, "alerts": book_alerts,
                     "universe": sorted((clean(r, sids) for r in book_rows[book].values()),
                                        key=lambda r: (r.get("skill_rank") or 999, -(r.get("composite") or -1)))}
        if book in ("world", "weekly"):
            dashboard["world_index"] = {k: v for k, v in broker["world_index"].items() if not k.startswith("_")}
        out_path = {"america": site_json, "world": site_json_world}.get(book, site_json.with_name(f"dashboard_{book}.json"))
        write_json(out_path, dashboard)
        print(f"Wrote {out_path.relative_to(ROOT)}: {len(recent)} trades, {len(book_alerts)} alerts")
    # one-portfolio pages: their own small dashboards
    for sid, key in SINGLES.items():
        sc = cfg[key]
        ms = next(x for x in strategies if x["id"] == sid)
        mt = tdf[tdf["strategy"] == LABELS[sid]] if not tdf.empty and "strategy" in tdf else pd.DataFrame()
        eq_s = eq[[sid, "index"]][eq[sid].notna()]
        write_json(site_json.with_name(f"dashboard_{sid}.json"), {
            **base, "book": sid, "strategy": ms, "ranking": single[sid]["pick"],
            "rules": {k: v for k, v in sc.items() if not k.startswith("_")}, "why": sc.get("_note"),
            "equity": [{"date": d, "value": r[sid], "sp500": None if pd.isna(r["index"]) else r["index"]}
                       for d, r in eq_s.iterrows()],
            "trades": mt.tail(200).iloc[::-1].to_dict(orient="records") if not mt.empty else [],
            "research_table": research_table(sid),
        })
    print(f"{len(events)} events today, {len(alerts)} alerts")
    for s in strategies:
        print(f"  {s['label']:<24} {s['stats'].get('value', 0):>10,.2f} kr  pending {[o['ticker'] for o in s['pending']]}")

    if (events or alerts) and cfg["alerts"].get("send_email") and not args.no_email and not args.demo:
        send_summary(as_of, events, alerts, strategies, cfg)


def send_summary(as_of, events, alerts, strategies, cfg):
    from trader.gmail_oauth import email_configured, send_email
    if not email_configured():
        print("Email skipped: set EMAIL_FROM and GMAIL_APP_PASSWORD secrets")
        return

    lines = [f"Paper trader - {as_of}", ""]
    for s in strategies:
        st = s["stats"]
        lines.append(f"{s['label']:<24} {st.get('value', 0):>10,.2f} kr   {st.get('total_return_pct', 0):+.2f}% total   {st.get('day_pct', 0):+.2f}% today")
    if alerts:
        lines += ["", "Alerts:"] + [f"  ! {a}" for a in alerts]
    if events:
        lines += ["", "Activity:"] + [f"  [{e['strategy']}] {e['action']} {e['ticker']} {e.get('value', 0) or 0:,.0f} kr - {e['reason']}" for e in events]
    pend = [(s["label"], o) for s in strategies for o in s["pending"]]
    if pend:
        lines += ["", "Orders for the next open:"] + [f"  [{lab}] {'BUY' if o['side'] > 0 else 'SELL'} {o['ticker']} - {o['reason']}" for lab, o in pend]
    lines += ["", f"Dashboard: {cfg['alerts'].get('site_url', '')}", "Paper money only. Not investment advice."]
    try:
        send_email(f"Paper trader {as_of}: {len(events)} events" + (f", {len(alerts)} alerts" if alerts else ""), "\n".join(lines))
    except Exception as exc:
        print(f"Email failed: {exc}")


if __name__ == "__main__":
    main()
