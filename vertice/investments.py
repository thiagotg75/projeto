"""Fixed-rate, gross projections; deposits are made at each month's end."""
from decimal import Decimal, localcontext
from math import isfinite

CENT = Decimal("0.01")


def _number(value, label, maximum, *, currency=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} deve ser um número.")
    if not 0 <= value <= maximum or not isfinite(value):
        raise ValueError(f"{label} deve estar entre 0 e {maximum}.")
    result = Decimal(str(value))
    if currency and result != result.quantize(CENT):
        raise ValueError(f"{label} deve ter no máximo duas casas decimais.")
    return result


def project_investment(payload):
    """Return monthly ledger and yearly aggregates using an effective input rate.

    Cash flows use cents. Internal balances retain Decimal precision; displayed
    interest reconciles rounded balances, so table totals add up to the cent.
    Years are relative to the simulation, not calendar years.
    """
    if not isinstance(payload, dict):
        raise ValueError("Envie um objeto JSON.")
    principal = _number(payload.get("amount"), "Valor inicial", 100000000, currency=True)
    contribution = _number(payload.get("monthly_contribution", 0), "Aporte mensal", 1000000, currency=True)
    months = payload.get("months", 12)
    rate_period = payload.get("rate_period", "annual")
    if type(months) is not int or not 1 <= months <= 360:
        raise ValueError("Prazo deve ser um número inteiro de 1 a 360 meses.")
    if not isinstance(rate_period, str) or rate_period not in {"annual", "monthly"}:
        raise ValueError("Período da taxa deve ser annual ou monthly.")
    rate = _number(payload.get("rate"), "Taxa", 100 if rate_period == "annual" else 10)
    if principal + contribution == 0:
        raise ValueError("Informe um valor inicial ou um aporte mensal maior que zero.")

    with localcontext() as context:
        context.prec = 40
        context.rounding = "ROUND_HALF_UP"
        annual_rate = rate / 100 if rate_period == "annual" else (1 + rate / 100) ** 12 - 1
        monthly_rate = (1 + annual_rate) ** (Decimal(1) / 12) - 1 if rate_period == "annual" else rate / 100
        balance, previous_display = principal, principal
        monthly = []
        for month in range(1, months + 1):
            balance = balance * (1 + monthly_rate) + contribution
            if balance > Decimal("1000000000000"):
                raise ValueError("Saldo projetado acima do limite de R$ 1 trilhão. Reduza o valor, a taxa ou o prazo.")
            displayed = balance.quantize(CENT)
            invested = principal + contribution * month
            monthly.append({
                "month": month,
                "contribution": float(contribution),
                "invested": float(invested),
                "interest": float(displayed - previous_display - contribution),
                "cumulative_interest": float(displayed - invested),
                "balance": float(displayed),
            })
            previous_display = displayed

        yearly = []
        for start in range(0, months, 12):
            rows = monthly[start:start + 12]
            previous = Decimal(str(monthly[start - 1]["balance"])) if start else principal
            final = Decimal(str(rows[-1]["balance"]))
            deposits = contribution * len(rows)
            yearly.append({
                "year": start // 12 + 1,
                "months": len(rows),
                "contributions": float(deposits),
                "interest": float(final - previous - deposits),
                "invested": rows[-1]["invested"],
                "cumulative_interest": rows[-1]["cumulative_interest"],
                "balance": rows[-1]["balance"],
            })

        return {
            "amount": float(principal), "monthly_contribution": float(contribution),
            "months": months, "rate": float(rate), "rate_period": rate_period,
            "monthly_rate_pct": float(monthly_rate * 100),
            "annual_rate_pct": float(annual_rate * 100),
            "total_invested": monthly[-1]["invested"],
            "total_interest": monthly[-1]["cumulative_interest"],
            "final_balance": monthly[-1]["balance"],
            "first_month_interest": monthly[0]["interest"],
            "first_year_interest": yearly[0]["interest"],
            "first_year_months": yearly[0]["months"],
            "monthly": monthly, "yearly": yearly,
            "assumptions": {
                "rate": "Taxa efetiva constante, informada pelo usuário; não é cotação oficial nem previsão.",
                "contributions": "Aportes no fim de cada mês; começam a render no mês seguinte.",
                "excluded": "Valores brutos, sem impostos, tarifas ou ajuste pela inflação.",
                "rounding": "Precisão decimal interna; juros exibidos conciliam os saldos arredondados a centavos.",
            },
        }
