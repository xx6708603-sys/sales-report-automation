"""Benchmark: ingest + aggregate + periods + anomaly + forecast over
20,000 synthetic orders.

Run from the repository root:

    PYTHONPATH=src python3 benchmarks/bench.py
"""

import random
import sys
import time
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sales_report_automation.aggregate import monthly_totals, summarize_by
from sales_report_automation.anomaly import daily_revenue_series, detect_both
from sales_report_automation.cohort import build_cohorts, events_from_orders
from sales_report_automation.export import export_monthly_csv, export_orders_csv
from sales_report_automation.forecast import backtest, forecast_months
from sales_report_automation.ingest import ingest_csv_text
from sales_report_automation.periods import compare_periods
from sales_report_automation.report import generate_markdown_report

N = 20_000
PRODUCTS = ["Widget", "Gadget", "Gizmo", "Doohickey", "Thingamajig"]
CHANNELS = ["online", "retail", "partner"]
PEOPLE = ["Alice", "Bob", "Carol", "Dave", "Erin", "Frank"]
START = date(2024, 1, 1)


def generate_csv(n: int) -> str:
    rng = random.Random(20261210)
    lines = ["order_id,date,product,channel,salesperson,quantity,amount"]
    for i in range(n):
        day = START + timedelta(days=rng.randrange(730))
        qty = rng.randint(1, 5)
        amount = round(qty * rng.uniform(10, 300), 2)
        lines.append(
            f"B{i:05d},{day.isoformat()},{rng.choice(PRODUCTS)},{rng.choice(CHANNELS)},"
            f"{rng.choice(PEOPLE)},{qty},{amount:.2f}"
        )
    return "\n".join(lines)


def main() -> int:
    text = generate_csv(N)

    start = time.perf_counter()
    result = ingest_csv_text(text)
    t_ingest = time.perf_counter() - start
    orders = result.orders

    start = time.perf_counter()
    monthly = monthly_totals(orders)
    comparisons = compare_periods(monthly)
    summaries = [summarize_by(orders, dim) for dim in ("product", "channel", "salesperson")]
    t_aggregate = time.perf_counter() - start

    start = time.perf_counter()
    series = daily_revenue_series(orders)
    flags = detect_both(series)
    t_anomaly = time.perf_counter() - start

    start = time.perf_counter()
    table = build_cohorts(events_from_orders(orders))
    forecast = forecast_months(monthly, horizon=3)
    bt = backtest(monthly, holdout=3)
    t_forecast = time.perf_counter() - start

    start = time.perf_counter()
    report = generate_markdown_report(orders, ingest_result=result)
    csv_text = export_monthly_csv(orders) + export_orders_csv(orders)
    t_export = time.perf_counter() - start

    total = t_ingest + t_aggregate + t_anomaly + t_forecast + t_export
    print(f"orders={len(orders)} rejected={result.rejected_count}")
    print(f"ingest_seconds={t_ingest:.3f}")
    print(f"aggregate_seconds={t_aggregate:.3f}")
    print(f"anomaly_seconds={t_anomaly:.3f}")
    print(f"cohort_forecast_seconds={t_forecast:.3f}")
    print(f"report_export_seconds={t_export:.3f}")
    print(f"total_seconds={total:.3f}")
    print(f"orders_per_second={len(orders) / total:.0f}")
    print(f"months={len(monthly)} comparisons={len(comparisons)} summaries={sum(len(s) for s in summaries)}")
    print(f"anomaly_flags={len(flags)} cohorts={len(table.rows)} forecast_months={len(forecast.points)}")
    print(f"backtest_mape={bt.mape:.4f} report_chars={len(report)} csv_chars={len(csv_text)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
