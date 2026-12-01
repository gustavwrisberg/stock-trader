"""Point-in-time annual statements from SEC EDGAR, in the shape trader/fundamentals.py expects.

EDGAR's "company facts" API holds every number a company has filed in XBRL (US companies' 10-K since
about 2009; foreign companies' 20-F and 40-F since about 2018), each with the date it was filed. For
any past date we keep only the numbers filed before that date, so a backtest sees what an investor
could have known then -- including the original numbers, before any later restatement.

Coverage: companies listed in the US. Stocks listed only in Europe (SAP.DE, NESN.SW...) do not file
with the SEC and are not covered.

    from edgar import Company
    co = Company.load("AAPL")          # downloads once, caches under research/.cache/edgar/
    frames = co.frames_as_of("2016-04-01")   # yfinance-style DataFrame, newest fiscal year first
"""
from __future__ import annotations

import gzip
import json
import os
import time
from bisect import bisect_right
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd

CACHE = Path(__file__).resolve().parent / ".cache" / "edgar"
# SEC asks every automated client to identify itself as "Name email" and refuses (403) anything else.
# The contact comes from the SEC_USER_AGENT repo secret, e.g. "Your Name you@example.com".
UA = os.getenv("SEC_USER_AGENT") or "Gustav Wrisberg 71879432+gustavwrisberg@users.noreply.github.com"
ANNUAL_FORMS = {"10-K", "10-K/A", "10-KT", "20-F", "20-F/A", "40-F", "40-F/A"}
YEARS = 4  # the live bot sees about four fiscal years from Yahoo; give the backtest the same depth

