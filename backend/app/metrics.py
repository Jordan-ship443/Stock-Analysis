"""Pure functions for the Peter Lynch style valuation metrics.

Kept free of any network or database code so they are easy to unit test.

Definitions
-----------
Growth rate (1 yr, %) = (Ending Net Income - Beginning Net Income) / Beginning Net Income * 100
P/E                   = Price / Earnings per share (trailing twelve months)
PEG                   = P/E / Growth rate

Peter Lynch looked for companies whose P/E is *lower* than their growth rate.
That is the same as PEG < 1:
    PEG < 1   -> growth outpaces the price you pay (attractive)
    PEG 1-2   -> roughly fairly valued
    PEG > 2   -> expensive relative to growth
"""

from __future__ import annotations

import math
from typing import Optional


def _is_number(value) -> bool:
    if value is None or isinstance(value, bool):
        return False
    try:
        return not math.isnan(float(value)) and not math.isinf(float(value))
    except (TypeError, ValueError):
        return False


def growth_rate(beginning: Optional[float], ending: Optional[float]) -> Optional[float]:
    """1-year growth rate in percent.

    Returns None when the result would be meaningless: missing data, or a
    beginning value that is zero or negative (growth off a loss is undefined).
    """
    if not _is_number(beginning) or not _is_number(ending):
        return None
    beginning, ending = float(beginning), float(ending)
    if beginning <= 0:
        return None
    return round((ending - beginning) / beginning * 100, 2)


def pe_ratio(
    trailing_pe: Optional[float] = None,
    price: Optional[float] = None,
    eps: Optional[float] = None,
) -> Optional[float]:
    """P/E ratio. Uses the provider's trailing P/E, or computes price / EPS.

    A company with zero or negative earnings has no meaningful P/E, so None.
    """
    if _is_number(trailing_pe) and float(trailing_pe) > 0:
        return round(float(trailing_pe), 2)
    if _is_number(price) and _is_number(eps) and float(eps) > 0:
        return round(float(price) / float(eps), 2)
    return None


def peg_ratio(pe: Optional[float], growth: Optional[float]) -> Optional[float]:
    """PEG = P/E divided by growth rate (in percent).

    Only defined for a positive P/E and positive growth.
    """
    if not _is_number(pe) or not _is_number(growth):
        return None
    pe, growth = float(pe), float(growth)
    if pe <= 0 or growth <= 0:
        return None
    return round(pe / growth, 2)


def lynch_verdict(pe: Optional[float], growth: Optional[float], peg: Optional[float]) -> dict:
    """Summarise the metrics into a label the UI can show.

    Returns {"label": str, "rating": "good"|"fair"|"poor"|"unknown",
             "pe_below_growth": bool | None}
    """
    pe_below_growth = None
    if _is_number(pe) and _is_number(growth):
        pe_below_growth = float(pe) < float(growth)

    if peg is None:
        if _is_number(growth) and float(growth) <= 0:
            return {
                "label": "Earnings shrinking - PEG not meaningful",
                "rating": "poor",
                "pe_below_growth": pe_below_growth,
            }
        return {
            "label": "Not enough data to judge",
            "rating": "unknown",
            "pe_below_growth": pe_below_growth,
        }
    if peg < 1:
        return {
            "label": "Lynch buy zone: P/E below growth (PEG < 1)",
            "rating": "good",
            "pe_below_growth": pe_below_growth,
        }
    if peg <= 2:
        return {
            "label": "Fairly valued (PEG 1-2)",
            "rating": "fair",
            "pe_below_growth": pe_below_growth,
        }
    return {
        "label": "Expensive relative to growth (PEG > 2)",
        "rating": "poor",
        "pe_below_growth": pe_below_growth,
    }


def compute_metrics(
    net_income_beginning: Optional[float],
    net_income_ending: Optional[float],
    trailing_pe: Optional[float] = None,
    price: Optional[float] = None,
    eps: Optional[float] = None,
) -> dict:
    """Compute every metric at once."""
    growth = growth_rate(net_income_beginning, net_income_ending)
    pe = pe_ratio(trailing_pe, price, eps)
    peg = peg_ratio(pe, growth)
    return {
        "growthRate": growth,
        "peRatio": pe,
        "peg": peg,
        "verdict": lynch_verdict(pe, growth, peg),
    }
