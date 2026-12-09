"""Sales report automation: ingest, aggregate, compare and report."""

from .anomaly import AnomalyFlag, DailyRevenue, daily_revenue_series, detect_anomalies, detect_both, iqr_flags, series_stats, zscore_flags
from .cohort import CohortEvent, CohortRow, CohortTable, average_retention_at, build_cohorts, events_from_orders, repeat_purchase_rate
from .executive import generate_executive_report
from .export import export_all_csvs, export_monthly_csv, export_orders_csv, export_summary_csv, guard_cell, rows_to_csv_text, write_csv_file
from .forecast import BacktestResult, ForecastPoint, ForecastResult, TrendFit, backtest, fit_linear_trend, forecast_months, mape, moving_average, naive_forecast
from .funnel import FunnelReport, FunnelStage, FunnelStep, analyze_funnel, compare_funnels, funnel_from_counts, funnel_stage_shares, rank_drop_offs, required_top_for_target
from .periods import GrowthSummary, PeriodComparison, QuarterComparison, cagr, compare_periods, compare_quarters, growth_rate, growth_summary, quarter_totals, rolling_sum

from .aggregate import MonthlyTotal, Summary, monthly_totals, summarize_by, total_summary
from .compare import Achievement, MonthComparison, compare_months, compute_achievement
from .ingest import IngestResult, Order, Reject, ingest_csv_file, ingest_csv_text, ingest_rows
from .report import generate_markdown_report

__all__ = [
    "AnomalyFlag",
    "BacktestResult",
    "CohortEvent",
    "CohortRow",
    "CohortTable",
    "DailyRevenue",
    "ForecastPoint",
    "ForecastResult",
    "FunnelReport",
    "FunnelStage",
    "FunnelStep",
    "GrowthSummary",
    "PeriodComparison",
    "QuarterComparison",
    "TrendFit",
    "analyze_funnel",
    "average_retention_at",
    "backtest",
    "build_cohorts",
    "cagr",
    "compare_funnels",
    "compare_periods",
    "compare_quarters",
    "daily_revenue_series",
    "detect_anomalies",
    "detect_both",
    "events_from_orders",
    "export_all_csvs",
    "export_monthly_csv",
    "export_orders_csv",
    "export_summary_csv",
    "fit_linear_trend",
    "forecast_months",
    "funnel_from_counts",
    "funnel_stage_shares",
    "generate_executive_report",
    "growth_rate",
    "growth_summary",
    "guard_cell",
    "iqr_flags",
    "mape",
    "moving_average",
    "naive_forecast",
    "quarter_totals",
    "rank_drop_offs",
    "repeat_purchase_rate",
    "required_top_for_target",
    "rolling_sum",
    "rows_to_csv_text",
    "series_stats",
    "write_csv_file",
    "zscore_flags",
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

__version__ = "2.0.0"
