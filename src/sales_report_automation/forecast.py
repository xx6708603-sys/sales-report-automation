"""Revenue forecasting: moving average + linear trend (v2).

The forecaster fits an ordinary-least-squares line over the observed
monthly (or daily) amounts, blends it with a trailing moving average, and
attaches a naive prediction interval derived from in-sample residuals
(±1.96 * residual stddev, widened by sqrt(horizon step)). A backtest
helper holds out the tail of the series and reports MAPE so users can see
how wrong this simple model tends to be on their own data before trusting
it. This is deliberately a transparent baseline, not a black box.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass
from decimal import Decimal

from .aggregate import MonthlyTotal
from .compare import _shift_month


@dataclass(frozen=True)
class TrendFit:
    slope: float
    intercept: float
    residual_stdev: float
    r_squared: float
    n: int

    def predict_at(self, index: int) -> float:
        return self.intercept + self.slope * index


@dataclass(frozen=True)
class ForecastPoint:
    label: str
    point: Decimal
    lower: Decimal
    upper: Decimal


@dataclass(frozen=True)
class ForecastResult:
    points: tuple[ForecastPoint, ...]
    trend: TrendFit
    ma_window: int
    ma_value: Decimal
    blend_weight: float  # weight on the trend component, 0..1


def fit_linear_trend(values: list[float]) -> TrendFit:
    """OLS fit of value ~ index. Needs at least 2 points."""
    n = len(values)
    if n < 2:
        raise ValueError(f"need at least 2 points to fit a trend, got {n}")
    xs = list(range(n))
    mean_x = statistics.fmean(xs)
    mean_y = statistics.fmean(values)
    sxx = sum((x - mean_x) ** 2 for x in xs)
    if sxx == 0:
        raise ValueError("degenerate series: all x identical")
    sxy = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, values))
    slope = sxy / sxx
    intercept = mean_y - slope * mean_x
    residuals = [y - (intercept + slope * x) for x, y in zip(xs, values)]
    residual_stdev = statistics.pstdev(residuals) if n > 2 else 0.0
    ss_tot = sum((y - mean_y) ** 2 for y in values)
    ss_res = sum(r * r for r in residuals)
    r_squared = 1.0 - ss_res / ss_tot if ss_tot > 0 else (1.0 if ss_res == 0 else 0.0)
    return TrendFit(slope=slope, intercept=intercept, residual_stdev=residual_stdev, r_squared=r_squared, n=n)


def moving_average(values: list[float], window: int = 3) -> float:
    """Mean of the last ``window`` values (fewer if the series is shorter)."""
    if window <= 0:
        raise ValueError(f"window must be > 0, got {window}")
    if not values:
        raise ValueError("values must not be empty")
    tail = values[-window:]
    return statistics.fmean(tail)


def _money(value: float) -> Decimal:
    return Decimal(str(round(value, 2))).quantize(Decimal("0.01"))


def forecast_months(
    monthly: list[MonthlyTotal],
    horizon: int = 3,
    ma_window: int = 3,
    blend_weight: float = 0.5,
    z: float = 1.96,
) -> ForecastResult:
    """Forecast the next ``horizon`` months after the last observed month.

    Point forecast = blend_weight * trend + (1 - blend_weight) * MA.
    Interval half-width = z * residual_stdev * sqrt(step). Negative point
    forecasts are clamped to 0 (revenue cannot be negative); the lower
    bound is clamped at 0 as well.
    """
    if horizon <= 0:
        raise ValueError(f"horizon must be > 0, got {horizon}")
    if not 0.0 <= blend_weight <= 1.0:
        raise ValueError(f"blend_weight must be in [0, 1], got {blend_weight}")
    if z <= 0:
        raise ValueError(f"z must be > 0, got {z}")
    ordered = sorted(monthly, key=lambda entry: entry.month)
    values = [float(item.amount) for item in ordered]
    trend = fit_linear_trend(values)
    ma = moving_average(values, ma_window)
    last_month = ordered[-1].month
    points: list[ForecastPoint] = []
    for step in range(1, horizon + 1):
        trend_value = trend.predict_at(len(values) - 1 + step)
        blended = blend_weight * trend_value + (1 - blend_weight) * ma
        point_value = max(0.0, blended)
        half_width = z * trend.residual_stdev * math.sqrt(step)
        points.append(
            ForecastPoint(
                label=_shift_month(last_month, step),
                point=_money(point_value),
                lower=_money(max(0.0, point_value - half_width)),
                upper=_money(point_value + half_width),
            )
        )
    return ForecastResult(
        points=tuple(points),
        trend=trend,
        ma_window=ma_window,
        ma_value=_money(ma),
        blend_weight=blend_weight,
    )


@dataclass(frozen=True)
class BacktestResult:
    holdout: int
    mape: float | None  # mean absolute percentage error, None if all actuals 0
    mae: float
    rmse: float
    bias: float  # mean(forecast - actual)
    rows: tuple[tuple[str, Decimal, Decimal], ...]  # (label, actual, forecast)


def mape(actuals: list[float], forecasts: list[float]) -> float | None:
    """Mean absolute percentage error as a fraction (0.1 == 10%).

    Zero actuals are skipped; returns None when every actual is zero.
    """
    if len(actuals) != len(forecasts):
        raise ValueError("actuals and forecasts must have equal length")
    if not actuals:
        raise ValueError("actuals must not be empty")
    terms = [abs(a - f) / abs(a) for a, f in zip(actuals, forecasts) if a != 0]
    if not terms:
        return None
    return statistics.fmean(terms)


def backtest(
    monthly: list[MonthlyTotal],
    holdout: int = 3,
    ma_window: int = 3,
    blend_weight: float = 0.5,
) -> BacktestResult:
    """Train on all but the last ``holdout`` months, forecast the holdout,
    and score against the actuals."""
    ordered = sorted(monthly, key=lambda entry: entry.month)
    if holdout <= 0:
        raise ValueError(f"holdout must be > 0, got {holdout}")
    if len(ordered) <= holdout + 1:
        raise ValueError(
            f"need at least {holdout + 2} months for a holdout of {holdout}, got {len(ordered)}"
        )
    train = ordered[:-holdout]
    test = ordered[-holdout:]
    result = forecast_months(train, horizon=holdout, ma_window=ma_window, blend_weight=blend_weight)
    actuals = [float(item.amount) for item in test]
    forecasts = [float(point.point) for point in result.points]
    errors = [f - a for a, f in zip(actuals, forecasts)]
    mae = statistics.fmean(abs(e) for e in errors)
    rmse = math.sqrt(statistics.fmean(e * e for e in errors))
    rows = tuple(
        (item.month, item.amount, point.point) for item, point in zip(test, result.points)
    )
    return BacktestResult(
        holdout=holdout,
        mape=mape(actuals, forecasts),
        mae=round(mae, 2),
        rmse=round(rmse, 2),
        bias=round(statistics.fmean(errors), 2),
        rows=rows,
    )


def naive_forecast(monthly: list[MonthlyTotal], horizon: int = 3) -> list[ForecastPoint]:
    """Seasonal-naive baseline: repeat the value from 12 months ago when
    available, else the last observed value. Interval collapses to point."""
    if horizon <= 0:
        raise ValueError(f"horizon must be > 0, got {horizon}")
    ordered = sorted(monthly, key=lambda entry: entry.month)
    if not ordered:
        raise ValueError("monthly totals must not be empty")
    by_month = {item.month: item.amount for item in ordered}
    last_month = ordered[-1].month
    last_value = ordered[-1].amount
    points: list[ForecastPoint] = []
    for step in range(1, horizon + 1):
        label = _shift_month(last_month, step)
        seasonal_key = _shift_month(label, -12)
        value = by_month.get(seasonal_key, last_value)
        points.append(ForecastPoint(label=label, point=value, lower=value, upper=value))
    return points
