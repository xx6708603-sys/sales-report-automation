"""Multi-period comparison: MoM / YoY / QoQ growth and rolling windows (v2).

Builds on :func:`sales_report_automation.aggregate.monthly_totals` and adds
quarter-over-quarter growth, rolling 3-month sums, and a generic
growth-rate helper with explicit zero-division semantics:

- base == 0 and current == 0  -> rate 0.0 (no change on an empty base)
- base == 0 and current != 0  -> rate None (undefined, reported as n/a)
- otherwise                   -> (current - base) / base
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from .aggregate import MonthlyTotal
from .compare import _shift_month

ZERO = Decimal("0.00")


def growth_rate(current: Decimal, base: Decimal) -> Decimal | None:
    """Safe growth rate; None when the base is zero and current is not."""
    if base == 0:
        return Decimal("0.0000") if current == 0 else None
    return ((current - base) / base).quantize(Decimal("0.0001"))


def growth_change(current: Decimal, base: Decimal) -> Decimal:
    """Absolute change current - base (always defined)."""
    return current - base


@dataclass(frozen=True)
class PeriodComparison:
    """One month with MoM, YoY, QoQ and rolling-3m context."""

    month: str
    amount: Decimal
    mom_change: Decimal | None
    mom_rate: Decimal | None
    yoy_change: Decimal | None
    yoy_rate: Decimal | None
    qoq_change: Decimal | None
    qoq_rate: Decimal | None
    rolling3_amount: Decimal | None
    rolling3_rate: Decimal | None


def _quarter_of(month: str) -> tuple[int, int]:
    year = int(month[:4])
    mon = int(month[5:7])
    return year, (mon - 1) // 3


def quarter_totals(monthly: list[MonthlyTotal]) -> list[tuple[str, Decimal]]:
    """Aggregate monthly totals into calendar quarters, sorted ascending.

    Only quarters with at least one month present appear; a partial quarter
    sums the months that exist.
    """
    buckets: dict[tuple[int, int], Decimal] = {}
    for item in monthly:
        key = _quarter_of(item.month)
        buckets[key] = buckets.get(key, ZERO) + item.amount
    return [
        (f"{year:04d}-Q{q + 1}", buckets[(year, q)])
        for (year, q) in sorted(buckets)
    ]


def _previous_quarter_label(label: str) -> str:
    year = int(label[:4])
    q = int(label[6])
    if q == 1:
        return f"{year - 1:04d}-Q4"
    return f"{year:04d}-Q{q - 1}"


@dataclass(frozen=True)
class QuarterComparison:
    quarter: str
    amount: Decimal
    qoq_change: Decimal | None
    qoq_rate: Decimal | None
    yoy_change: Decimal | None
    yoy_rate: Decimal | None


def compare_quarters(monthly: list[MonthlyTotal]) -> list[QuarterComparison]:
    """Quarter-over-quarter and same-quarter-last-year comparison."""
    quarters = quarter_totals(monthly)
    by_label = dict(quarters)
    results: list[QuarterComparison] = []
    for label, amount in quarters:
        prev = _previous_quarter_label(label)
        year = int(label[:4])
        last_year = f"{year - 1:04d}-{label[5:]}"
        qoq_change = amount - by_label[prev] if prev in by_label else None
        qoq_rate = growth_rate(amount, by_label[prev]) if prev in by_label else None
        yoy_change = amount - by_label[last_year] if last_year in by_label else None
        yoy_rate = growth_rate(amount, by_label[last_year]) if last_year in by_label else None
        results.append(
            QuarterComparison(
                quarter=label,
                amount=amount,
                qoq_change=qoq_change,
                qoq_rate=qoq_rate,
                yoy_change=yoy_change,
                yoy_rate=yoy_rate,
            )
        )
    return results


def rolling_sum(monthly: list[MonthlyTotal], window: int = 3) -> list[tuple[str, Decimal]]:
    """Rolling sum over the last ``window`` consecutive months.

    A month is emitted only when all ``window`` months ending at it are
    present in the input (gaps break the window rather than silently
    summing fewer months).
    """
    if window <= 0:
        raise ValueError(f"window must be > 0, got {window}")
    by_month = {item.month: item.amount for item in monthly}
    results: list[tuple[str, Decimal]] = []
    for item in sorted(monthly, key=lambda entry: entry.month):
        total = ZERO
        complete = True
        for offset in range(window):
            key = _shift_month(item.month, -offset)
            if key not in by_month:
                complete = False
                break
            total += by_month[key]
        if complete:
            results.append((item.month, total))
    return results


def compare_periods(monthly: list[MonthlyTotal]) -> list[PeriodComparison]:
    """Full per-month comparison: MoM, YoY, QoQ (vs same month last quarter
    position, i.e. -3 months) and rolling-3m growth vs the prior rolling-3m.
    """
    by_month = {item.month: item.amount for item in monthly}
    rolling = dict(rolling_sum(monthly, 3))
    results: list[PeriodComparison] = []
    for item in sorted(monthly, key=lambda entry: entry.month):
        month = item.month
        amount = item.amount

        def _pair(delta: int) -> tuple[Decimal | None, Decimal | None]:
            base_key = _shift_month(month, delta)
            if base_key not in by_month:
                return None, None
            base = by_month[base_key]
            return amount - base, growth_rate(amount, base)

        mom_change, mom_rate = _pair(-1)
        yoy_change, yoy_rate = _pair(-12)
        qoq_change, qoq_rate = _pair(-3)

        rolling3_amount = rolling.get(month)
        rolling3_rate: Decimal | None = None
        prev_rolling_key = _shift_month(month, -3)
        if rolling3_amount is not None and prev_rolling_key in rolling:
            rolling3_rate = growth_rate(rolling3_amount, rolling[prev_rolling_key])

        results.append(
            PeriodComparison(
                month=month,
                amount=amount,
                mom_change=mom_change,
                mom_rate=mom_rate,
                yoy_change=yoy_change,
                yoy_rate=yoy_rate,
                qoq_change=qoq_change,
                qoq_rate=qoq_rate,
                rolling3_amount=rolling3_amount,
                rolling3_rate=rolling3_rate,
            )
        )
    return results


@dataclass(frozen=True)
class GrowthSummary:
    """Headline growth figures for the latest month in a series."""

    latest_month: str
    latest_amount: Decimal
    mom_rate: Decimal | None
    yoy_rate: Decimal | None
    qoq_rate: Decimal | None
    best_mom_month: str | None
    best_mom_rate: Decimal | None
    worst_mom_month: str | None
    worst_mom_rate: Decimal | None
    positive_mom_months: int
    negative_mom_months: int


def growth_summary(monthly: list[MonthlyTotal]) -> GrowthSummary:
    """Summarize growth extremes; raises ValueError on empty input."""
    if not monthly:
        raise ValueError("monthly totals must not be empty")
    comparisons = compare_periods(monthly)
    latest = comparisons[-1]
    rated = [c for c in comparisons if c.mom_rate is not None]
    best = max(rated, key=lambda c: c.mom_rate) if rated else None  # type: ignore[arg-type]
    worst = min(rated, key=lambda c: c.mom_rate) if rated else None  # type: ignore[arg-type]
    return GrowthSummary(
        latest_month=latest.month,
        latest_amount=latest.amount,
        mom_rate=latest.mom_rate,
        yoy_rate=latest.yoy_rate,
        qoq_rate=latest.qoq_rate,
        best_mom_month=best.month if best else None,
        best_mom_rate=best.mom_rate if best else None,
        worst_mom_month=worst.month if worst else None,
        worst_mom_rate=worst.mom_rate if worst else None,
        positive_mom_months=sum(1 for c in rated if c.mom_rate is not None and c.mom_rate > 0),
        negative_mom_months=sum(1 for c in rated if c.mom_rate is not None and c.mom_rate < 0),
    )


def cagr(monthly: list[MonthlyTotal]) -> Decimal | None:
    """Compound monthly growth rate from first to last month.

    Returns None when the first month is zero or fewer than two months
    exist. Negative endpoints are impossible here (amounts are >= 0 in
    practice) but a zero endpoint yields rate -1.
    """
    if len(monthly) < 2:
        return None
    ordered = sorted(monthly, key=lambda entry: entry.month)
    first = ordered[0].amount
    last = ordered[-1].amount
    if first == 0:
        return None
    if last == 0:
        return Decimal("-1.0000")
    periods = len(ordered) - 1
    ratio = float(last / first)
    rate = ratio ** (1.0 / periods) - 1.0
    return Decimal(str(round(rate, 4))).quantize(Decimal("0.0001"))
