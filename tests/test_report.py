import unittest
from decimal import Decimal

from sales_report_automation.ingest import ingest_csv_text
from sales_report_automation.report import generate_markdown_report

CSV = """order_id,date,product,channel,salesperson,quantity,amount
A1,2026-01-05,Widget,online,Alice,2,200.00
A2,2026-02-05,Widget,retail,Bob,1,100.00
A2,2026-02-06,Widget,retail,Bob,1,999.00
"""


class TestReport(unittest.TestCase):
    def setUp(self):
        self.result = ingest_csv_text(CSV)
        self.report = generate_markdown_report(
            self.result.orders,
            targets_by_dimension={"product": {"Widget": Decimal("400.00")}},
            ingest_result=self.result,
        )

    def test_report_has_sections(self):
        for heading in ("## Overview", "## By Product", "## By Channel", "## By Salesperson", "## Monthly Comparison", "## Target Achievement"):
            self.assertIn(heading, self.report)

    def test_report_shows_total_and_rejects(self):
        self.assertIn("Total amount: 300.00", self.report)
        self.assertIn("Rejected rows: 1", self.report)
        self.assertIn("duplicate_order_id", self.report)

    def test_report_shows_achievement_rate(self):
        self.assertIn("75.00%", self.report)

    def test_report_without_targets_omits_section(self):
        report = generate_markdown_report(self.result.orders)
        self.assertNotIn("Target Achievement", report)


if __name__ == "__main__":
    unittest.main()
