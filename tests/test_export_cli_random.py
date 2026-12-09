import io
import random
import statistics
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from sales_report_automation.aggregate import MonthlyTotal
from sales_report_automation.anomaly import DailyRevenue, iqr_flags, zscore_flags
from sales_report_automation.cli import main
from sales_report_automation.executive import generate_executive_report
from sales_report_automation.export import (
    BOM,
    export_all_csvs,
    export_monthly_csv,
    export_orders_csv,
    export_summary_csv,
    guard_cell,
    rows_to_csv_text,
)
from sales_report_automation.forecast import backtest, mape
from sales_report_automation.funnel import FunnelStage, analyze_funnel
from sales_report_automation.ingest import Order, ingest_csv_text
from sales_report_automation.periods import compare_periods, growth_rate


def order(oid, day, product="Widget", channel="online", person="Alice", qty=1, amount="100.00"):
    return Order(oid, day, product, channel, person, qty, Decimal(amount))


class GuardTests(unittest.TestCase):
    def test_equals_guarded(self):
        self.assertEqual(guard_cell("=SUM(A1:A9)"), "'=SUM(A1:A9)")

    def test_plus_guarded(self):
        self.assertTrue(guard_cell("+1+1").startswith("'"))

    def test_minus_text_guarded(self):
        self.assertTrue(guard_cell("-2+3").startswith("'"))

    def test_at_guarded(self):
        self.assertTrue(guard_cell("@SUM(A1)").startswith("'"))

    def test_whitespace_prefixed_formula_guarded(self):
        self.assertTrue(guard_cell("  =1+1").startswith("'"))

    def test_tab_prefixed_formula_guarded(self):
        self.assertTrue(guard_cell("\t=1+1").startswith("'"))

    def test_plain_text_untouched(self):
        self.assertEqual(guard_cell("Widget"), "Widget")

    def test_negative_decimal_stays_numeric(self):
        self.assertEqual(guard_cell(Decimal("-80.00")), "-80.00")

    def test_int_passthrough(self):
        self.assertEqual(guard_cell(42), "42")

    def test_none_becomes_empty(self):
        self.assertEqual(guard_cell(None), "")

    def test_bool_rendered(self):
        self.assertEqual(guard_cell(True), "TRUE")


class ExportTests(unittest.TestCase):
    def setUp(self):
        self.orders = [order("A1", date(2026, 1, 5)), order("A2", date(2026, 2, 5), product="=Evil", amount="50.00")]

    def test_bom_present(self):
        self.assertTrue(export_orders_csv(self.orders).startswith(BOM))

    def test_bom_optional(self):
        self.assertFalse(rows_to_csv_text([["a"]], excel_bom=False).startswith(BOM))

    def test_formula_product_guarded(self):
        text = export_summary_csv(self.orders, "product")
        self.assertIn("'=Evil", text)

    def test_monthly_export_header(self):
        text = export_monthly_csv(self.orders)
        self.assertIn("month,amount,order_count", text)

    def test_orders_round_trip(self):
        clean = [order("A1", date(2026, 1, 5)), order("A2", date(2026, 2, 5), amount="50.00")]
        result = ingest_csv_text(export_orders_csv(clean).lstrip(BOM))
        self.assertEqual(result.accepted_count, 2)
        self.assertEqual(result.orders[1].amount, Decimal("50.00"))

    def test_export_all_writes_files(self):
        with TemporaryDirectory() as tmp:
            outputs = export_all_csvs(self.orders, tmp)
            self.assertEqual(len(outputs), 5)
            for path in outputs.values():
                self.assertTrue(Path(path).exists())

    def test_crlf_line_endings(self):
        self.assertIn("\r\n", export_orders_csv(self.orders))


class ExecutiveTests(unittest.TestCase):
    def setUp(self):
        self.orders = [
            order(f"A{i}", date(2025, 1, 1) + timedelta(days=30 * i), amount=str(100 + 10 * i))
            for i in range(8)
        ]

    def test_sections_present(self):
        text = generate_executive_report(self.orders)
        for heading in ("## Headline", "## Period Growth", "## Cohort Retention", "## Revenue Anomalies", "## Forecast"):
            self.assertIn(heading, text)

    def test_funnel_section(self):
        funnel = analyze_funnel([FunnelStage("visits", 100), FunnelStage("orders", 10)])
        text = generate_executive_report(self.orders, funnel=funnel)
        self.assertIn("## Funnel Conversion", text)
        self.assertIn("10.00%", text)

    def test_empty_orders_report(self):
        self.assertIn("No orders", generate_executive_report([]))

    def test_short_series_forecast_note(self):
        text = generate_executive_report(self.orders[:2])
        self.assertIn("Not enough months", text)


