"""Daily-revenue anomaly flags: z-score and IQR methods (v2).

Both methods operate on a daily revenue series (one value per calendar
day, gaps filled with zero by :func:`daily_revenue_series`). Thresholds are
configurable; a constant series (zero variance / zero IQR) yields no flags
instead of dividing by zero.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from .ingest import Order

METHODS = ("zscore", "iqr")


@dataclass(frozen=True)
class DailyRevenue:
    day: date
    amount: Decimal
    order_count: int


@dataclass(frozen=True)
class AnomalyFlag:
    day: date
    amount: Decimal
    method: str
    score: float  # z-score, or distance beyond the IQR fence in IQR units
    direction: str  # "spike" (above) or "dip" (below)
    expected_low: float
    expected_high: float


def daily_revenue_series(orders: list[Order], fill_gaps: bool = True) -> list[DailyRevenue]:
    """Aggregate orders into a per-day revenue series sorted by day.

    With ``fill_gaps=True`` (default) days without orders between the first
    and last order day appear with amount 0, which is what anomaly
    detection over calendar time wants.
    """
    if not orders:
        return []
    buckets: dict[date, list[Decimal | int]] = {}
    for order in orders:
        bucket = buckets.setdefault(order.date, [Decimal("0.00"), 0])
        bucket[0] = bucket[0] + order.amount  # type: ignore[operator]
        bucket[1] = int(bucket[1]) + 1
    days = sorted(buckets)
    series: list[DailyRevenue] = []
    if fill_gaps:
        cursor = days[0]
        while cursor <= days[-1]:
            amount, count = buckets.get(cursor, [Decimal("0.00"), 0])
            series.append(DailyRevenue(day=cursor, amount=amount, order_count=int(count)))  # type: ignore[arg-type]
            cursor += timedelta(days=1)
    else:
        for day in days:
            amount, count = buckets[day]
            series.append(DailyRevenue(day=day, amount=amount, order_count=int(count)))  # type: ignore[arg-type]
    return series


def _values(series: list[DailyRevenue]) -> list[float]:
    return [float(item.amount) for item in series]


def zscore_flags(series: list[DailyRevenue], threshold: float = 2.5) -> list[AnomalyFlag]:
    """Flag days whose |z| >= threshold (population stddev)."""
    if threshold <= 0:
        raise ValueError(f"threshold must be > 0, got {threshold}")
    if len(series) < 3:
        return []
    values = _values(series)
    mean = statistics.fmean(values)
    stdev = statistics.pstdev(values)
    if stdev == 0:
        return []
    flags: list[AnomalyFlag] = []
    for item, value in zip(series, values):
        z = (value - mean) / stdev
        if abs(z) >= threshold:
            flags.append(
                AnomalyFlag(
                    day=item.day,
                    amount=item.amount,
                    method="zscore",
                    score=round(z, 4),
                    direction="spike" if z > 0 else "dip",
                    expected_low=round(mean - threshold * stdev, 2),
                    expected_high=round(mean + threshold * stdev, 2),
                )
            )
    return flags


def _quantile(sorted_values: list[float], q: float) -> float:
    """Linear-interpolation quantile (same convention as numpy 'linear')."""
    if not sorted_values:
        raise ValueError("quantile of empty series")
    if len(sorted_values) == 1:
        return sorted_values[0]
    position = q * (len(sorted_values) - 1)
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return sorted_values[int(position)]
    fraction = position - lower
    return sorted_values[lower] * (1 - fraction) + sorted_values[upper] * fraction


def iqr_fences(series: list[DailyRevenue], k: float = 1.5) -> tuple[float, float, float, float]:
    """Return (q1, q3, lower_fence, upper_fence) for the series."""
    if k <= 0:
        raise ValueError(f"k must be > 0, got {k}")
    values = sorted(_values(series))
    if not values:
        raise ValueError("series must not be empty")
    q1 = _quantile(values, 0.25)
    q3 = _quantile(values, 0.75)
    iqr = q3 - q1
    return q1, q3, q1 - k * iqr, q3 + k * iqr


def iqr_flags(series: list[DailyRevenue], k: float = 1.5) -> list[AnomalyFlag]:
    """Flag days outside [Q1 - k*IQR, Q3 + k*IQR]. Score is the distance
    beyond the fence measured in IQR units (0 when IQR is 0)."""
    if len(series) < 4:
        return []
    q1, q3, low, high = iqr_fences(series, k)
    iqr = q3 - q1
    flags: list[AnomalyFlag] = []
    for item in series:
        value = float(item.amount)
        if value > high:
            score = (value - high) / iqr if iqr > 0 else 0.0
            flags.append(AnomalyFlag(item.day, item.amount, "iqr", round(score, 4), "spike", round(low, 2), round(high, 2)))
        elif value < low:
            score = (low - value) / iqr if iqr > 0 else 0.0
            flags.append(AnomalyFlag(item.day, item.amount, "iqr", round(score, 4), "dip", round(low, 2), round(high, 2)))
    return flags


def detect_anomalies(
    series: list[DailyRevenue],
    method: str = "zscore",
    threshold: float = 2.5,
) -> list[AnomalyFlag]:
    """Dispatch to the requested method; threshold is z or IQR k."""
    if method == "zscore":
        return zscore_flags(series, threshold)
    if method == "iqr":
        return iqr_flags(series, threshold)
    raise ValueError(f"unknown anomaly method: {method!r}, expected one of {METHODS}")


def detect_both(series: list[DailyRevenue], z_threshold: float = 2.5, iqr_k: float = 1.5) -> list[AnomalyFlag]:
    """Flags from both methods, sorted by day then method."""
    flags = zscore_flags(series, z_threshold) + iqr_flags(series, iqr_k)
    flags.sort(key=lambda flag: (flag.day, flag.method))
    return flags


def anomaly_days(flags: list[AnomalyFlag]) -> list[date]:
    """Distinct flagged days, sorted."""
    return sorted({flag.day for flag in flags})


def series_stats(series: list[DailyRevenue]) -> dict[str, float]:
    """Descriptive statistics for a daily series (empty -> zeros)."""
    if not series:
        return {"days": 0.0, "total": 0.0, "mean": 0.0, "median": 0.0, "stdev": 0.0, "min": 0.0, "max": 0.0}
    values = _values(series)
    return {
        "days": float(len(values)),
        "total": round(sum(values), 2),
        "mean": round(statistics.fmean(values), 2),
        "median": round(statistics.median(values), 2),
        "stdev": round(statistics.pstdev(values), 2) if len(values) > 1 else 0.0,
        "min": round(min(values), 2),
        "max": round(max(values), 2),
    }
