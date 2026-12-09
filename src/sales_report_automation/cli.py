"""Command-line interface (v2).

Subcommands: summary, compare, funnel, cohort, anomaly, forecast,
export, report, executive. Every subcommand reads an orders CSV (the
ingest format) except ``funnel``, which takes stage counts directly.
Exit codes: 0 success, 2 usage/input error.
"""

from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal
from pathlib import Path

from .aggregate import monthly_totals, summarize_by, total_summary
from .anomaly import daily_revenue_series, detect_anomalies, series_stats
from .cohort import build_cohorts, events_from_orders, render_cohort_markdown
from .executive import generate_executive_report
from .export import export_all_csvs, export_monthly_csv, export_orders_csv, export_summary_csv
from .forecast import backtest, forecast_months
from .funnel import FunnelStage, analyze_funnel, rank_drop_offs
from .ingest import Order, ingest_csv_file
from .periods import compare_periods, compare_quarters, growth_summary
from .report import generate_markdown_report


def _load_orders(path: str) -> list[Order]:
    result = ingest_csv_file(path)
    if result.rejects:
        print(f"warning: {result.rejected_count} rows rejected during ingest", file=sys.stderr)
    return result.orders


def _emit(text: str, out: str | None) -> None:
    if out:
        Path(out).write_text(text, encoding="utf-8")
        print(f"wrote {out}")
    else:
        print(text, end="" if text.endswith("\n") else "\n")


def _pct(rate: Decimal | float | None) -> str:
    if rate is None:
        return "n/a"
    return f"{float(rate) * 100:.2f}%"


def cmd_summary(args: argparse.Namespace) -> int:
    orders = _load_orders(args.csv)
    total = total_summary(orders)
    print(f"orders={total.order_count} amount={total.amount} quantity={total.quantity_total} aov={total.average_order_value}")
    for dimension in ("product", "channel", "salesperson"):
        print(f"[{dimension}]")
        for item in summarize_by(orders, dimension):
            print(f"  {item.key}: amount={item.amount} orders={item.order_count} qty={item.quantity_total}")
    return 0


def cmd_compare(args: argparse.Namespace) -> int:
    orders = _load_orders(args.csv)
    monthly = monthly_totals(orders)
    if args.quarters:
        for item in compare_quarters(monthly):
            print(f"{item.quarter} amount={item.amount} qoq={_pct(item.qoq_rate)} yoy={_pct(item.yoy_rate)}")
        return 0
    for item in compare_periods(monthly):
        print(
            f"{item.month} amount={item.amount} mom={_pct(item.mom_rate)} "
            f"yoy={_pct(item.yoy_rate)} qoq={_pct(item.qoq_rate)}"
        )
    summary = growth_summary(monthly)
    print(f"latest={summary.latest_month} mom={_pct(summary.mom_rate)} yoy={_pct(summary.yoy_rate)}")
    return 0


def cmd_funnel(args: argparse.Namespace) -> int:
    stages: list[FunnelStage] = []
    for chunk in args.stages.split(","):
        name, sep, count = chunk.partition("=")
        if not sep:
            print(f"error: stage spec must be name=count, got {chunk!r}", file=sys.stderr)
            return 2
        try:
            stages.append(FunnelStage(name=name.strip(), count=int(count)))
        except ValueError:
            print(f"error: stage count must be an integer, got {chunk!r}", file=sys.stderr)
            return 2
    report = analyze_funnel(stages)
    for step in report.steps:
        print(
            f"{step.from_stage}->{step.to_stage}: {step.from_count}->{step.to_count} "
            f"conversion={_pct(step.conversion_rate)} drop_off={step.drop_off}"
        )
    print(f"overall={_pct(report.overall_rate)} total_drop_off={report.total_drop_off}")
    ranked = rank_drop_offs(report)
    if ranked:
        worst = ranked[0]
        print(f"worst_leak={worst.from_stage}->{worst.to_stage} drop_off_rate={_pct(worst.drop_off_rate)}")
    for warning in report.warnings:
        print(f"warning: {warning}", file=sys.stderr)
    return 0


def cmd_cohort(args: argparse.Namespace) -> int:
    orders = _load_orders(args.csv)
    table = build_cohorts(events_from_orders(orders))
    if not table.rows:
        print("no cohorts (no orders)")
        return 0
    _emit(render_cohort_markdown(table) + "\n", args.out)
    return 0


def cmd_anomaly(args: argparse.Namespace) -> int:
    orders = _load_orders(args.csv)
    series = daily_revenue_series(orders)
    stats = series_stats(series)
    print(f"days={int(stats['days'])} mean={stats['mean']} median={stats['median']} stdev={stats['stdev']}")
    flags = detect_anomalies(series, method=args.method, threshold=args.threshold)
    for flag in flags:
        print(f"{flag.day.isoformat()} amount={flag.amount} {flag.method} {flag.direction} score={flag.score}")
    print(f"flags={len(flags)}")
    return 0


