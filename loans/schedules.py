from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from dateutil.relativedelta import relativedelta

ROUND = ROUND_HALF_UP


def parse_periodicity(s: str):
    num = int(s[:-1])
    unit = s[-1]
    return num, unit


def add_period_to_date(d: date, periodicity: str):
    num, unit = parse_periodicity(periodicity)
    if unit == "d":
        return d + relativedelta(days=num)
    if unit == "w":
        return d + relativedelta(weeks=num)
    if unit == "m":
        return d + relativedelta(months=num)
    raise ValueError("Unknown period unit")


def period_length_fraction(periodicity: str) -> Decimal:
    num, unit = parse_periodicity(periodicity)
    if unit == "d":
        return Decimal(num) / Decimal(365)
    if unit == "w":
        return Decimal(num) / Decimal(52)
    if unit == "m":
        return Decimal(num) / Decimal(12)
    raise ValueError("Unknown period unit")


def rate_per_period(annual_rate: Decimal, periodicity: str) -> Decimal:
    l = period_length_fraction(periodicity)
    return (annual_rate * l).quantize(Decimal("0.0000000001"))


def generate_schedule(P, annual_r, start_date, n, periodicity):
    P = Decimal(P)
    annual_r = Decimal(annual_r)
    i = rate_per_period(annual_r, periodicity)

    schedule = []
    outstanding = P
    d = start_date

    if i == 0:
        principal_per = (P / Decimal(n)).quantize(Decimal("0.01"), rounding=ROUND)
        for k in range(1, n + 1):
            interest = Decimal("0.00")
            principal = principal_per
            if k == n:
                principal = (outstanding).quantize(Decimal("0.01"), rounding=ROUND)
            schedule.append(
                {
                    "id": k,
                    "date": d,
                    "outstanding_before": outstanding.quantize(Decimal("0.01"), rounding=ROUND),
                    "principal": principal,
                    "interest": interest,
                }
            )
            outstanding = (outstanding - principal).quantize(Decimal("0.01"), rounding=ROUND)
            d = add_period_to_date(d, periodicity)
        return schedule

    one_plus_i_pow_minus_n = (Decimal(1) + i) ** Decimal(-n)
    EMI = (i * P) / (Decimal(1) - one_plus_i_pow_minus_n)
    EMI = EMI.quantize(Decimal("0.01"), rounding=ROUND)

    for k in range(1, n + 1):
        interest = (outstanding * i).quantize(Decimal("0.01"), rounding=ROUND)
        principal = (EMI - interest).quantize(Decimal("0.01"), rounding=ROUND)

        if k == n:
            principal = (outstanding).quantize(Decimal("0.01"), rounding=ROUND)
            interest = (EMI - principal).quantize(Decimal("0.01"), rounding=ROUND)

        schedule.append(
            {
                "id": k,
                "date": d,
                "outstanding_before": outstanding.quantize(Decimal("0.01"), rounding=ROUND),
                "principal": principal,
                "interest": interest,
            }
        )
        outstanding = (outstanding - principal).quantize(Decimal("0.01"), rounding=ROUND)
        d = add_period_to_date(d, periodicity)

    return schedule