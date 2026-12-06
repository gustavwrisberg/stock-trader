"""Add the biggest tradable companies in Europe, Asia and Africa to config/universe.json.

    python scripts/build_universe.py            # run it from GitHub: Actions -> Build universe
    python scripts/build_universe.py --dry-run  # print the ranking, change nothing

Reads the candidate pools in config/universe_candidates.json, asks Yahoo Finance for each one's market cap,
currency, sector and name, converts the market cap to US dollars and keeps the biggest N per region
("keep" in the candidates file). Stocks already in config/universe.json count towards a region's N and are
never changed or removed: this only appends. Each new entry gets a skill sector key mapped from Yahoo's
industry (a candidate can set "sector" itself), its region, and a currency/country when the suffix alone
would give the wrong one. A candidate whose Yahoo currency disagrees with what the bot would assume, or
with no recent price, is skipped and listed so nothing is mispriced.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from trader import markets  # noqa: E402

# Yahoo industry -> the skill's sector key (references/sectors/). Checked in order; first match wins.
INDUSTRY = [
    ("pharmaceutical retailers", "retail-ecommerce"), ("semiconductor", "semiconductors"),
    ("software", "it-saas"), ("internet content", "it-saas"), ("information technology services", "people-businesses"),
    ("electronic gaming", "telecom-media"), ("telecom", "telecom-media"), ("entertainment", "telecom-media"),
    ("advertising", "telecom-media"), ("publishing", "telecom-media"), ("broadcasting", "telecom-media"),
    ("banks", "banks"), ("credit services", "nbfc"), ("mortgage finance", "nbfc"),
    ("insurance brokers", "insurance-brokers-services"), ("insurance", "insurance"),
    ("asset management", "holdco-assetmgr"), ("capital markets", "holdco-assetmgr"), ("conglomerates", "infra-capitalgoods"),
    ("shell companies", "holdco-assetmgr"), ("financial data", "exchanges-payments"), ("stock exchange", "exchanges-payments"),
    ("biotechnology", "pharma-healthcare"), ("drug manufacturers", "pharma-healthcare"), ("medical", "pharma-healthcare"),
    ("diagnostics", "pharma-healthcare"), ("healthcare", "pharma-healthcare"), ("health information", "pharma-healthcare"),
    ("pharmaceutical", "pharma-healthcare"),
    ("auto manufacturers", "auto"), ("auto parts", "auto"), ("recreational vehicles", "auto"),
    ("internet retail", "retail-ecommerce"), ("department stores", "retail-ecommerce"), ("discount stores", "retail-ecommerce"),
    ("grocery stores", "retail-ecommerce"), ("specialty retail", "retail-ecommerce"), ("apparel retail", "retail-ecommerce"),
    ("home improvement retail", "retail-ecommerce"), ("pharmaceutical retailers", "retail-ecommerce"),
    ("luxury goods", "fmcg-consumer"), ("beverages", "fmcg-consumer"), ("tobacco", "fmcg-consumer"),
    ("household", "fmcg-consumer"), ("packaged foods", "fmcg-consumer"), ("confectioners", "fmcg-consumer"),
    ("food distribution", "fmcg-consumer"), ("farm products", "fmcg-consumer"), ("restaurants", "fmcg-consumer"),
    ("apparel", "fmcg-consumer"), ("footwear", "fmcg-consumer"), ("personal", "fmcg-consumer"),
    ("leisure", "fmcg-consumer"), ("education", "people-businesses"),
    ("airlines", "aviation-hotels"), ("airports", "aviation-hotels"), ("lodging", "aviation-hotels"),
    ("resorts", "aviation-hotels"), ("gambling", "aviation-hotels"), ("travel", "aviation-hotels"),
    ("railroads", "rail-freight"), ("marine shipping", "shipping-logistics"), ("integrated freight", "shipping-logistics"),
    ("trucking", "shipping-logistics"),
    ("oil & gas", "oil-gas"), ("thermal coal", "metals-mining"), ("uranium", "metals-mining"),
    ("gold", "metals-mining"), ("silver", "metals-mining"), ("copper", "metals-mining"), ("steel", "metals-mining"),
    ("aluminum", "metals-mining"), ("metals", "metals-mining"), ("mining", "metals-mining"), ("coking coal", "metals-mining"),
    ("chemicals", "chemicals-cement"), ("building materials", "chemicals-cement"), ("agricultural inputs", "chemicals-cement"),
    ("paper", "chemicals-cement"), ("packaging", "chemicals-cement"),
    ("utilities", "utilities-power"), ("solar", "utilities-power"),
    ("waste management", "waste-environmental"), ("pollution", "waste-environmental"),
    ("reit", "realestate-reit"), ("real estate", "realestate-reit"),
    ("staffing", "people-businesses"), ("consulting", "people-businesses"), ("specialty business services", "people-businesses"),
    ("security & protection", "people-businesses"),
    ("aerospace", "infra-capitalgoods"), ("machinery", "infra-capitalgoods"), ("electrical equipment", "infra-capitalgoods"),
    ("engineering & construction", "infra-capitalgoods"), ("infrastructure operations", "infra-capitalgoods"),
    ("building products", "infra-capitalgoods"), ("tools", "infra-capitalgoods"), ("industrial distribution", "infra-capitalgoods"),
    ("trading companies", "holdco-assetmgr"), ("residential construction", "realestate-reit"),
    ("electronic components", "infra-capitalgoods"), ("scientific", "infra-capitalgoods"), ("computer hardware", "generic"),
    ("consumer electronics", "generic"), ("communication equipment", "infra-capitalgoods"), ("rental", "people-businesses"),
]


def sector_key(info: dict) -> str:
    ind = (info.get("industry") or "").lower()
    for needle, key in INDUSTRY:
        if needle in ind:
            return key
    sec = (info.get("sector") or "").lower()
    return {"financial services": "banks", "utilities": "utilities-power", "energy": "oil-gas",
            "real estate": "realestate-reit", "technology": "it-saas", "healthcare": "pharma-healthcare",
            "basic materials": "chemicals-cement", "consumer defensive": "fmcg-consumer"}.get(sec, "generic")


def usd_rates(currencies, yf) -> dict:
    """USD per 1 unit of each currency (minor units like GBp and ZAc scaled down)."""
    out = {"USD": 1.0}
    for c in sorted(set(currencies) - {"USD"}):
        maj = markets.major(c) if c in markets.MINOR else c.upper() if c else c
        if not maj:
            continue
        try:
            px = yf.Ticker(f"{maj}USD=X").fast_info.last_price
            out[c] = float(px) * markets.unit_scale(c) if c in markets.MINOR else float(px)
        except Exception as exc:  # noqa: BLE001
            print(f"  ! no USD rate for {c}: {exc}")
    return out


def fetch(ticker, yf, tries=3) -> dict:
    for k in range(tries):
        try:
            tk = yf.Ticker(ticker)
            info = tk.info or {}
            if info.get("marketCap"):
                return info
        except Exception:  # noqa: BLE001
            pass
        time.sleep(1.5 * (k + 1))
    return {}


def n_(name: str) -> str:
    return " ".join(name.lower().replace(",", " ").replace(".", " ").split())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    import yfinance as yf

    cand = json.loads((ROOT / "config/universe_candidates.json").read_text())
    uni_path = ROOT / "config/universe.json"
    uni = json.loads(uni_path.read_text())
    have = uni["tickers"]

    infos = {}
    pool = {r: [e["ticker"] for e in lst] for r, lst in cand["regions"].items()}
    existing = {r: [t for t, m in have.items() if markets.region(t, m) == r] for r in pool}
    every = sorted({t for r in pool for t in pool[r] + existing[r]})
    print(f"Looking up {len(every)} companies on Yahoo Finance")
    for i, t in enumerate(every):
        infos[t] = fetch(t, yf)
        if i % 25 == 24:
            print(f"  {i + 1}/{len(every)}")
    rates = usd_rates({(v.get("currency") or "") for v in infos.values()}, yf)

    def cap_usd(t):
        v = infos.get(t) or {}
        r = rates.get(v.get("currency") or "")
        # Yahoo reports a minor-unit line's market cap in the major unit (pounds, rand) on most tickers:
        # use the major rate for the cap even when the price is quoted in pence/cents
        if (v.get("currency") or "") in markets.MINOR:
            r = r / markets.unit_scale(v["currency"]) if r else None
        return (v.get("marketCap") or 0) * r / 1e9 if r else 0.0

    added, skipped, report = {}, [], []
    entries = {e["ticker"]: e for lst in cand["regions"].values() for e in lst}
    for reg, tickers in pool.items():
        n, floor = cand["keep"][reg], cand["min_market_cap_usd_bn"][reg]
        ranked = sorted(set(tickers) | set(existing[reg]), key=cap_usd, reverse=True)
        # one line per company: a second listing of the same company (an H-share and an A-share, say) is skipped
        seen, top = set(), []
        for t in ranked:
            name = n_((infos.get(t) or {}).get("longName") or have.get(t, {}).get("name") or t)
            if cap_usd(t) < floor or len(top) >= n:
                continue
            if name in seen and t not in have:
                skipped.append(f"{t}: another listing of {name} is already on the list")
                continue
            seen.add(name)
            top.append(t)
        report.append(f"\n{reg}: {len(top)} kept of {len(ranked)} ({len(existing[reg])} already in the universe)")
        for i, t in enumerate(top, 1):
            v = infos.get(t) or {}
            tag = "have" if t in have else "add"
            report.append(f"  {i:>3} {t:<12} {cap_usd(t):>8.1f} bn USD  {tag}  {(v.get('longName') or v.get('shortName') or '')[:40]}")
            if t in have:
                continue
            e = dict(entries[t])
            meta = {"name": (v.get("shortName") or v.get("longName") or t).strip(), "sector": e.get("sector") or sector_key(v),
                    "region": e["region"]}
            if e.get("currency"):
                meta["currency"] = e["currency"]
            if e.get("country"):
                meta["country"] = e["country"]
            want, got = markets.currency(t, meta), v.get("currency")
            if got and got != want:
                skipped.append(f"{t}: Yahoo quotes {got}, the bot would assume {want}")
                continue
            added[t] = meta
    print("\n".join(report))
    print(f"\nAdding {len(added)} stocks; skipped {len(skipped)}:")
    for s in skipped:
        print("  " + s)
    if args.dry_run:
        return
    # longName is cleaner than shortName for most foreign listings, but drop legal suffixes
    for t, m in added.items():
        long = (infos[t].get("longName") or "").strip()
        if long and len(long) <= 40:
            m["name"] = long
        for suffix in (" Inc.", " Ltd.", " Limited", " plc", " PLC", " AG", " SE", " S.A.", " N.V.", " A/S", " ASA", " AB (publ)",
                       " Co., Ltd.", " Corporation", " Holdings", " Group"):
            if m["name"].endswith(suffix) and len(m["name"]) > len(suffix) + 3:
                m["name"] = m["name"][: -len(suffix)].rstrip(" ,")
        have[t] = m
    uni["_note"] = uni.get("_note", "") if "add-on" in uni.get("_note", "") else (
        uni.get("_note", "") + " Europe/Asia/Africa add-on: the biggest stocks per region that Saxo lists, appended by "
        "scripts/build_universe.py from config/universe_candidates.json (entries carry a \"region\").").strip()
    uni_path.write_text(json.dumps(uni, indent=1, ensure_ascii=False) + "\n")
    print(f"config/universe.json now has {len(have)} stocks")


if __name__ == "__main__":
    main()
