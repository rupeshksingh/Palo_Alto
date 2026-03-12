"""
Non-API tools for bid/pricing math. Pure Python—no env keys.
Returns JSON strings. Use for arithmetic only; label outputs as calculated, not quotes.
"""
from __future__ import annotations

import json


def compute_list_minus_discount(list_price: float, discount_percent: float) -> str:
    """Compute discounted price from list price and discount percent—no API.

    WHEN TO USE
    - User or context gives list_price and discount_percent (e.g. 40 = 40% off list).
    - TCO or per-unit pricing after discount; compare scenarios (35% vs 40% vs 42%).

    WHEN NOT TO USE AS TRUTH
    - Does not validate list_price against Palo Alto price lists—state assumption.
    - Does not include subscription renewal, credits, or regional tax—only list × (1 − d%).

    PARAMETERS
    - list_price: Numeric in one currency unit (e.g. 185000 for USD). Must be >= 0.
    - discount_percent: 0–100 inclusive. 40 means customer pays 60% of list.

    RETURNS
    JSON string with list_price, discount_percent, discounted_price, savings.
    On bad input returns {"error": "..."}—correct args and retry.
    """
    if list_price < 0 or discount_percent < 0 or discount_percent > 100:
        return json.dumps({"error": "list_price >= 0 and discount_percent in [0,100] required"})
    factor = 1.0 - (discount_percent / 100.0)
    discounted = round(list_price * factor, 2)
    return json.dumps(
        {
            "list_price": list_price,
            "discount_percent": discount_percent,
            "discounted_price": discounted,
            "savings": round(list_price - discounted, 2),
        },
        ensure_ascii=False,
    )


def learning_credits_from_hardware_spend(hardware_spend: float, credit_percent: float = 1.0) -> str:
    """Estimate learning credit $ from hardware spend using a percentage—benchmark only.

    WHEN TO USE
    - Tender asks for learning credits as % of hardware; typical benchmarks 1–1.5%.
    - Sensitivity check: 1% vs 1.5% on a given hardware_spend.

    WHEN NOT TO USE AS CONTRACTUAL
    - Palo Alto partner programs vary—present as calculated estimate unless user supplies
      official percent from their distributor.

    PARAMETERS
    - hardware_spend: Total hardware $ in same currency (>= 0).
    - credit_percent: Percent of spend credited (default 1.0 = 1%). Use 1.5 for 1.5%.

    RETURNS
    JSON with hardware_spend, credit_percent, learning_credit_value.
    On bad input returns {"error": "..."}.
    """
    if hardware_spend < 0 or credit_percent < 0:
        return json.dumps({"error": "hardware_spend >= 0 and credit_percent >= 0 required"})
    credits = round(hardware_spend * (credit_percent / 100.0), 2)
    return json.dumps(
        {
            "hardware_spend": hardware_spend,
            "credit_percent": credit_percent,
            "learning_credit_value": credits,
        },
        ensure_ascii=False,
    )
