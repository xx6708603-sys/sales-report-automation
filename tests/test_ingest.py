import unittest
from decimal import Decimal

from sales_report_automation.ingest import ingest_csv_text, parse_amount, parse_date, parse_quantity

HEADER = "order_id,date,product,channel,salesperson,quantity,amount\n"


class TestIngest(unittest.TestCase):
    def test_valid_row_normalizes_amount_and_date(self):
        result = ingest_csv_text(HEADER + 'A1,2026/01/05,Widget,online,Alice,2,"¥1,200.50"\n')
        self.assertEqual(result.accepted_count, 1)
        self.assertEqual(result.orders[0].amount, Decimal("1200.50"))
        self.assertEqual(str(result.orders[0].date), "2026-01-05")

    def test_missing_field_rejected_with_reason(self):
        result = ingest_csv_text(HEADER + "A1,2026-01-05,,online,Alice,1,100\n")
        self.assertEqual(result.accepted_count, 0)
        self.assertTrue(result.rejects[0].reason.startswith("missing_field:"))

    def test_negative_amount_rejected(self):
        result = ingest_csv_text(HEADER + "A1,2026-01-05,Widget,online,Alice,1,-50\n")
        self.assertEqual(result.rejects[0].reason, "non_positive_amount")

    def test_zero_quantity_rejected(self):
        result = ingest_csv_text(HEADER + "A1,2026-01-05,Widget,online,Alice,0,100\n")
        self.assertEqual(result.rejects[0].reason, "non_positive_quantity")

    def test_duplicate_order_id_keeps_first(self):
        text = HEADER + "A1,2026-01-05,Widget,online,Alice,1,100\nA1,2026-01-06,Gadget,retail,Bob,1,200\n"
        result = ingest_csv_text(text)
        self.assertEqual(result.accepted_count, 1)
        self.assertEqual(result.orders[0].product, "Widget")
        self.assertEqual(result.rejects[0].reason, "duplicate_order_id")

    def test_invalid_date_rejected(self):
        result = ingest_csv_text(HEADER + "A1,not-a-date,Widget,online,Alice,1,100\n")
        self.assertEqual(result.rejects[0].reason, "invalid_date")

    def test_parenthesized_amount_is_negative(self):
        self.assertEqual(parse_amount("(100.00)"), Decimal("-100.00"))

    def test_parse_quantity_rejects_fraction(self):
        with self.assertRaises(ValueError):
            parse_quantity("1.5")

    def test_parse_date_supports_datetime(self):
        self.assertEqual(str(parse_date("2026-03-04 12:30:00")), "2026-03-04")


if __name__ == "__main__":
    unittest.main()
