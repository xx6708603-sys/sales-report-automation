import unittest
from datetime import date
from decimal import Decimal

from sales_report_automation.cohort import (
    CohortEvent,
    average_retention_at,
    build_cohorts,
    cohort_revenue_share,
    events_from_orders,
    render_cohort_markdown,
    repeat_purchase_rate,
)
from sales_report_automation.funnel import (
    FunnelStage,
    analyze_funnel,
    compare_funnels,
    funnel_from_counts,
    funnel_stage_shares,
    rank_drop_offs,
    required_top_for_target,
)
from sales_report_automation.ingest import Order


def funnel():
    return analyze_funnel([
        FunnelStage("visits", 1000),
        FunnelStage("leads", 400),
        FunnelStage("quotes", 200),
        FunnelStage("orders", 50),
    ])


class FunnelTests(unittest.TestCase):
    def test_step_conversion(self):
        self.assertAlmostEqual(funnel().steps[0].conversion_rate, 0.4)

    def test_overall_rate(self):
        self.assertAlmostEqual(funnel().overall_rate, 0.05)

    def test_total_drop_off(self):
        self.assertEqual(funnel().total_drop_off, 950)

    def test_worst_step(self):
        self.assertEqual(funnel().worst_step.from_stage, "quotes")

    def test_biggest_leak(self):
        self.assertEqual(funnel().biggest_leak.from_stage, "visits")
        self.assertEqual(funnel().biggest_leak.drop_off, 600)

    def test_drop_off_rate(self):
        self.assertAlmostEqual(funnel().steps[2].drop_off_rate, 0.75)

    def test_zero_base_rate_none(self):
        report = analyze_funnel([FunnelStage("a", 0), FunnelStage("b", 0)])
        self.assertIsNone(report.steps[0].conversion_rate)
        self.assertIsNone(report.overall_rate)

    def test_gained_stage_warns(self):
        report = analyze_funnel([FunnelStage("a", 10), FunnelStage("b", 20)])
        self.assertTrue(report.steps[0].gained)
        self.assertEqual(len(report.warnings), 1)

    def test_too_few_stages_raises(self):
        with self.assertRaises(ValueError):
            analyze_funnel([FunnelStage("a", 1)])

    def test_negative_count_raises(self):
        with self.assertRaises(ValueError):
            analyze_funnel([FunnelStage("a", -1), FunnelStage("b", 1)])

    def test_duplicate_names_raise(self):
        with self.assertRaises(ValueError):
            analyze_funnel([FunnelStage("a", 1), FunnelStage("a", 1)])

    def test_blank_name_raises(self):
        with self.assertRaises(ValueError):
            analyze_funnel([FunnelStage(" ", 1), FunnelStage("b", 1)])

    def test_from_counts(self):
        report = funnel_from_counts({"a": 100, "b": 25}, ["a", "b"])
        self.assertAlmostEqual(report.overall_rate, 0.25)

    def test_from_counts_missing_raises(self):
        with self.assertRaises(ValueError):
            funnel_from_counts({"a": 1}, ["a", "b"])

    def test_rank_drop_offs_worst_first(self):
        ranked = rank_drop_offs(funnel())
        self.assertEqual(ranked[0].from_stage, "quotes")

    def test_rank_drop_offs_zero_base_last(self):
        report = analyze_funnel([FunnelStage("a", 0), FunnelStage("b", 0), FunnelStage("c", 5)])
        ranked = rank_drop_offs(report)
        self.assertIsNone(ranked[-1].drop_off_rate)

    def test_required_top(self):
        self.assertEqual(required_top_for_target(funnel(), 100), 2000)

    def test_required_top_zero_target(self):
        self.assertEqual(required_top_for_target(funnel(), 0), 0)

    def test_required_top_unreachable(self):
        report = analyze_funnel([FunnelStage("a", 100), FunnelStage("b", 0)])
        self.assertIsNone(required_top_for_target(report, 10))

    def test_required_top_negative_raises(self):
        with self.assertRaises(ValueError):
            required_top_for_target(funnel(), -1)

    def test_stage_shares(self):
        shares = dict(funnel_stage_shares(funnel()))
        self.assertAlmostEqual(shares["orders"], 0.05)
        self.assertAlmostEqual(shares["visits"], 1.0)

    def test_compare_funnels_delta(self):
        after = analyze_funnel([FunnelStage("visits", 1000), FunnelStage("leads", 500),
                                FunnelStage("quotes", 200), FunnelStage("orders", 50)])
        rows = compare_funnels(funnel(), after)
        self.assertAlmostEqual(rows[0][3], 0.1)

    def test_compare_funnels_mismatch_raises(self):
        other = analyze_funnel([FunnelStage("x", 1), FunnelStage("y", 1)])
        with self.assertRaises(ValueError):
            compare_funnels(funnel(), other)


