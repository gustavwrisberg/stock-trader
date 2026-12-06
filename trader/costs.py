"""What a trade really costs a Danish investor (see config/broker.json).

All amounts returned in DKK. A buy of a foreign stock paid from a DKK account costs:
  commission  max(pct x value, the exchange's minimum) charged in the trading currency and converted
  FX fee      the broker's spread on converting DKK -> USD (and back on a sale)
  slippage    paying a little above/below the quoted open on a market order
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, Optional


@dataclass
class CostModel:
    commission_pct: float
    commission_min_usd: float
    etf_commission_pct: float
    etf_commission_min_eur: float
    fx_fee_pct: float
    slippage_pct: float
    whole_shares: bool
    withholding_pct: float
    tax_pct: float
    commission_min_dkk: float = 0.0  # banks that set the minimum in kroner (e.g. 29 kr)
    commission_min: Optional[Dict[str, float]] = None  # minimum per trading currency, e.g. {"EUR": 3, "GBP": 3}
    withholding_by_country: Optional[Dict[str, float]] = None  # dividend tax kept at source, as fractions

    @classmethod
    def from_config(cls, b: Dict[str, Any]) -> "CostModel":
        return cls(
            commission_pct=b["stock_commission_pct"] / 100,
            commission_min_usd=b.get("stock_commission_min_usd", 0.0),
            etf_commission_pct=b["etf_commission_pct"] / 100,
            etf_commission_min_eur=b["etf_commission_min_eur"],
            fx_fee_pct=b["fx_fee_pct"] / 100,
            slippage_pct=b["slippage_pct"] / 100,
            whole_shares=b.get("whole_shares_only", True),
            withholding_pct=b["us_dividend_withholding_pct"] / 100,
            tax_pct=b["ask_tax_pct"] / 100,
            commission_min_dkk=b.get("stock_commission_min_dkk", 0.0),
            commission_min=b.get("stock_commission_min"),
            withholding_by_country={k: v / 100 for k, v in b.get("dividend_withholding_pct", {}).items()
                                    if not k.startswith("_")} or None,
        )

    def fx_pct(self, ccy: str) -> float:
        return 0.0 if ccy == "DKK" else self.fx_fee_pct

    def min_commission_dkk(self, ccy: str, fx_dkk: float, eur_dkk: float) -> float:
        """The exchange's minimum commission in DKK. fx_dkk is DKK per price unit (per penny for GBp)."""
        from trader.markets import major as _major, unit_scale
        major = _major(ccy)
        per_major = fx_dkk / unit_scale(ccy)
        if self.commission_min and major in self.commission_min:
            m = self.commission_min[major] * per_major
        elif ccy == "USD":
            m = self.commission_min_usd * per_major
        else:
            m = self.etf_commission_min_eur * eur_dkk
        return max(m, self.commission_min_dkk)

    def withholding_for(self, country: str) -> float:
        if self.withholding_by_country and country in self.withholding_by_country:
            return self.withholding_by_country[country]
        return self.withholding_pct  # the US rate is the default

    def commission_local(self, value_local: float, ccy: str, fx_dkk: float, eur_dkk: float) -> float:
        """Commission in DKK: a percentage of the trade with the exchange's minimum."""
        pct = self.commission_pct if (ccy != "EUR" or self.commission_min) else self.etf_commission_pct
        return max(pct * value_local * fx_dkk, self.min_commission_dkk(ccy, fx_dkk, eur_dkk))

    def fill_price(self, price: float, side: int) -> float:
        """side +1 buy, -1 sell: market orders fill slightly worse than the quote."""
        return price * (1 + side * self.slippage_pct)

    def buy_receipt(self, price: float, shares: float, ccy: str, fx_ccy_dkk: float, eur_dkk: float) -> Dict[str, float]:
        """Exact cost in DKK of buying `shares` at a quoted price, everything included."""
        px = self.fill_price(price, +1)
        gross = shares * px * fx_ccy_dkk
        fx_fee = gross * self.fx_pct(ccy)
        comm = self.commission_local(shares * px, ccy, fx_ccy_dkk, eur_dkk) * (1 + self.fx_pct(ccy))
        return {"shares": shares, "price": px, "gross": gross, "fx_fee": fx_fee, "commission": comm,
                "slippage": shares * (px - price) * fx_ccy_dkk, "total": gross + fx_fee + comm}

    def buy(self, price: float, cash_dkk: float, budget_dkk: float, ccy: str, fx_ccy_dkk: float,
            eur_dkk: float) -> Dict[str, float]:
        """Largest whole-share buy within min(budget, cash), all costs included. Returns {} if none."""
        px = self.fill_price(price, +1)
        spend_cap = min(budget_dkk, cash_dkk)
        # cost per share in DKK incl. FX fee; commission handled after sizing
        per_share = px * fx_ccy_dkk * (1 + self.fx_pct(ccy))
        shares = spend_cap / per_share
        shares = math.floor(shares) if self.whole_shares else shares
        while shares > 0:
            gross = shares * px * fx_ccy_dkk
            fx_fee = gross * self.fx_pct(ccy)
            comm = self.commission_local(shares * px, ccy, fx_ccy_dkk, eur_dkk) * (1 + self.fx_pct(ccy))
            total = gross + fx_fee + comm
            if total <= spend_cap + 1e-9:
                return {"shares": shares, "price": px, "gross": gross, "fx_fee": fx_fee, "commission": comm,
                        "slippage": shares * (px - price) * fx_ccy_dkk, "total": total}
            shares = shares - 1 if self.whole_shares else shares * (spend_cap / total) * 0.999
        return {}

    def sell(self, price: float, shares: float, ccy: str, fx_ccy_dkk: float, eur_dkk: float) -> Dict[str, float]:
        px = self.fill_price(price, -1)
        gross = shares * px * fx_ccy_dkk
        fx_fee = gross * self.fx_pct(ccy)
        comm = self.commission_local(shares * px, ccy, fx_ccy_dkk, eur_dkk) * (1 + self.fx_pct(ccy))
        return {"shares": shares, "price": px, "gross": gross, "fx_fee": fx_fee, "commission": comm,
                "slippage": shares * (price - px) * fx_ccy_dkk, "total": gross - fx_fee - comm}

    def dividend(self, amount_ccy: float, fx_ccy_dkk: float, country: str = "US", ccy: str = "USD") -> Dict[str, float]:
        gross = amount_ccy * fx_ccy_dkk
        wht = gross * self.withholding_for(country)
        fx_fee = (gross - wht) * self.fx_pct(ccy)
        return {"gross": gross, "withholding": wht, "fx_fee": fx_fee, "net": gross - wht - fx_fee}


def ask_tax(year_gain: float, loss_carry: float, rate: float) -> tuple:
    """Aktiesparekonto: 17% of the year's gain (mark-to-market). Losses carry forward.
    Returns (tax, new_loss_carry)."""
    taxable = year_gain - loss_carry
    if taxable <= 0:
        return 0.0, -taxable
    return taxable * rate, 0.0
