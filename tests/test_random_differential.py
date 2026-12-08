"""Randomized differential tests against an independent brute-force reference.

The reference implementations below use plain loops and share no code with
the package under test, so a bug in the package cannot be mirrored here.
"""

import random
import unittest
from datetime import date
from decimal import Decimal

from sales_report_automation.aggregate import monthly_totals, summarize_by
from sales_report_automation.compare import compare_months, compute_achievement
from sales_report_automation.ingest import Order

PRODUCTS = ["Widget", "Gadget", "Gizmo", "Doohickey"]
CHANNELS = ["online", "retail", "partner"]
PEOPLE = ["Alice", "Bob", "Carol", "Dave"]


def random_orders(rng: random.Random, count: int) -> list[Order]:
    orders = []
    for index in range(count):
        year = rng.choice([2025, 2026])
        month = rng.randint(1, 12)
        day = rng.randint(1, 28)
        amount = Decimal(rng.randint(1, 100000)) / Decimal(100)
        orders.append(
            Order(
                order_id=f"R{index}",
                date=date(year, month, day),
                product=rng.choice(PRODUCTS),
                channel=rng.choice(CHANNELS),
                salesperson=rng.choice(PEOPLE),
                quantity=rng.randint(1, 10),
                amount=amount.quantize(Decimal("0.01")),
            )
        )
    return orders


def brute_summarize(orders, dimension):
    totals = {}
    for order in orders:
        key = getattr(order, dimension)
        amount, count, qty = totals.get(key, (Decimal("0.00"), 0, 0))
        totals[key] = (amount + order.amount, count + 1, qty + order.quantity)
    return totals


def brute_monthly(orders):
    totals = {}
    for order in orders:
        month = "%04d-%02d" % (order.date.year, order.date.month)
        totals[month] = totals.get(month, Decimal("0.00")) + order.amount
    return totals


def brute_shift(month, delta):
    year = int(month[0:4])
    mon = int(month[5:7])
    index = year * 12 + mon - 1 + delta
    return "%04d-%02d" % (index // 12, index % 12 + 1)


def brute_compare(monthly_amounts):
    expected = {}
    for month, amount in monthly_amounts.items():
        entry = {}
        prev = brute_shift(month, -1)
        if prev in monthly_amounts:
            base = monthly_amounts[prev]
            entry["mom_change"] = amount - base
            entry["mom_rate"] = None if base == 0 else ((amount - base) / base).quantize(Decimal("0.0001"))
        last_year = brute_shift(month, -12)
        if last_year in monthly_amounts:
            base = monthly_amounts[last_year]
            entry["yoy_change"] = amount - base
            entry["yoy_rate"] = None if base == 0 else ((amount - base) / base).quantize(Decimal("0.0001"))
        expected[month] = entry
    return expected


class TestRandomDifferential(unittest.TestCase):
    def test_summaries_match_brute_force(self):
        for seed in range(30):
            rng = random.Random(seed)
            orders = random_orders(rng, rng.randint(0, 120))
            for dimension in ("product", "channel", "salesperson"):
                expected = brute_summarize(orders, dimension)
                actual = {item.key: (item.amount, item.order_count, item.quantity_total) for item in summarize_by(orders, dimension)}
                self.assertEqual(actual, expected, f"seed={seed} dimension={dimension}")
                for item in summarize_by(orders, dimension):
                    expected_aov = (item.amount / Decimal(item.order_count)).quantize(Decimal("0.01"))
                    self.assertEqual(item.average_order_value, expected_aov)

    def test_monthly_and_comparison_match_brute_force(self):
        for seed in range(30, 60):
            rng = random.Random(seed)
            orders = random_orders(rng, rng.randint(1, 150))
            expected_monthly = brute_monthly(orders)
            actual_monthly = {item.month: item.amount for item in monthly_totals(orders)}
            self.assertEqual(actual_monthly, expected_monthly, f"seed={seed}")
            expected_compare = brute_compare(expected_monthly)
            for item in compare_months(monthly_totals(orders)):
                expected = expected_compare[item.month]
                self.assertEqual(item.mom_change, expected.get("mom_change"), f"seed={seed} month={item.month}")
                self.assertEqual(item.mom_rate, expected.get("mom_rate"), f"seed={seed} month={item.month}")
                self.assertEqual(item.yoy_change, expected.get("yoy_change"), f"seed={seed} month={item.month}")
                self.assertEqual(item.yoy_rate, expected.get("yoy_rate"), f"seed={seed} month={item.month}")

    def test_achievement_matches_brute_force(self):
        for seed in range(60, 80):
            rng = random.Random(seed)
            orders = random_orders(rng, rng.randint(0, 80))
            actual_by_key = {key: value[0] for key, value in brute_summarize(orders, "product").items()}
            targets = {product: Decimal(rng.randint(0, 50000)) / Decimal(100) for product in PRODUCTS}
            targets["Unseen"] = Decimal("123.45")
            for item in compute_achievement(actual_by_key, targets):
                expected_actual = actual_by_key.get(item.key, Decimal("0.00"))
                expected_target = targets.get(item.key, Decimal("0.00"))
                self.assertEqual(item.actual, expected_actual)
                self.assertEqual(item.gap, expected_target - expected_actual)
                if expected_target == 0:
                    self.assertIsNone(item.rate)
                else:
                    self.assertEqual(item.rate, (expected_actual / expected_target).quantize(Decimal("0.0001")))


if __name__ == "__main__":
    unittest.main()