def events():
    return [
        CohortEvent("c1", date(2025, 1, 5), Decimal("100")),
        CohortEvent("c1", date(2025, 2, 5), Decimal("50")),
        CohortEvent("c1", date(2025, 3, 5), Decimal("50")),
        CohortEvent("c2", date(2025, 1, 9), Decimal("200")),
        CohortEvent("c3", date(2025, 2, 2), Decimal("80")),
        CohortEvent("c3", date(2025, 3, 2), Decimal("80")),
    ]


class CohortTests(unittest.TestCase):
    def setUp(self):
        self.table = build_cohorts(events())

    def test_cohort_sizes(self):
        self.assertEqual(self.table.row_for("2025-01").cohort_size, 2)
        self.assertEqual(self.table.row_for("2025-02").cohort_size, 1)

    def test_retention_offset0_is_full(self):
        self.assertEqual(self.table.row_for("2025-01").retention_rates[0], 1.0)

    def test_retention_offset1(self):
        self.assertEqual(self.table.row_for("2025-01").retained[1], 1)

    def test_retention_offset2(self):
        self.assertAlmostEqual(self.table.row_for("2025-01").retention_rates[2], 0.5)

    def test_later_cohort_shorter_span(self):
        self.assertEqual(self.table.row_for("2025-02").max_offset, 1)

    def test_rate_at_out_of_range_none(self):
        self.assertIsNone(self.table.row_for("2025-02").rate_at(5))

    def test_total_keys(self):
        self.assertEqual(self.table.total_keys, 3)

    def test_last_month(self):
        self.assertEqual(self.table.last_month, "2025-03")

    def test_revenue_by_offset(self):
        self.assertEqual(self.table.row_for("2025-01").revenue_by_offset[0], Decimal("300"))

    def test_total_revenue(self):
        self.assertEqual(self.table.row_for("2025-02").total_revenue, Decimal("160"))

    def test_empty_events(self):
        table = build_cohorts([])
        self.assertEqual(table.rows, ())
        self.assertEqual(table.last_month, "")

    def test_blank_key_raises(self):
        with self.assertRaises(ValueError):
            build_cohorts([CohortEvent(" ", date(2025, 1, 1))])

    def test_average_retention(self):
        self.assertAlmostEqual(average_retention_at(self.table, 1), 2 / 3)

    def test_average_retention_no_data_none(self):
        self.assertIsNone(average_retention_at(self.table, 9))

    def test_repeat_purchase_rate(self):
        self.assertAlmostEqual(repeat_purchase_rate(events()), 2 / 3)

    def test_repeat_purchase_rate_empty_none(self):
        self.assertIsNone(repeat_purchase_rate([]))

    def test_revenue_share(self):
        shares = dict(cohort_revenue_share(self.table))
        self.assertAlmostEqual(shares["2025-01"], 400 / 560)

    def test_render_markdown(self):
        text = render_cohort_markdown(self.table)
        self.assertIn("2025-01", text)
        self.assertIn("100.0%", text)

    def test_events_from_orders_default_key(self):
        orders = [Order("A1", date(2025, 1, 1), "W", "online", "Alice", 1, Decimal("10"))]
        ev = events_from_orders(orders)
        self.assertEqual(ev[0].key, "Alice")

    def test_events_from_orders_custom_key(self):
        orders = [Order("A1", date(2025, 1, 1), "W", "online", "Alice", 1, Decimal("10"))]
        ev = events_from_orders(orders, key_of=lambda o: o.channel)
        self.assertEqual(ev[0].key, "online")


if __name__ == "__main__":
    unittest.main()
