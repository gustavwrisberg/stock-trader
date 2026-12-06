"""Where each stock trades: currency, country (for dividend tax) and its Saxo exchange codes.

Tickers are Yahoo Finance symbols. The suffix tells the exchange; no suffix means a US listing in USD.
London prices are quoted in pence ("GBp") and Johannesburg prices in cents ("ZAc"), so those convert at
the major currency's DKK rate divided by 100.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

# suffix -> (currency, country, Saxo exchange codes as they appear after ':' in a Saxo symbol)
SUFFIX: Dict[str, Tuple[str, str, List[str]]] = {
    ".DE": ("EUR", "DE", ["xetr"]),
    ".PA": ("EUR", "FR", ["xpar"]),
    ".AS": ("EUR", "NL", ["xams"]),
    ".MI": ("EUR", "IT", ["xmil"]),
    ".MC": ("EUR", "ES", ["xmad"]),
    ".BR": ("EUR", "BE", ["xbru"]),
    ".HE": ("EUR", "FI", ["xhel"]),
    ".L": ("GBp", "GB", ["xlon"]),
    ".SW": ("CHF", "CH", ["xswx", "xvtx"]),
    ".CO": ("DKK", "DK", ["xcse"]),
    ".ST": ("SEK", "SE", ["xsto"]),
    ".OL": ("NOK", "NO", ["xosl"]),
    ".IR": ("EUR", "IE", ["xdub", "xmsm"]),
    ".LS": ("EUR", "PT", ["xlis"]),
    ".VI": ("EUR", "AT", ["xwbo", "xvie"]),
    ".T": ("JPY", "JP", ["xtks"]),
    ".HK": ("HKD", "HK", ["xhkg"]),
    ".SI": ("SGD", "SG", ["xses"]),
    ".SS": ("CNY", "CN", ["xssc", "xshg"]),   # Shanghai A-shares via Stock Connect
    ".SZ": ("CNY", "CN", ["xszc", "xshe"]),   # Shenzhen A-shares via Stock Connect
    ".JO": ("ZAc", "ZA", ["xjse"]),
}
US_EXCHANGES = ["xnas", "xnys", "arcx", "bats", "xase"]

# Yahoo FX symbols quoting 1 unit of the currency in DKK
FX_SYMBOL = {"USD": "DKK=X", "EUR": "EURDKK=X", "GBP": "GBPDKK=X", "CHF": "CHFDKK=X", "SEK": "SEKDKK=X",
             "NOK": "NOKDKK=X", "JPY": "JPYDKK=X", "HKD": "HKDDKK=X", "SGD": "SGDDKK=X", "ZAR": "ZARDKK=X"}
# currencies Yahoo has no direct DKK quote for: DKK per unit = (DKK per USD) / (units per USD)
FX_VIA_USD = {"CNY": "CNY=X"}
# currencies quoted in hundredths of the major unit: (major currency, scale)
MINOR = {"GBp": ("GBP", 0.01), "ZAc": ("ZAR", 0.01)}
PEGGED = {"EUR": 7.46}  # DKK is pegged to EUR: fallback if the feed has a gap


def _split(ticker: str) -> Tuple[str, Optional[str]]:
    for suf in sorted(SUFFIX, key=len, reverse=True):
        if ticker.upper().endswith(suf):
            return ticker[: -len(suf)], suf
    return ticker, None


def currency(ticker: str, meta: Optional[dict] = None) -> str:
    """Trading currency. A universe entry can override it with "currency" (some London lines trade in USD)."""
    if meta and meta.get("currency"):
        return meta["currency"]
    base, suf = _split(ticker)
    return SUFFIX[suf][0] if suf else "USD"


def country(ticker: str, meta: Optional[dict] = None) -> str:
    if meta and meta.get("country"):
        return meta["country"]
    base, suf = _split(ticker)
    return SUFFIX[suf][1] if suf else "US"


def major(ccy: str) -> str:
    """The currency an FX rate is quoted for: pence trade as GBp but convert as GBP (cents: ZAc -> ZAR)."""
    return MINOR[ccy][0] if ccy in MINOR else ccy


def unit_scale(ccy: str) -> float:
    return MINOR[ccy][1] if ccy in MINOR else 1.0


def fx_symbols(currencies) -> List[str]:
    out = []
    for c in sorted({major(c) for c in currencies} - {"DKK"}):
        if c in FX_VIA_USD:
            out += [FX_VIA_USD[c], FX_SYMBOL["USD"]]
            continue
        if c not in FX_SYMBOL:
            raise SystemExit(f"No FX rate known for {c}; add it to trader/markets.py FX_SYMBOL")
        out.append(FX_SYMBOL[c])
    return list(dict.fromkeys(out))


def dkk_rates(close) -> Dict[str, "object"]:
    """DKK per unit of each currency, as forward-filled series, from a frame of closes that holds the
    symbols fx_symbols() asked for. Cross rates through USD for FX_VIA_USD currencies."""
    out = {c: close[sym].ffill() for c, sym in FX_SYMBOL.items() if sym in close}
    for c, sym in FX_VIA_USD.items():
        if sym in close and "USD" in out:
            out[c] = (out["USD"] / close[sym].ffill())
    return out


def saxo_lookup(ticker: str) -> Tuple[str, List[str]]:
    """(symbol as Saxo writes it, allowed exchange codes). 'BRK-B' -> 'BRK.B' on a US exchange; 'MC.PA' -> 'MC' on xpar."""
    base, suf = _split(ticker)
    if suf:
        return base.replace("-", ".").upper(), SUFFIX[suf][2]
    return ticker.replace("-", ".").upper(), US_EXCHANGES


EUROPE = {"GB", "DE", "FR", "NL", "IT", "ES", "BE", "FI", "IE", "CH", "DK", "SE", "NO", "PT", "AT", "LU"}
ASIA = {"JP", "CN", "HK", "TW", "KR", "IN", "SG", "ID", "TH", "MY", "PH"}
AFRICA = {"ZA", "NG", "EG", "MA", "KE", "GH"}


def region(ticker: str, meta: Optional[dict] = None) -> str:
    """Europe, Asia, Africa, Oceania or Americas: a universe entry's "region" wins, else its home country decides."""
    if meta and meta.get("region"):
        return meta["region"]
    c = country(ticker, meta)
    if c in ("AU", "NZ"):
        return "Oceania"
    return "Europe" if c in EUROPE else "Asia" if c in ASIA else "Africa" if c in AFRICA else "Americas"
