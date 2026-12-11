"""Pure calculations. Rates are percentages, never summed for compounding."""
from decimal import Decimal, ROUND_HALF_UP
from math import isfinite


def compound(rates):
    factor = Decimal(1)
    for rate in rates:
        if not isfinite(float(rate)) or float(rate) <= -100:
            raise ValueError("Taxa inválida para composição.")
        factor *= 1 + Decimal(str(rate)) / 100
    return factor


def money(value):
    return float(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def simulate(amount, rates):
    inflation = compound(rates)
    original = Decimal(str(amount))
    purchasing_power = original / inflation
    return {
        "amount": money(original),
        "inflation_pct": money((inflation - 1) * 100),
        "purchasing_power": money(purchasing_power),
        "loss": money(original - purchasing_power),
        "equivalent_amount": money(original * inflation),
        "months": len(rates),
    }


def rolling_inflation(points):
    result = []
    for index, point in enumerate(points):
        if index >= 11:
            # The ingestion layer guarantees a continuous monthly sequence.
            rates = [p["value"] for p in points[index - 11:index + 1]]
            result.append({"date": point["date"], "value": money((compound(rates) - 1) * 100)})
    return result
