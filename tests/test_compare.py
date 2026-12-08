import unittest
from decimal import Decimal

from sales_report_automation.aggregate import MonthlyTotal
from sales_report_automation.compare import compare_months, compute_achievement


def monthly(month, amount):
    return MonthlyTotal(month=month, amount=Decimal(amount), order_count=1, quantity_total=1)


class TestCompare(unittest.TestCase):
    def test_mom_rate(self):
        result = compare_months([monthly("2026-01", "100.00"), monthly("2026-02", "150.00")])
        self.assertIsNone(result[0].mom_rate)
        self.assertEqual(result[1].mom_change, Decimal("50.00"))
        self.assertEqual(result[1].mom_rate, Decimal("0.5000"))

    def test_yoy_rate(self):
        result = compare_months([monthly("2025-02", "80.00"), monthly("2026-02", "100.00")])
        self.assertEqual(result[1].yoy_rate, Decimal("0.2500"))

    def test_zero_base_returns_none_rate(self):
        result = compare_months([monthly("2026-01", "0.00"), monthly("2026-02", "50.00")])
        self.assertEqual(result[1].mom_change, Decimal("50.00"))
        self.assertIsNone(result[1].mom_rate)

    def test_missing_previous_month_is_none(self):
        result = compare_months([monthly("2026-03", "100.00")])
        self.assertIsNone(result[0].mom_change)
        self.assertIsNone(result[0].yoy_change)

    def test_achievement_rate_and_gap(self):
        result = compute_achievement({"Widget": Decimal("80.00")}, {"Widget": Decimal("100.00")})
        self.assertEqual(result[0].rate, Decimal("0.8000"))
        self.assertEqual(result[0].gap, Decimal("20.00"))

    def test_achievement_zero_target(self):
        result = compute_achievement({"Widget": Decimal("10.00")}, {"Widget": Decimal("0.00")})
        self.assertIsNone(result[0].rate)
        self.assertEqual(result[0].gap, Decimal("-10.00"))

    def test_achievement_includes_target_only_keys(self):
        result = compute_achievement({}, {"Gadget": Decimal("50.00")})
        self.assertEqual(result[0].actual, Decimal("0.00"))
        self.assertEqual(result[0].rate, Decimal("0.0000"))


if __name__ == "__main__":
    unittest.main()