# Row label used by trader/fundamentals.py -> XBRL tags, first match per fiscal year wins.
# "-" in front of a tag flips its sign (capex is reported as a positive payment in XBRL, negative in Yahoo).
TAGS: Dict[str, List[str]] = {
    "Total Revenue": ["us-gaap:Revenues", "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax",
                      "us-gaap:RevenueFromContractWithCustomerIncludingAssessedTax", "us-gaap:SalesRevenueNet",
                      "us-gaap:SalesRevenueGoodsNet", "ifrs-full:Revenue", "ifrs-full:RevenueFromContractsWithCustomers"],
    "Gross Profit": ["us-gaap:GrossProfit", "ifrs-full:GrossProfit"],
    "Operating Income": ["us-gaap:OperatingIncomeLoss", "ifrs-full:ProfitLossFromOperatingActivities"],
    "_D&A": ["us-gaap:DepreciationDepletionAndAmortization", "us-gaap:DepreciationAndAmortization",
             "us-gaap:DepreciationAmortizationAndAccretionNet", "us-gaap:Depreciation",
             "ifrs-full:DepreciationAndAmortisationExpense",
             "ifrs-full:DepreciationAmortisationAndImpairmentLossReversalOfImpairmentLossRecognisedInProfitOrLoss"],
    "Net Income Common Stockholders": ["us-gaap:NetIncomeLossAvailableToCommonStockholdersBasic", "us-gaap:NetIncomeLoss",
                                       "us-gaap:ProfitLoss", "ifrs-full:ProfitLossAttributableToOwnersOfParent",
                                       "ifrs-full:ProfitLoss"],
    "Pretax Income": ["us-gaap:IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
                      "us-gaap:IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments",
                      "us-gaap:IncomeLossFromContinuingOperationsBeforeIncomeTaxesDomestic", "ifrs-full:ProfitLossBeforeTax"],
    "Tax Provision": ["us-gaap:IncomeTaxExpenseBenefit", "ifrs-full:IncomeTaxExpenseContinuingOperations"],
    "Interest Expense": ["us-gaap:InterestExpense", "us-gaap:InterestExpenseNonoperating", "us-gaap:InterestExpenseDebt",
                         "ifrs-full:FinanceCosts", "ifrs-full:InterestExpense"],
    "Diluted EPS": ["us-gaap:EarningsPerShareDiluted", "us-gaap:EarningsPerShareBasic",
                    "ifrs-full:DilutedEarningsLossPerShare", "ifrs-full:BasicEarningsLossPerShare"],
    "Diluted Average Shares": ["us-gaap:WeightedAverageNumberOfDilutedSharesOutstanding",
                               "us-gaap:WeightedAverageNumberOfSharesOutstandingBasic",
                               "ifrs-full:AdjustedWeightedAverageShares", "ifrs-full:WeightedAverageShares"],
    "Total Assets": ["us-gaap:Assets", "ifrs-full:Assets"],
    "Current Assets": ["us-gaap:AssetsCurrent", "ifrs-full:CurrentAssets"],
    "Current Liabilities": ["us-gaap:LiabilitiesCurrent", "ifrs-full:CurrentLiabilities"],
    "Stockholders Equity": ["us-gaap:StockholdersEquity",
                            "us-gaap:StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
                            "ifrs-full:EquityAttributableToOwnersOfParent", "ifrs-full:Equity"],
    "_LTD": ["us-gaap:LongTermDebt", "us-gaap:LongTermDebtNoncurrent", "us-gaap:LongTermDebtAndCapitalLeaseObligations",
             "ifrs-full:NoncurrentPortionOfNoncurrentBorrowings", "ifrs-full:LongtermBorrowings", "ifrs-full:Borrowings"],
    "_LTD_current": ["us-gaap:LongTermDebtCurrent", "us-gaap:LongTermDebtAndCapitalLeaseObligationsCurrent",
                     "ifrs-full:CurrentPortionOfNoncurrentBorrowings"],
    "_STD": ["us-gaap:ShortTermBorrowings", "us-gaap:CommercialPaper", "us-gaap:DebtCurrent",
             "ifrs-full:ShorttermBorrowings", "ifrs-full:CurrentBorrowings"],
    "_Cash": ["us-gaap:CashAndCashEquivalentsAtCarryingValue",
              "us-gaap:CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents", "us-gaap:Cash",
              "ifrs-full:CashAndCashEquivalents"],
    "_STI": ["us-gaap:ShortTermInvestments", "us-gaap:MarketableSecuritiesCurrent",
             "us-gaap:AvailableForSaleSecuritiesDebtSecuritiesCurrent", "ifrs-full:CurrentInvestments"],
    "Accounts Receivable": ["us-gaap:AccountsReceivableNetCurrent", "ifrs-full:TradeAndOtherCurrentReceivables"],
    "Ordinary Shares Number": ["us-gaap:CommonStockSharesOutstanding", "ifrs-full:NumberOfSharesOutstanding"],
    "Operating Cash Flow": ["us-gaap:NetCashProvidedByUsedInOperatingActivities",
                            "us-gaap:NetCashProvidedByUsedInOperatingActivitiesContinuingOperations",
                            "ifrs-full:CashFlowsFromUsedInOperatingActivities"],
    "Capital Expenditure": ["-us-gaap:PaymentsToAcquirePropertyPlantAndEquipment", "-us-gaap:PaymentsToAcquireProductiveAssets",
                            "-ifrs-full:PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities",
                            "-ifrs-full:PurchaseOfPropertyPlantAndEquipment"],
}
DURATION = {"Total Revenue", "Gross Profit", "Operating Income", "_D&A", "Net Income Common Stockholders",
            "Pretax Income", "Tax Provision", "Interest Expense", "Diluted EPS", "Diluted Average Shares",
            "Operating Cash Flow", "Capital Expenditure"}


