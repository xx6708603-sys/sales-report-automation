"""Excel-compatible CSV export with formula-injection guard (v2).

Two spreadsheet hazards are handled:

1. Encoding: files start with a UTF-8 BOM so Excel on Windows renders
   Chinese text correctly instead of mojibake.
2. Formula injection: any cell whose text (after stripping leading
   whitespace) begins with ``=``, ``+``, ``-`` or ``@`` is prefixed with a
   single quote, which forces Excel/Sheets to treat it as text. Tab/CR
   prefixed variants (``\\t=...``) are caught by the whitespace strip.
   Numeric cells are written as numbers, never guarded, so negative
   amounts stay numeric.
"""

from __future__ import annotations

import csv
import io
from decimal import Decimal
from pathlib import Path

from .aggregate import Summary, monthly_totals, summarize_by
from .compare import compare_months
from .ingest import Order

BOM = "\ufeff"
_FORMULA_LEADERS = ("=", "+", "-", "@")


def guard_cell(value: object) -> str:
    """Render one cell safely for spreadsheet import.

    Numbers (int/float/Decimal) pass through as plain numerals. Strings
    that look like formulas get a leading single quote.
    """
    if isinstance(value, bool):  # bool is an int subclass; render as text
        return "TRUE" if value else "FALSE"
    if isinstance(value, (int, float, Decimal)):
        return format(value, "f") if isinstance(value, Decimal) else str(value)
    text = "" if value is None else str(value)
    stripped = text.lstrip(" \t\r\n")
    if stripped[:1] in _FORMULA_LEADERS:
        return "'" + text
    return text


def rows_to_csv_text(rows: list[list[object]], excel_bom: bool = True) -> str:
    """Serialize rows to CSV text (CRLF line endings, Excel convention)."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\r\n")
    for row in rows:
        writer.writerow([guard_cell(cell) for cell in row])
    text = buffer.getvalue()
    return (BOM + text) if excel_bom else text


def write_csv_file(path: str | Path, rows: list[list[object]], excel_bom: bool = True) -> Path:
    """Write rows to ``path`` as UTF-8 (BOM by default); returns the path."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(rows_to_csv_text(rows, excel_bom=excel_bom), encoding="utf-8")
    return target


def summary_rows(summaries: list[Summary], dimension: str) -> list[list[object]]:
    rows: list[list[object]] = [[dimension, "amount", "order_count", "quantity_total", "avg_order_value"]]
    for item in summaries:
        rows.append([item.key, item.amount, item.order_count, item.quantity_total, item.average_order_value])
    return rows


def export_summary_csv(orders: list[Order], dimension: str) -> str:
    """CSV text of the per-dimension summary (Excel-safe)."""
    return rows_to_csv_text(summary_rows(summarize_by(orders, dimension), dimension))


def monthly_rows(orders: list[Order]) -> list[list[object]]:
    rows: list[list[object]] = [
        ["month", "amount", "order_count", "quantity_total", "mom_change", "mom_rate", "yoy_change", "yoy_rate"]
    ]
    monthly = monthly_totals(orders)
    comparisons = {item.month: item for item in compare_months(monthly)}
    for item in monthly:
        comp = comparisons[item.month]
        rows.append(
            [
                item.month,
                item.amount,
                item.order_count,
                item.quantity_total,
                "" if comp.mom_change is None else comp.mom_change,
                "" if comp.mom_rate is None else comp.mom_rate,
                "" if comp.yoy_change is None else comp.yoy_change,
                "" if comp.yoy_rate is None else comp.yoy_rate,
            ]
        )
    return rows


def export_monthly_csv(orders: list[Order]) -> str:
    """CSV text of monthly totals with MoM/YoY columns (Excel-safe)."""
    return rows_to_csv_text(monthly_rows(orders))


def orders_rows(orders: list[Order]) -> list[list[object]]:
    rows: list[list[object]] = [["order_id", "date", "product", "channel", "salesperson", "quantity", "amount"]]
    for order in orders:
        rows.append(
            [order.order_id, order.date.isoformat(), order.product, order.channel, order.salesperson, order.quantity, order.amount]
        )
    return rows


def export_orders_csv(orders: list[Order]) -> str:
    """CSV text of cleaned orders; round-trips through ingest_csv_text."""
    return rows_to_csv_text(orders_rows(orders))


def export_all_csvs(orders: list[Order], directory: str | Path) -> dict[str, Path]:
    """Write orders/monthly/three dimension summaries into a directory."""
    base = Path(directory)
    outputs = {
        "orders": write_csv_file(base / "orders.csv", orders_rows(orders)),
        "monthly": write_csv_file(base / "monthly.csv", monthly_rows(orders)),
    }
    for dimension in ("product", "channel", "salesperson"):
        outputs[dimension] = write_csv_file(
            base / f"by_{dimension}.csv", summary_rows(summarize_by(orders, dimension), dimension)
        )
    return outputs