class CliTests(unittest.TestCase):
    def _run(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def _csv_file(self, tmp):
        path = Path(tmp) / "orders.csv"
        path.write_text(
            "order_id,date,product,channel,salesperson,quantity,amount\n"
            "A1,2025-01-05,Widget,online,Alice,1,100.00\n"
            "A2,2025-02-05,Widget,online,Alice,1,150.00\n"
            "A3,2025-03-05,Gadget,retail,Bob,1,120.00\n"
            "A4,2025-04-05,Gadget,retail,Bob,1,180.00\n"
            "A5,2025-05-05,Widget,online,Alice,1,200.00\n",
            encoding="utf-8",
        )
        return str(path)

    def test_summary(self):
        with TemporaryDirectory() as tmp:
            code, out, _ = self._run(["summary", self._csv_file(tmp)])
        self.assertEqual(code, 0)
        self.assertIn("orders=5", out)

    def test_compare(self):
        with TemporaryDirectory() as tmp:
            code, out, _ = self._run(["compare", self._csv_file(tmp)])
        self.assertEqual(code, 0)
        self.assertIn("2025-02", out)

    def test_compare_quarters(self):
        with TemporaryDirectory() as tmp:
            code, out, _ = self._run(["compare", self._csv_file(tmp), "--quarters"])
        self.assertEqual(code, 0)
        self.assertIn("2025-Q1", out)

    def test_funnel(self):
        code, out, _ = self._run(["funnel", "--stages", "visits=1000,orders=50"])
        self.assertEqual(code, 0)
        self.assertIn("overall=5.00%", out)

    def test_funnel_bad_spec(self):
        code, _, err = self._run(["funnel", "--stages", "visits1000"])
        self.assertEqual(code, 2)

    def test_cohort(self):
        with TemporaryDirectory() as tmp:
            code, out, _ = self._run(["cohort", self._csv_file(tmp)])
        self.assertEqual(code, 0)
        self.assertIn("Cohort", out)

    def test_anomaly(self):
        with TemporaryDirectory() as tmp:
            code, out, _ = self._run(["anomaly", self._csv_file(tmp)])
        self.assertEqual(code, 0)
        self.assertIn("flags=", out)

    def test_forecast_with_backtest(self):
        with TemporaryDirectory() as tmp:
            code, out, _ = self._run(["forecast", self._csv_file(tmp), "--backtest", "--holdout", "2"])
        self.assertEqual(code, 0)
        self.assertIn("backtest", out)

    def test_export_to_file(self):
        with TemporaryDirectory() as tmp:
            target = str(Path(tmp) / "monthly.csv")
            code, _, _ = self._run(["export", self._csv_file(tmp), "--kind", "monthly", "--out", target])
            self.assertEqual(code, 0)
            self.assertTrue(Path(target).read_text(encoding="utf-8").startswith(BOM))

    def test_executive(self):
        with TemporaryDirectory() as tmp:
            code, out, _ = self._run(["executive", self._csv_file(tmp), "--funnel", "visits=100,orders=10"])
        self.assertEqual(code, 0)
        self.assertIn("Executive", out)

    def test_missing_file_exit_2(self):
        code, _, err = self._run(["summary", "/nonexistent/orders.csv"])
        self.assertEqual(code, 2)


class RandomOracleTests(unittest.TestCase):
    def test_growth_vs_brute_force(self):
        rng = random.Random(20261210)
        for _ in range(50):
            months = []
            year, mon = 2024, 1
            for _i in range(rng.randint(2, 24)):
                months.append(MonthlyTotal(f"{year:04d}-{mon:02d}", Decimal(rng.randint(0, 5000)), 1, 1))
                mon += 1
                if mon > 12:
                    mon, year = 1, year + 1
            by_month = {m.month: m.amount for m in months}
            for row in compare_periods(months):
                y, mo = int(row.month[:4]), int(row.month[5:7])
                prev_total = y * 12 + (mo - 1) - 1
                prev = f"{prev_total // 12:04d}-{prev_total % 12 + 1:02d}"
                if prev in by_month:
                    expected = growth_rate(row.amount, by_month[prev])
                    self.assertEqual(row.mom_rate, expected)
                    self.assertEqual(row.mom_change, row.amount - by_month[prev])
                else:
                    self.assertIsNone(row.mom_rate)

    def test_funnel_rates_vs_naive(self):
        rng = random.Random(42)
        for _ in range(50):
            counts = sorted((rng.randint(0, 5000) for _ in range(5)), reverse=True)
            stages = [FunnelStage(f"s{i}", c) for i, c in enumerate(counts)]
            report = analyze_funnel(stages)
            for step, (a, b) in zip(report.steps, zip(counts, counts[1:])):
                if a == 0:
                    self.assertIsNone(step.conversion_rate)
                else:
                    self.assertAlmostEqual(step.conversion_rate, b / a)
                self.assertEqual(step.drop_off, a - b)
            if counts[0] > 0:
                self.assertAlmostEqual(report.overall_rate, counts[-1] / counts[0])

    def test_forecast_mape_vs_manual(self):
        rng = random.Random(7)
        for _ in range(30):
            months = []
            base = rng.uniform(50, 500)
            for i in range(10):
                months.append(MonthlyTotal(f"2025-{i + 1:02d}", Decimal(str(round(base + i * rng.uniform(-5, 15), 2))), 1, 1))
            result = backtest(months, holdout=3)
            terms = [abs(float(a) - float(f)) / abs(float(a)) for _, a, f in result.rows if a != 0]
            expected = statistics.fmean(terms) if terms else None
            if expected is None:
                self.assertIsNone(result.mape)
            else:
                self.assertAlmostEqual(result.mape, expected)
            self.assertAlmostEqual(mape([float(a) for _, a, _ in result.rows],
                                        [float(f) for _, _, f in result.rows]), expected)

    def test_anomaly_vs_reference(self):
        rng = random.Random(99)
        for _ in range(30):
            values = [rng.uniform(50, 150) for _ in range(40)]
            values[rng.randrange(40)] = rng.uniform(800, 1200)
            s = [DailyRevenue(date(2026, 1, 1) + timedelta(days=i), Decimal(str(round(v, 2))), 1)
                 for i, v in enumerate(values)]
            # reference z-score implementation
            vals = [float(x.amount) for x in s]
            mean = statistics.fmean(vals)
            sd = statistics.pstdev(vals)
            expected = {s[i].day for i, v in enumerate(vals) if sd > 0 and abs((v - mean) / sd) >= 2.5}
            got = {f.day for f in zscore_flags(s, 2.5)}
            self.assertEqual(got, expected)
            # reference IQR implementation
            ordered = sorted(vals)
            def q(p):
                pos = p * (len(ordered) - 1)
                lo = int(pos)
                hi = min(lo + 1, len(ordered) - 1)
                return ordered[lo] + (ordered[hi] - ordered[lo]) * (pos - lo)
            q1, q3 = q(0.25), q(0.75)
            iqr = q3 - q1
            expected_iqr = {s[i].day for i, v in enumerate(vals) if v > q3 + 1.5 * iqr or v < q1 - 1.5 * iqr}
            self.assertEqual({f.day for f in iqr_flags(s, 1.5)}, expected_iqr)

    def test_cohort_vs_naive(self):
        from sales_report_automation.cohort import CohortEvent, build_cohorts
        rng = random.Random(1234)
        events = []
        for k in range(30):
            start = rng.randint(1, 6)
            for m in range(start, 13):
                if rng.random() < 0.5:
                    events.append(CohortEvent(f"c{k}", date(2025, m, 15), Decimal("10")))
        table = build_cohorts(events)
        # naive: first month per key, active months per key
        first = {}
        active = {}
        for e in events:
            month = f"{e.day.year:04d}-{e.day.month:02d}"
            first[e.key] = min(first.get(e.key, month), month)
            active.setdefault(e.key, set()).add(month)
        for row in table.rows:
            members = [k for k, fm in first.items() if fm == row.cohort_month]
            self.assertEqual(row.cohort_size, len(members))
            for offset, retained in enumerate(row.retained):
                total = int(row.cohort_month[:4]) * 12 + (int(row.cohort_month[5:7]) - 1) + offset
                month = f"{total // 12:04d}-{total % 12 + 1:02d}"
                expected = sum(1 for k in members if month in active[k])
                self.assertEqual(retained, expected)


if __name__ == "__main__":
    unittest.main()
