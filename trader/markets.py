"""Where each stock trades: currency, country (for dividend tax) and its Saxo exchange codes.

Tickers are Yahoo Finance symbols. The suffix tells the exchange; no suffix means a US listing in USD.
London prices are quoted in pence ("GBp"), so a pence price converts at GBP/DKK divided by 100.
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
}
US_EXCHANGES = ["xnas", "xnys", "arcx", "bats", "xase"]

# Yahoo FX symbols quoting 1 unit of the currency in DKK
FX_SYMBOL = {"USD": "DKK=X", "EUR": "EURDKK=X", "GBP": "GBPDKK=X", "CHF": "CHFDKK=X", "SEK": "SEKDKK=X"}
PEGGED = {"EUR": 7.46}  # DKK is pegged to EUR: fallback if the feed has a gap


def _split(ticker: str) -> Tuple[str, Optional[str]]:
    for suf in SUFFIX:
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
    """The currency an FX rate is quoted for: pence trade as GBp but convert as GBP."""
    return "GBP" if ccy == "GBp" else ccy


def unit_scale(ccy: str) -> float:
    return 0.01 if ccy == "GBp" else 1.0


def fx_symbols(currencies) -> List[str]:
    out = []
    for c in sorted({major(c) for c in currencies} - {"DKK"}):
        if c not in FX_SYMBOL:
            raise SystemExit(f"No FX rate known for {c}; add it to trader/markets.py FX_SYMBOL")
        out.append(FX_SYMBOL[c])
    return out


def saxo_lookup(ticker: str) -> Tuple[str, List[str]]:
    """(symbol as Saxo writes it, allowed exchange codes). 'BRK-B' -> 'BRK.B' on a US exchange; 'MC.PA' -> 'MC' on xpar."""
    base, suf = _split(ticker)
    if suf:
        return base.replace("-", ".").upper(), SUFFIX[suf][2]
    return ticker.replace("-", ".").upper(), US_EXCHANGES
