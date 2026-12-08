"""Markdown sales report generation."""

from __future__ import annotations

from decimal import Decimal

from .aggregate import monthly_totals, summarize_by, total_summary
from .compare import compare_months, compute_achievement
from .ingest import IngestResult, Order


def _money(value: Decimal) -> str:
    return f"{value:,.2f}"


def _rate_text(rate: Decimal | None) -> str:
    if rate is None:
        return "n/a"
    return f"{(rate * Decimal('100')).quantize(Decimal('0.01'))}%"


def _change_text(change: Decimal | None) -> str:
    if change is None:
        return "n/a"
    sign = "+" if change > 0 else ""
    return f"{sign}{_money(change)}"


def generate_markdown_report(
    orders: list[Order],
    targets_by_dimension: dict[str, dict[str, Decimal]] | None = None,
    ingest_result: IngestResult | None = None,
    title: str = "Sales Report",
) -> str:
    total = total_summary(orders)
    lines: list[str] = [f"# {title}", ""]
    lines.append("## Overview")
    lines.append("")
    lines.append(f"- Total amount: {_money(total.amount)}")
    lines.append(f"- Orders: {total.order_count}")
    lines.append(f"- Quantity sold: {total.quantity_total}")
    lines.append(f"- Average order value: {_money(total.average_order_value)}")
    if ingest_result is not None:
        lines.append(f"- Rejected rows: {ingest_result.rejected_count}")
    lines.append("")

    for dimension, heading in (("product", "By Product"), ("channel", "By Channel"), ("salesperson", "By Salesperson")):
        lines.append(f"## {heading}")
        lines.append("")
        lines.append("| Key | Amount | Orders | Quantity | Avg Order Value |")
        lines.append("| --- | ---: | ---: | ---: | ---: |")
        for summary in summarize_by(orders, dimension):
            lines.append(
                f"| {summary.key} | {_money(summary.amount)} | {summary.order_count} | {summary.quantity_total} | {_money(summary.average_order_value)} |"
            )
        lines.append("")

    monthly = monthly_totals(orders)
    comparisons = compare_months(monthly)
    lines.append("## Monthly Comparison (MoM / YoY)")
    lines.append("")
    lines.append("| Month | Amount | MoM Change | MoM Rate | YoY Change | YoY Rate |")
    lines.append("| --- | ---: | ---: | ---: | ---: | ---: |")
    for item in comparisons:
        lines.append(
            f"| {item.month} | {_money(item.amount)} | {_change_text(item.mom_change)} | {_rate_text(item.mom_rate)} | {_change_text(item.yoy_change)} | {_rate_text(item.yoy_rate)} |"
        )
    lines.append("")

    if targets_by_dimension:
        lines.append("## Target Achievement")
        lines.append("")
        for dimension in ("product", "channel", "salesperson"):
            targets = targets_by_dimension.get(dimension)
            if not targets:
                continue
            actual_by_key = {summary.key: summary.amount for summary in summarize_by(orders, dimension)}
            lines.append(f"### {dimension}")
            lines.append("")
            lines.append("| Key | Actual | Target | Achievement Rate | Gap |")
            lines.append("| --- | ---: | ---: | ---: | ---: |")
            for item in compute_achievement(actual_by_key, targets):
                lines.append(
                    f"| {item.key} | {_money(item.actual)} | {_money(item.target)} | {_rate_text(item.rate)} | {_money(item.gap)} |"
                )
            lines.append("")

    if ingest_result is not None and ingest_result.rejects:
        lines.append("## Rejected Rows")
        lines.append("")
        lines.append("| Row | Reason |")
        lines.append("| ---: | --- |")
        for reject in ingest_result.rejects:
            lines.append(f"| {reject.row_number} | {reject.reason} |")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"
