"""Runnable demo: ingest a sample CSV and print a full Markdown report.

Run from the repository root:
    PYTHONPATH=src python3 examples/demo.py
"""

import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sales_report_automation import (
    FunnelStage,
    analyze_funnel,
    backtest,
    build_cohorts,
    compare_periods,
    daily_revenue_series,
    detect_both,
    events_from_orders,
    export_monthly_csv,
    forecast_months,
    generate_executive_report,
    generate_markdown_report,
    ingest_csv_text,
    monthly_totals,
)

SAMPLE_CSV = """order_id,date,product,channel,salesperson,quantity,amount
A1001,2025-02-10,Widget,online,Alice,2,400.00
A1002,2025-02-18,Gadget,retail,Bob,1,150.00
A1003,2026-01-06,Widget,online,Alice,3,600.00
A1004,2026-01-21,Gadget,partner,Carol,2,320.00
A1005,2026-02-03,Widget,retail,Bob,1,220.00
A1006,2026-02-14,Gadget,online,Alice,4,640.00
A1006,2026-02-15,Gadget,online,Alice,1,999.00
A1007,2026-02-20,Widget,online,,1,100.00
A1008,2026-02-22,Gadget,retail,Bob,1,-80.00
"""

TARGETS = {
    "product": {"Widget": Decimal("1500.00"), "Gadget": Decimal("1200.00")},
    "salesperson": {"Alice": Decimal("1800.00"), "Bob": Decimal("500.00"), "Carol": Decimal("400.00")},
}


def main() -> None:
    result = ingest_csv_text(SAMPLE_CSV)
    print(f"Accepted: {result.accepted_count}  Rejected: {result.rejected_count}")
    for reject in result.rejects:
        print(f"  row {reject.row_number}: {reject.reason}")
    print()
    print(generate_markdown_report(result.orders, targets_by_dimension=TARGETS, ingest_result=result), end="")

    print("=== v2: period growth ===")
    monthly = monthly_totals(result.orders)
    for row in compare_periods(monthly):
        print(f"{row.month} amount={row.amount} mom={row.mom_rate} yoy={row.yoy_rate} qoq={row.qoq_rate}")

    print()
    print("=== v2: funnel ===")
    funnel = analyze_funnel([FunnelStage("visits", 1200), FunnelStage("leads", 480), FunnelStage("quotes", 240), FunnelStage("orders", 60)])
    for step in funnel.steps:
        print(f"{step.from_stage}->{step.to_stage}: {step.from_count}->{step.to_count} conversion={step.conversion_rate:.2%} drop_off={step.drop_off}")
    print(f"overall={funnel.overall_rate:.2%} worst={funnel.worst_step.from_stage}->{funnel.worst_step.to_stage}")

    print()
    print("=== v2: cohort retention (salesperson cohorts) ===")
    table = build_cohorts(events_from_orders(result.orders))
    for row in table.rows:
        rates = ", ".join(f"{r:.0%}" for r in row.retention_rates)
        print(f"{row.cohort_month} size={row.cohort_size} retention=[{rates}]")

    print()
    print("=== v2: anomaly + forecast ===")
    series = daily_revenue_series(result.orders)
    flags = detect_both(series)
    print(f"daily series days={len(series)} anomaly_flags={len(flags)}")
    forecast = forecast_months(monthly, horizon=2)
    for point in forecast.points:
        print(f"forecast {point.label}: {point.point} [{point.lower}, {point.upper}]")
    print(f"trend slope={forecast.trend.slope:.2f} r2={forecast.trend.r_squared:.2f}")

    print()
    print("=== v2: Excel-safe CSV export (first 3 lines, BOM shown as \ufeff) ===")
    csv_text = export_monthly_csv(result.orders)
    for line in csv_text.splitlines()[:3]:
        print(repr(line))

    print()
    print("=== v2: executive report (headline excerpt) ===")
    executive = generate_executive_report(result.orders, funnel=funnel)
    print("\n".join(executive.splitlines()[:12]))


if __name__ == "__main__":
    main()