def cmd_forecast(args: argparse.Namespace) -> int:
    orders = _load_orders(args.csv)
    monthly = monthly_totals(orders)
    result = forecast_months(monthly, horizon=args.horizon, ma_window=args.ma_window, blend_weight=args.blend)
    for point in result.points:
        print(f"{point.label} forecast={point.point} low={point.lower} high={point.upper}")
    print(f"slope={result.trend.slope:.2f} r2={result.trend.r_squared:.3f} ma={result.ma_value}")
    if args.backtest:
        bt = backtest(monthly, holdout=args.holdout, ma_window=args.ma_window, blend_weight=args.blend)
        mape_text = "n/a" if bt.mape is None else f"{bt.mape * 100:.2f}%"
        print(f"backtest holdout={bt.holdout} mape={mape_text} mae={bt.mae} rmse={bt.rmse} bias={bt.bias}")
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    orders = _load_orders(args.csv)
    if args.kind == "all":
        outputs = export_all_csvs(orders, args.out_dir)
        for name, path in outputs.items():
            print(f"{name}: {path}")
        return 0
    if args.kind == "orders":
        text = export_orders_csv(orders)
    elif args.kind == "monthly":
        text = export_monthly_csv(orders)
    else:
        text = export_summary_csv(orders, args.kind)
    _emit(text, args.out)
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    orders = _load_orders(args.csv)
    targets = None
    if args.targets:
        raw = json.loads(Path(args.targets).read_text(encoding="utf-8"))
        targets = {dim: {key: Decimal(str(value)) for key, value in mapping.items()} for dim, mapping in raw.items()}
    _emit(generate_markdown_report(orders, targets_by_dimension=targets), args.out)
    return 0


def cmd_executive(args: argparse.Namespace) -> int:
    orders = _load_orders(args.csv)
    funnel = None
    if args.funnel:
        stages = []
        for chunk in args.funnel.split(","):
            name, _, count = chunk.partition("=")
            stages.append(FunnelStage(name=name.strip(), count=int(count)))
        funnel = analyze_funnel(stages)
    _emit(generate_executive_report(orders, funnel=funnel, forecast_horizon=args.horizon), args.out)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="sales-report-automation", description="Zero-dependency sales report automation (v2).")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("summary", help="totals and per-dimension summaries")
    p.add_argument("csv")
    p.set_defaults(func=cmd_summary)

    p = sub.add_parser("compare", help="MoM/YoY/QoQ period comparison")
    p.add_argument("csv")
    p.add_argument("--quarters", action="store_true", help="compare calendar quarters instead")
    p.set_defaults(func=cmd_compare)

    p = sub.add_parser("funnel", help="funnel conversion from stage counts")
    p.add_argument("--stages", required=True, help="comma list like visits=1000,leads=300,orders=60")
    p.set_defaults(func=cmd_funnel)

    p = sub.add_parser("cohort", help="monthly cohort retention table")
    p.add_argument("csv")
    p.add_argument("--out")
    p.set_defaults(func=cmd_cohort)

    p = sub.add_parser("anomaly", help="daily revenue anomaly flags")
    p.add_argument("csv")
    p.add_argument("--method", choices=["zscore", "iqr"], default="zscore")
    p.add_argument("--threshold", type=float, default=2.5)
    p.set_defaults(func=cmd_anomaly)

    p = sub.add_parser("forecast", help="trend + moving-average forecast")
    p.add_argument("csv")
    p.add_argument("--horizon", type=int, default=3)
    p.add_argument("--ma-window", type=int, default=3)
    p.add_argument("--blend", type=float, default=0.5)
    p.add_argument("--backtest", action="store_true")
    p.add_argument("--holdout", type=int, default=3)
    p.set_defaults(func=cmd_forecast)

    p = sub.add_parser("export", help="Excel-safe CSV export")
    p.add_argument("csv")
    p.add_argument("--kind", choices=["orders", "monthly", "product", "channel", "salesperson", "all"], default="monthly")
    p.add_argument("--out")
    p.add_argument("--out-dir", default="exports")
    p.set_defaults(func=cmd_export)

    p = sub.add_parser("report", help="full Markdown sales report")
    p.add_argument("csv")
    p.add_argument("--targets", help="JSON file: {dimension: {key: target}}")
    p.add_argument("--out")
    p.set_defaults(func=cmd_report)

    p = sub.add_parser("executive", help="one-page executive Markdown report")
    p.add_argument("csv")
    p.add_argument("--funnel", help="optional stage counts like visits=1000,orders=60")
    p.add_argument("--horizon", type=int, default=3)
    p.add_argument("--out")
    p.set_defaults(func=cmd_executive)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (ValueError, FileNotFoundError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
