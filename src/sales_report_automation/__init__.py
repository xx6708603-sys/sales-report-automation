"""Sales report automation: ingest, aggregate, compare and report."""

from .aggregate import MonthlyTotal, Summary, monthly_totals, summarize_by, total_summary
from .compare import Achievement, MonthComparison, compare_months, compute_achievement
from .ingest import IngestResult, Order, Reject, ingest_csv_file, ingest_csv_text, ingest_rows
from .report import generate_markdown_report

__all__ = [
    "Achievement",
    "IngestResult",
    "MonthComparison",
    "MonthlyTotal",
    "Order",
    "Reject",
    "Summary",
    "compare_months",
    "compute_achievement",
    "generate_markdown_report",
    "ingest_csv_file",
    "ingest_csv_text",
    "ingest_rows",
    "monthly_totals",
    "summarize_by",
    "total_summary",
]

__version__ = "0.1.0"
