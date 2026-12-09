import unittest
from decimal import Decimal

from sales_report_automation.aggregate import MonthlyTotal
from sales_report_automation.periods import (
    cagr,
    compare_periods,
    compare_quarters,
    growth_rate,
    growth_summary,
    quarter_totals,
    rolling_sum,
)


def mt(month, amount):
    return MonthlyTotal(month=month, amount=Decimal(str(amount)), order_count=1, quantity_total=1)


SERIES = [mt("2025-01", 100), mt("2025-02", 150), mt("2025-03", 120), mt("2025-04", 180),
          mt("2026-01", 200), mt("2026-02", 100), mt("2026-03", 300), mt("2026-04", 240)]


class GrowthRateTests(unittest.TestCase):
    def test_positive_growth(self):
        self.assertEqual(growth_rate(Decimal("150"), Decimal("100")), Decimal("0.5000"))

    def test_negative_growth(self):
        self.assertEqual(growth_rate(Decimal("80"), Decimal("100")), Decimal("-0.2000"))

    def test_zero_base_nonzero_current_is_none(self):
        self.assertIsNone(growth_rate(Decimal("10"), Decimal("0")))

    def test_zero_base_zero_current_is_zero(self):
        self.assertEqual(growth_rate(Decimal("0"), Decimal("0")), Decimal("0.0000"))

    def test_drop_to_zero_is_minus_one(self):
        self.assertEqual(growth_rate(Decimal("0"), Decimal("50")), Decimal("-1.0000"))

    def test_unchanged_is_zero(self):
        self.assertEqual(growth_rate(Decimal("42"), Decimal("42")), Decimal("0.0000"))


class ComparePeriodsTests(unittest.TestCase):
    def setUp(self):
        self.rows = {r.month: r for r in compare_periods(SERIES)}

    def test_mom_rate(self):
        self.assertEqual(self.rows["2025-02"].mom_rate, Decimal("0.5000"))

    def test_mom_change(self):
        self.assertEqual(self.rows["2025-03"].mom_change, Decimal("-30.00"))

    def test_yoy_rate(self):
        self.assertEqual(self.rows["2026-01"].yoy_rate, Decimal("1.0000"))

    def test_qoq_uses_minus_three_months(self):
        # 2025-04 (180) vs 2025-01 (100) = +80%
        self.assertEqual(self.rows["2025-04"].qoq_rate, Decimal("0.8000"))

    def test_first_month_has_no_mom(self):
        self.assertIsNone(self.rows["2025-01"].mom_rate)
        self.assertIsNone(self.rows["2025-01"].mom_change)

    def test_gap_month_breaks_mom(self):
        # 2026-01 has no 2025-12 predecessor
        self.assertIsNone(self.rows["2026-01"].mom_rate)

    def test_rolling3_amount(self):
        self.assertEqual(self.rows["2025-03"].rolling3_amount, Decimal("370.00"))

    def test_rolling3_none_when_incomplete(self):
        self.assertIsNone(self.rows["2025-02"].rolling3_amount)

    def test_rolling3_rate(self):
        # rolling3 at 2026-04 = 100+300+240=640; at 2026-01 incomplete (gap) -> None
        self.assertIsNone(self.rows["2026-04"].rolling3_rate)

    def test_sorted_output(self):
        months = [r.month for r in compare_periods(list(reversed(SERIES)))]
        self.assertEqual(months, sorted(months))

    def test_empty_input(self):
        self.assertEqual(compare_periods([]), [])


class QuarterTests(unittest.TestCase):
    def test_quarter_totals(self):
        quarters = dict(quarter_totals(SERIES))
        self.assertEqual(quarters["2025-Q1"], Decimal("370.00"))
        self.assertEqual(quarters["2025-Q2"], Decimal("180.00"))

    def test_quarter_partial_sums_present_months(self):
        quarters = dict(quarter_totals([mt("2025-05", 10)]))
        self.assertEqual(quarters, {"2025-Q2": Decimal("10.00")})

    def test_compare_quarters_qoq(self):
        rows = {r.quarter: r for r in compare_quarters(SERIES)}
        self.assertEqual(rows["2025-Q2"].qoq_change, Decimal("-190.00"))

    def test_compare_quarters_yoy(self):
        rows = {r.quarter: r for r in compare_quarters(SERIES)}
        self.assertEqual(rows["2026-Q1"].yoy_change, Decimal("230.00"))

    def test_first_quarter_no_qoq(self):
        rows = compare_quarters(SERIES)
        self.assertIsNone(rows[0].qoq_rate)


class RollingTests(unittest.TestCase):
    def test_window_one(self):
        result = rolling_sum(SERIES, 1)
        self.assertEqual(len(result), len(SERIES))

    def test_window_three_skips_gaps(self):
        months = [m for m, _ in rolling_sum(SERIES, 3)]
        self.assertNotIn("2026-02", months)

    def test_invalid_window_raises(self):
        with self.assertRaises(ValueError):
            rolling_sum(SERIES, 0)


class SummaryTests(unittest.TestCase):
    def test_growth_summary_latest(self):
        summary = growth_summary(SERIES)
        self.assertEqual(summary.latest_month, "2026-04")
        self.assertEqual(summary.latest_amount, Decimal("240.00"))

    def test_growth_summary_best_worst(self):
        summary = growth_summary(SERIES)
        self.assertEqual(summary.best_mom_month, "2026-03")
        self.assertEqual(summary.worst_mom_month, "2026-02")

    def test_growth_summary_counts(self):
        summary = growth_summary(SERIES)
        self.assertEqual(summary.positive_mom_months, 3)
        self.assertEqual(summary.negative_mom_months, 3)

    def test_growth_summary_empty_raises(self):
        with self.assertRaises(ValueError):
            growth_summary([])

    def test_cagr_doubling(self):
        series = [mt("2025-01", 100), mt("2025-02", 200)]
        self.assertEqual(cagr(series), Decimal("1.0000"))

    def test_cagr_single_month_none(self):
        self.assertIsNone(cagr([mt("2025-01", 100)]))

    def test_cagr_zero_start_none(self):
        self.assertIsNone(cagr([mt("2025-01", 0), mt("2025-02", 100)]))

    def test_cagr_zero_end(self):
        self.assertEqual(cagr([mt("2025-01", 100), mt("2025-02", 0)]), Decimal("-1.0000"))


if __name__ == "__main__":
    unittest.main()