def _get(url: str, session) -> dict:
    for attempt in range(5):
        r = session.get(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip, deflate"}, timeout=60)
        if r.status_code == 200:
            return r.json()
        if r.status_code == 404:
            raise KeyError(url)
        print(f"  SEC {r.status_code} for {url}: {r.text[:160]!r}")
        time.sleep(1.5 * (attempt + 1))  # SEC allows 10 requests a second; back off on 429/5xx
    r.raise_for_status()
    return {}


_session = None
_cik: Optional[Dict[str, int]] = None


def _http():
    global _session
    if _session is None:
        import requests
        _session = requests.Session()
    return _session


# SEC's ticker list lives on www.sec.gov, which refuses some cloud servers (GitHub's included). These IDs
# are the fallback; every one is checked against the company name EDGAR returns before it is used.
KNOWN_CIK = {
    "AAPL": 320193, "MSFT": 789019, "GOOGL": 1652044, "META": 1326801, "ORCL": 1341439, "CRM": 1108524,
    "ADBE": 796343, "NVDA": 1045810, "AVGO": 1730168, "TSM": 1046179, "ASML": 937966, "AMZN": 1018724,
    "COST": 909832, "WMT": 104169, "NVO": 353278, "LLY": 59478, "JNJ": 200406, "ABBV": 1551152, "JPM": 19617,
    "V": 1403161, "MA": 1141391, "BRK-B": 1067983, "BN": 1001085, "SHEL": 1306965, "XOM": 34088, "KO": 21344,
    "PG": 80424, "MCD": 63908, "GE": 40545, "CAT": 18230, "NEE": 753308, "TM": 1094517, "TSLA": 1318605,
    "UNP": 100885, "WM": 823768, "LIN": 1707925, "BHP": 811809, "ACN": 1467373, "BABA": 1577552,
    "PDD": 1737806, "JD": 1549802, "BIDU": 1329099, "NTES": 1110646, "TCOM": 1269238, "YUMC": 1673358,
    "SONY": 313838, "MUFG": 67088, "SMFG": 1022837, "MFG": 1335730, "HMC": 715153, "INFY": 1067491,
    "HDB": 1144967, "IBN": 1103838, "RDY": 1135951, "SE": 1703399, "CPNG": 1834584, "KB": 1445930,
    "CHT": 1132332, "RY": 1000275, "SHOP": 1594805, "CNQ": 1017413, "CP": 16875, "NU": 1691493,
}


def cik_source(ticker: str) -> str:
    t = ticker.upper()
    return "sec" if _cik and (_cik.get(t) or _cik.get(t.replace("-", ".")) or _cik.get(t.replace("-", ""))) else "fallback"


def cik_for(ticker: str) -> Optional[int]:
    global _cik
    t = ticker.upper()
    if _cik is None:
        CACHE.mkdir(parents=True, exist_ok=True)
        f = CACHE / "company_tickers.json"
        _cik = {}
        try:
            if not f.exists():
                f.write_text(json.dumps(_get("https://www.sec.gov/files/company_tickers.json", _http())))
            _cik = {v["ticker"].upper(): int(v["cik_str"]) for v in json.loads(f.read_text()).values()}
        except Exception as exc:
            print(f"  SEC ticker list unavailable ({type(exc).__name__}); using search and the built-in IDs")
    hit = _cik.get(t) or _cik.get(t.replace("-", ".")) or _cik.get(t.replace("-", ""))
    if hit:
        return hit
    try:  # EDGAR's search box service
        r = _get(f"https://efts.sec.gov/LATEST/search-index?keysTyped={t}", _http())
        for h in r.get("hits", {}).get("hits", []):
            src = h.get("_source", {})
            if t in [x.upper() for x in src.get("tickers", "").replace(",", " ").split()]:
                return int(h["_id"])
    except Exception:
        pass
    return KNOWN_CIK.get(t)


def _raw_facts(cik: int) -> dict:
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / f"CIK{cik:010d}.json.gz"
    if f.exists():
        return json.loads(gzip.decompress(f.read_bytes()))
    time.sleep(0.12)
    data = _get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json", _http())
    f.write_bytes(gzip.compress(json.dumps(data).encode()))
    return data


class Company:
    """One company's annual XBRL facts, indexed for point-in-time lookups."""

    def __init__(self, ticker: str, facts: dict):
        self.ticker = ticker
        self.name = facts.get("entityName", ticker)
        f = facts.get("facts", {})
        self.currency = self._reporting_currency(f)
        # rows[label][tag] = {end: [(filed, value, start), ...] sorted by filed}
        self.rows: Dict[str, Dict[str, Dict[str, list]]] = {}
        for label, tags in TAGS.items():
            per_tag = {}
            for spec in tags:
                sign = -1.0 if spec.startswith("-") else 1.0
                ns, name = spec.lstrip("-").split(":")
                units = f.get(ns, {}).get(name, {}).get("units", {})
                unit = ("shares" if "Shares" in label or label == "Ordinary Shares Number"
                        else f"{self.currency}/shares" if label == "Diluted EPS" else self.currency)
                by_end: Dict[str, list] = {}
                for x in units.get(unit, []):
                    if x.get("form") not in ANNUAL_FORMS or "filed" not in x or "end" not in x:
                        continue
                    if label in DURATION:
                        if "start" not in x:
                            continue
                        days = (pd.Timestamp(x["end"]) - pd.Timestamp(x["start"])).days
                        if not 330 <= days <= 400:
                            continue
                    by_end.setdefault(x["end"], []).append((x["filed"], sign * float(x["val"])))
                for v in by_end.values():
                    v.sort()
                if by_end:
                    per_tag[spec] = by_end
            self.rows[label] = per_tag
        filed = sorted({fl for tags in self.rows.values() for ends in tags.values() for v in ends.values() for fl, _ in v})
        self.first_filed = filed[0] if filed else None

    @staticmethod
    def _reporting_currency(f: dict) -> str:
        count: Dict[str, int] = {}
        for ns in ("us-gaap", "ifrs-full"):
            for tag in ("Assets", "Revenues", "Revenue", "NetIncomeLoss", "ProfitLoss"):
                for unit, xs in f.get(ns, {}).get(tag, {}).get("units", {}).items():
                    if len(unit) == 3 and unit.isupper():
                        count[unit] = count.get(unit, 0) + len(xs)
        return max(count, key=count.get) if count else "USD"

    @classmethod
    def load(cls, ticker: str, expect_name: Optional[str] = None) -> Optional["Company"]:
        """expect_name: the company name we know it by; if EDGAR's name shares no word with it, the ID
        is wrong and the company is skipped rather than scored on someone else's accounts."""
        cik = cik_for(ticker)
        if cik is None:
            return None
        try:
            facts = _raw_facts(cik)
        except KeyError:
            return None
        if expect_name and cik_source(ticker) != "sec" and not _same_company(expect_name, facts.get("entityName", "")):
            print(f"  {ticker}: EDGAR ID {cik} is '{facts.get('entityName')}', not '{expect_name}' -- skipped")
            return None
        co = cls(ticker, facts)
        if not co.first_filed:  # say why, so a gap in the tag list can be fixed
            f = facts.get("facts", {})
            ni = f.get("us-gaap", {}).get("NetIncomeLoss", {}).get("units", {})
            forms = sorted({x.get("form") for xs in ni.values() for x in xs})
            print(f"  {ticker}: no usable annual figures; namespaces {list(f)}, currency {co.currency}, "
                  f"NetIncomeLoss units {list(ni)} forms {forms[:8]}")
        return co

    def _value(self, label: str, end: str, as_of: str, with_tag: bool = False):
        for tag, ends in self.rows.get(label, {}).items():
            hist = ends.get(end)
            if not hist:
                continue
            i = bisect_right([fl for fl, _ in hist], as_of)
            if i:
                v = hist[i - 1][1]  # the latest number filed on or before as_of
                return (v, tag) if with_tag else v
        return (None, None) if with_tag else None

    def fiscal_years(self, as_of: str) -> List[str]:
        """Fiscal-year end dates with an annual income figure filed by as_of, newest first."""
        ends = set()
        for label in ("Net Income Common Stockholders", "Total Revenue"):
            for per_end in self.rows.get(label, {}).values():
                for end, hist in per_end.items():
                    if hist[0][0] <= as_of:
                        ends.add(end)
        # drop ends a few days apart (52/53-week years filed under two tags): keep the latest
        out: List[str] = []
        for e in sorted(ends, reverse=True):
            if not out or (pd.Timestamp(out[-1]) - pd.Timestamp(e)).days > 300:
                out.append(e)
        return out

    def last_filed(self, as_of: str) -> Optional[str]:
        """Filing date of the newest annual report available on as_of."""
        best = None
        for label in ("Net Income Common Stockholders", "Total Assets"):
            for per_end in self.rows.get(label, {}).values():
                for hist in per_end.values():
                    for fl, _ in hist:
                        if fl <= as_of and (best is None or fl > best):
                            best = fl
        return best

    def frames_as_of(self, as_of: str, years: int = YEARS) -> Dict[str, pd.DataFrame]:
        """{'income': DataFrame} with yfinance row labels and fiscal-year-end columns, newest first."""
        ends = self.fiscal_years(as_of)[:years]
        if not ends:
            return {}
        data = {}
        for label in TAGS:
            data[label] = [self._value(label, e, as_of) for e in ends]
        df = pd.DataFrame(data, index=[pd.Timestamp(e) for e in ends]).T

        def row(lbl):
            return df.loc[lbl] if lbl in df.index else pd.Series([None] * len(ends), index=df.columns)

        def add(a, b):
            return a.where(b.isna(), a.fillna(0) + b) if b is not None else a

        op, da = row("Operating Income"), row("_D&A")
        df.loc["EBITDA"] = op + da
        # LongTermDebt already includes the part due within a year; the "noncurrent" tags do not
        debt = []
        for e in ends:
            ltd, tag = self._value("_LTD", e, as_of, with_tag=True)
            cur = None if tag in ("us-gaap:LongTermDebt", "ifrs-full:Borrowings") else self._value("_LTD_current", e, as_of)
            std = self._value("_STD", e, as_of)
            parts = [x for x in (ltd, cur, std) if x is not None]
            debt.append(sum(parts) if parts else None)
        df.loc["Total Debt"] = pd.Series(debt, index=df.columns, dtype=float)
        df.loc["Cash Cash Equivalents And Short Term Investments"] = add(row("_Cash"), row("_STI"))
        cfo, capex = row("Operating Cash Flow"), row("Capital Expenditure")
        df.loc["Free Cash Flow"] = cfo + capex
        df = df.drop(index=[i for i in df.index if i.startswith("_")])
        df = df.astype(float)
        return {"income": df}

    def shares_series(self) -> List[tuple]:
        """(filed, diluted average shares for that filing's own fiscal year), oldest first."""
        out = {}
        for per_end in self.rows.get("Diluted Average Shares", {}).values():
            for end, hist in per_end.items():
                for fl, v in hist:
                    if v > 0 and (fl not in out or end > out[fl][0]):
                        out[fl] = (end, v)
        return sorted((fl, v) for fl, (_, v) in out.items())


def _same_company(a: str, b: str) -> bool:
    stop = {"inc", "corp", "corporation", "co", "company", "group", "holdings", "holding", "ltd", "limited", "plc",
            "the", "and", "&", "of", "sa", "nv", "ag", "se", "a/s", "class", "b", "financial", "bank", "de"}
    norm = lambda s: {w.strip(".,()'-") for w in s.lower().replace("-", " ").split()} - stop - {""}
    wa, wb = norm(a), norm(b)
    initials = "".join(w[0] for w in b.lower().replace("-", " ").split() if w[0].isalpha())
    acronym = any(len(x) >= 2 and initials.startswith(x) for x in wa)  # TSMC = Taiwan Semiconductor Manufacturing Co
    return bool(wa & wb) or acronym or any(x[:4] == y[:4] for x in wa for y in wb if len(x) >= 4 and len(y) >= 4)


def split_factors(series: List[tuple]) -> List[tuple]:
    """Share counts in each filing's own basis -> (filed, factor to today's basis), oldest first.

    A jump of more than ~1.8x (or below ~0.55x) between consecutive annual filings is a share split
    or reverse split (or an ADR ratio change), not real issuance: it is rounded to the nearest common
    ratio and taken out, so a share count from 2015 can be compared with today's price.
    """
    if not series:
        return []
    common = [2, 3, 4, 5, 6, 7, 8, 10, 15, 20, 1.5, 1 / 2, 1 / 3, 1 / 4, 1 / 5, 1 / 8, 1 / 10]
    steps = [1.0]
    for (_, a), (_, b) in zip(series, series[1:]):
        r = b / a
        steps.append(min(common, key=lambda c: abs(c - r)) if (r > 1.8 or r < 0.55) else 1.0)
    out, f = [], 1.0
    for i in range(len(series) - 1, -1, -1):  # walk back from today
        out.append((series[i][0], f))
        f *= steps[i]
    return list(reversed(out))
