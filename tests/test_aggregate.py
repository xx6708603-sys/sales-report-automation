import unittest
from datetime import date
from decimal import Decimal

from sales_report_automation.aggregate import monthly_totals, summarize_by, total_summary
from sales_report_automation.ingest import Order


def make_order(order_id, day, product, channel, person, qty, amount):
    return Order(order_id=order_id, date=day, product=product, channel=channel, salesperson=person, quantity=qty, amount=Decimal(amount))


ORDERS = [
    make_order("1", date(2026, 1, 3), "Widget", "online", "Alice", 2, "100.00"),
    make_order("2", date(2026, 1, 20), "Widget", "retail", "Bob", 1, "50.00"),
    make_order("3", date(2026, 2, 2), "Gadget", "online", "Alice", 3, "90.00"),
]


class TestAggregate(unittest.TestCase):
    def test_summarize_by_product(self):
        result = summarize_by(ORDERS, "product")
        self.assertEqual(result[0].key, "Widget")
        self.assertEqual(result[0].amount, Decimal("150.00"))
        self.assertEqual(result[0].order_count, 2)
        self.assertEqual(result[0].average_order_value, Decimal("75.00"))

    def test_summarize_by_salesperson(self):
        result = {item.key: item for item in summarize_by(ORDERS, "salesperson")}
        self.assertEqual(result["Alice"].amount, Decimal("190.00"))
        self.assertEqual(result["Alice"].quantity_total, 5)

    def test_total_summary(self):
        total = total_summary(ORDERS)
        self.assertEqual(total.amount, Decimal("240.00"))
        self.assertEqual(total.order_count, 3)
        self.assertEqual(total.average_order_value, Decimal("80.00"))

    def test_monthly_totals_sorted(self):
        monthly = monthly_totals(ORDERS)
        self.assertEqual([item.month for item in monthly], ["2026-01", "2026-02"])
        self.assertEqual(monthly[0].amount, Decimal("150.00"))

    def test_invalid_dimension_raises(self):
        with self.assertRaises(ValueError):
            summarize_by(ORDERS, "region")

    def test_empty_orders(self):
        self.assertEqual(summarize_by([], "product"), [])
        self.assertEqual(total_summary([]).average_order_value, Decimal("0.00"))


if __name__ == "__main__":
    unittest.main()
