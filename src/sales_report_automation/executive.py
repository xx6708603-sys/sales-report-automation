"""Markdown executive report (v2): one page for decision-makers.

Combines the headline summary, period growth, funnel conversion, cohort
retention highlights, revenue anomalies and the next-months forecast with
its backtest error, so a reader can see both the numbers and how much to
trust the forecast.
"""

from __future__ import annotations

from decimal import Decimal

from .aggregate import monthly_totals, summarize_by, total_summary
from .anomaly import daily_revenue_series, detect_both, series_stats
from .cohort import average_retention_at, build_cohorts, events_from_orders
from .forecast import backtest, forecast_months
from .funnel import FunnelReport
from .ingest import Order
from .periods import compare_periods, growth_summary


def _money(value: Decimal) -> str:
    return f"{value:,.2f}"


def _pct(rate: Decimal | float | None) -> str:
    if rate is None:
        return "n/a"
    return f"{float(rate) * 100:.2f}%"


def _signed_pct(rate: Decimal | None) -> str:
    if rate is None:
        return "n/a"
    sign = "+" if rate > 0 else ""
    return f"{sign}{float(rate) * 100:.2f}%"


def generate_executive_report(
    orders: list[Order],
    funnel: FunnelReport | None = None,
    title: str = "Sales Executive Report",
    forecast_horizon: int = 3,
) -> str:
    """Build the executive Markdown report. Empty order lists produce a
    short "no data" report instead of raising."""
    lines: list[str] = [f"# {title}", ""]
    if not orders:
        lines.append("No orders in scope; nothing to report.")
        lines.append("")
        return "\n".join(lines)

    total = total_summary(orders)
    monthly = monthly_totals(orders)
    summary = growth_summary(monthly)

    lines.append("## Headline")
    lines.append("")
    lines.append(f"- Total revenue: {_money(total.amount)} across {total.order_count} orders")
    lines.append(f"- Average order value: {_money(total.average_order_value)}")
    lines.append(
        f"- Latest month {summary.latest_month}: {_money(summary.latest_amount)} "
        f"(MoM {_signed_pct(summary.mom_rate)}, YoY {_signed_pct(summary.yoy_rate)}, QoQ {_signed_pct(summary.qoq_rate)})"
    )
    if summary.best_mom_month:
        lines.append(
            f"- Best MoM: {summary.best_mom_month} at {_signed_pct(summary.best_mom_rate)}; "
            f"worst MoM: {summary.worst_mom_month} at {_signed_pct(summary.worst_mom_rate)}"
        )
    lines.append(
        f"- Momentum: {summary.positive_mom_months} up months vs {summary.negative_mom_months} down months"
    )
    lines.append("")

    lines.append("## Top Contributors")
    lines.append("")
    for dimension, heading in (("product", "Products"), ("channel", "Channels"), ("salesperson", "Salespeople")):
        top = summarize_by(orders, dimension)[:3]
        rendered = "; ".join(f"{item.key} {_money(item.amount)}" for item in top)
        lines.append(f"- Top {heading}: {rendered}")
    lines.append("")

    lines.append("## Period Growth")
    lines.append("")
    lines.append("| Month | Amount | MoM | YoY | QoQ | Rolling 3M |")
    lines.append("| --- | ---: | ---: | ---: | ---: | ---: |")
    for item in compare_periods(monthly):
        rolling = _money(item.rolling3_amount) if item.rolling3_amount is not None else "n/a"
        lines.append(
            f"| {item.month} | {_money(item.amount)} | {_signed_pct(item.mom_rate)} | "
            f"{_signed_pct(item.yoy_rate)} | {_signed_pct(item.qoq_rate)} | {rolling} |"
        )
    lines.append("")

    if funnel is not None:
        lines.append("## Funnel Conversion")
        lines.append("")
        lines.append(f"- Overall conversion: {_pct(funnel.overall_rate)}")
        if funnel.worst_step is not None:
            step = funnel.worst_step
            lines.append(
                f"- Weakest step: {step.from_stage} -> {step.to_stage} at {_pct(step.conversion_rate)} "
                f"({step.drop_off} lost)"
            )
        if funnel.biggest_leak is not None:
            leak = funnel.biggest_leak
            lines.append(f"- Biggest absolute leak: {leak.from_stage} -> {leak.to_stage} ({leak.drop_off} lost)")
        lines.append("")
        lines.append("| Step | From | To | Conversion | Drop-off |")
        lines.append("| --- | ---: | ---: | ---: | ---: |")
        for step in funnel.steps:
            lines.append(
                f"| {step.from_stage} -> {step.to_stage} | {step.from_count} | {step.to_count} | "
                f"{_pct(step.conversion_rate)} | {step.drop_off} |"
            )
        lines.append("")

    table = build_cohorts(events_from_orders(orders))
    lines.append("## Cohort Retention (by salesperson cohort)")
    lines.append("")
    lines.append(f"- Cohorts tracked: {len(table.rows)} ({table.total_keys} keys)")
    for offset in (1, 2, 3):
        rate = average_retention_at(table, offset)
        if rate is not None:
            lines.append(f"- Average retention at month +{offset}: {_pct(rate)}")
    lines.append("")

    series = daily_revenue_series(orders)
    stats = series_stats(series)
    flags = detect_both(series)
    lines.append("## Revenue Anomalies")
    lines.append("")
    lines.append(
        f"- Daily revenue over {int(stats['days'])} days: mean {_money(Decimal(str(stats['mean'])))} , "
        f"median {_money(Decimal(str(stats['median'])))} , stdev {_money(Decimal(str(stats['stdev'])))}"
    )
    if flags:
        lines.append(f"- {len(flags)} anomaly flags (z-score + IQR):")
        for flag in flags[:10]:
            lines.append(
                f"  - {flag.day.isoformat()}: {_money(flag.amount)} ({flag.method} {flag.direction}, score {flag.score})"
            )
    else:
        lines.append("- No anomaly flags at default thresholds.")
    lines.append("")

    lines.append("## Forecast")
    lines.append("")
    if len(monthly) >= 4:
        result = forecast_months(monthly, horizon=forecast_horizon)
        lines.append("| Month | Forecast | Low | High |")
        lines.append("| --- | ---: | ---: | ---: |")
        for point in result.points:
            lines.append(f"| {point.label} | {_money(point.point)} | {_money(point.lower)} | {_money(point.upper)} |")
        lines.append("")
        lines.append(
            f"- Trend slope: {result.trend.slope:,.2f}/month (R^2 {result.trend.r_squared:.2f}); "
            f"{result.ma_window}-month moving average: {_money(result.ma_value)}"
        )
        try:
            bt = backtest(monthly, holdout=min(3, len(monthly) - 2))
            mape_text = "n/a" if bt.mape is None else f"{bt.mape * 100:.2f}%"
            lines.append(
                f"- Backtest (holdout {bt.holdout}): MAPE {mape_text}, MAE {_money(Decimal(str(bt.mae)))}, "
                f"bias {_money(Decimal(str(bt.bias)))}"
            )
        except ValueError:
            lines.append("- Backtest skipped: not enough months.")
    else:
        lines.append("- Not enough months to forecast (need at least 4).")
    lines.append("")
    return "\n".join(lines).rstrip() + "\n"
