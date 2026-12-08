"""Month-over-month / year-over-year comparison and target achievement."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from .aggregate import MonthlyTotal


@dataclass(frozen=True)
class MonthComparison:
    month: str
    amount: Decimal
    mom_change: Decimal | None
    mom_rate: Decimal | None
    yoy_change: Decimal | None
    yoy_rate: Decimal | None


@dataclass(frozen=True)
class Achievement:
    key: str
    actual: Decimal
    target: Decimal
    rate: Decimal | None
    gap: Decimal


def _shift_month(month: str, delta_months: int) -> str:
    year = int(month[:4])
    mon = int(month[5:7])
    total = (year * 12 + (mon - 1)) + delta_months
    new_year, new_mon = divmod(total, 12)
    return f"{new_year:04d}-{new_mon + 1:02d}"


def _rate(current: Decimal, base: Decimal) -> Decimal | None:
    if base == 0:
        return None
    return ((current - base) / base).quantize(Decimal("0.0001"))


def compare_months(monthly: list[MonthlyTotal]) -> list[MonthComparison]:
    by_month = {item.month: item.amount for item in monthly}
    results: list[MonthComparison] = []
    for item in sorted(monthly, key=lambda entry: entry.month):
        prev_month = _shift_month(item.month, -1)
        last_year_month = _shift_month(item.month, -12)
        mom_change: Decimal | None = None
        mom_rate: Decimal | None = None
        if prev_month in by_month:
            base = by_month[prev_month]
            mom_change = item.amount - base
            mom_rate = _rate(item.amount, base)
        yoy_change: Decimal | None = None
        yoy_rate: Decimal | None = None
        if last_year_month in by_month:
            base = by_month[last_year_month]
            yoy_change = item.amount - base
            yoy_rate = _rate(item.amount, base)
        results.append(
            MonthComparison(
                month=item.month,
                amount=item.amount,
                mom_change=mom_change,
                mom_rate=mom_rate,
                yoy_change=yoy_change,
                yoy_rate=yoy_rate,
            )
        )
    return results


def compute_achievement(actual_by_key: dict[str, Decimal], targets: dict[str, Decimal]) -> list[Achievement]:
    keys = sorted(set(actual_by_key) | set(targets))
    results: list[Achievement] = []
    for key in keys:
        actual = actual_by_key.get(key, Decimal("0.00"))
        target = targets.get(key, Decimal("0.00"))
        rate: Decimal | None
        if target == 0:
            rate = None
        else:
            rate = (actual / target).quantize(Decimal("0.0001"))
        results.append(Achievement(key=key, actual=actual, target=target, rate=rate, gap=target - actual))
    results.sort(key=lambda item: (-item.actual, item.key))
    return results
