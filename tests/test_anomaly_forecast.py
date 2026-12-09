import unittest
from datetime import date, timedelta
from decimal import Decimal

from sales_report_automation.aggregate import MonthlyTotal
from sales_report_automation.anomaly import (
    DailyRevenue,
    anomaly_days,
    daily_revenue_series,
    detect_anomalies,
    detect_both,
    iqr_fences,
    iqr_flags,
    series_stats,
    zscore_flags,
)
from sales_report_automation.forecast import (
    backtest,
    fit_linear_trend,
    forecast_months,
    mape,
    moving_average,
    naive_forecast,
)
from sales_report_automation.ingest import Order


def series(values, start=date(2026, 1, 1)):
    return [DailyRevenue(day=start + timedelta(days=i), amount=Decimal(str(v)), order_count=1)
            for i, v in enumerate(values)]


def mt(month, amount):
    return MonthlyTotal(month=month, amount=Decimal(str(amount)), order_count=1, quantity_total=1)


MONTHLY = [mt("2025-01", 100), mt("2025-02", 110), mt("2025-03", 120), mt("2025-04", 130),
           mt("2025-05", 140), mt("2025-06", 150), mt("2025-07", 160), mt("2025-08", 170)]


class DailySeriesTests(unittest.TestCase):
    def test_gap_filling(self):
        orders = [Order("A1", date(2026, 1, 1), "W", "o", "A", 1, Decimal("10")),
                  Order("A2", date(2026, 1, 4), "W", "o", "A", 1, Decimal("40"))]
        s = daily_revenue_series(orders)
        self.assertEqual(len(s), 4)
        self.assertEqual(s[1].amount, Decimal("0.00"))

    def test_no_gap_filling(self):
        orders = [Order("A1", date(2026, 1, 1), "W", "o", "A", 1, Decimal("10")),
                  Order("A2", date(2026, 1, 4), "W", "o", "A", 1, Decimal("40"))]
        self.assertEqual(len(daily_revenue_series(orders, fill_gaps=False)), 2)

    def test_empty_orders(self):
        self.assertEqual(daily_revenue_series([]), [])

    def test_same_day_aggregation(self):
        orders = [Order("A1", date(2026, 1, 1), "W", "o", "A", 1, Decimal("10")),
                  Order("A2", date(2026, 1, 1), "W", "o", "A", 1, Decimal("15"))]
        s = daily_revenue_series(orders)
        self.assertEqual(s[0].amount, Decimal("25.00"))
        self.assertEqual(s[0].order_count, 2)


class ZscoreTests(unittest.TestCase):
    def test_spike_flagged(self):
        flags = zscore_flags(series([100] * 20 + [1000]), threshold=2.0)
        self.assertEqual(len(flags), 1)
        self.assertEqual(flags[0].direction, "spike")

    def test_dip_flagged(self):
        flags = zscore_flags(series([100] * 20 + [1]), threshold=2.0)
        self.assertEqual(flags[0].direction, "dip")

    def test_constant_series_no_flags(self):
        self.assertEqual(zscore_flags(series([50] * 10)), [])

    def test_short_series_no_flags(self):
        self.assertEqual(zscore_flags(series([1, 1000])), [])

    def test_invalid_threshold_raises(self):
        with self.assertRaises(ValueError):
            zscore_flags(series([1, 2, 3]), threshold=0)

    def test_high_threshold_no_flags(self):
        self.assertEqual(zscore_flags(series([100] * 20 + [150]), threshold=10.0), [])


class IqrTests(unittest.TestCase):
    def test_outlier_flagged(self):
        flags = iqr_flags(series([10, 11, 12, 13, 14, 15, 16, 17, 100]))
        self.assertEqual(len(flags), 1)
        self.assertEqual(flags[0].amount, Decimal("100"))

    def test_fences_order(self):
        q1, q3, low, high = iqr_fences(series([1, 2, 3, 4, 5, 6, 7, 8]))
        self.assertLess(q1, q3)
        self.assertLess(low, q1)
        self.assertGreater(high, q3)

    def test_short_series_no_flags(self):
        self.assertEqual(iqr_flags(series([1, 2, 100])), [])

    def test_invalid_k_raises(self):
        with self.assertRaises(ValueError):
            iqr_fences(series([1, 2, 3]), k=0)

    def test_empty_fences_raise(self):
        with self.assertRaises(ValueError):
            iqr_fences([])

    def test_detect_dispatch(self):
        flags = detect_anomalies(series([10, 11, 12, 13, 14, 15, 16, 17, 100]), method="iqr", threshold=1.5)
        self.assertEqual(len(flags), 1)

    def test_detect_unknown_method_raises(self):
        with self.assertRaises(ValueError):
            detect_anomalies(series([1, 2, 3, 4]), method="magic")

    def test_detect_both_sorted(self):
        flags = detect_both(series([100] * 20 + [1000]))
        days = [f.day for f in flags]
        self.assertEqual(days, sorted(days))

    def test_anomaly_days_dedupes(self):
        flags = detect_both(series([100] * 20 + [1000]))
        self.assertEqual(len(anomaly_days(flags)), 1)

    def test_series_stats(self):
        stats = series_stats(series([10, 20, 30]))
        self.assertEqual(stats["mean"], 20.0)
        self.assertEqual(stats["max"], 30.0)

    def test_series_stats_empty(self):
        self.assertEqual(series_stats([])["days"], 0.0)


class TrendTests(unittest.TestCase):
    def test_perfect_line(self):
        fit = fit_linear_trend([100, 110, 120, 130])
        self.assertAlmostEqual(fit.slope, 10.0)
        self.assertAlmostEqual(fit.r_squared, 1.0)
        self.assertAlmostEqual(fit.residual_stdev, 0.0)

    def test_flat_line(self):
        fit = fit_linear_trend([50, 50, 50])
        self.assertAlmostEqual(fit.slope, 0.0)
        self.assertAlmostEqual(fit.predict_at(5), 50.0)

    def test_too_few_points_raises(self):
        with self.assertRaises(ValueError):
            fit_linear_trend([1])

    def test_moving_average(self):
        self.assertAlmostEqual(moving_average([1, 2, 3, 4], 2), 3.5)

    def test_moving_average_short_series(self):
        self.assertAlmostEqual(moving_average([10], 3), 10.0)

    def test_moving_average_invalid_window(self):
        with self.assertRaises(ValueError):
            moving_average([1, 2], 0)

    def test_moving_average_empty_raises(self):
        with self.assertRaises(ValueError):
            moving_average([], 3)


class ForecastTests(unittest.TestCase):
    def test_forecast_labels(self):
        result = forecast_months(MONTHLY, horizon=2)
        self.assertEqual([p.label for p in result.points], ["2025-09", "2025-10"])

    def test_forecast_trend_only(self):
        result = forecast_months(MONTHLY, horizon=1, blend_weight=1.0)
        self.assertEqual(result.points[0].point, Decimal("180.00"))

    def test_forecast_ma_only(self):
        result = forecast_months(MONTHLY, horizon=1, blend_weight=0.0, ma_window=3)
        self.assertEqual(result.points[0].point, Decimal("160.00"))

    def test_interval_contains_point(self):
        noisy = [mt(f"2025-0{i}", v) for i, v in enumerate([100, 130, 90, 140, 110, 160], start=1)]
        result = forecast_months(noisy, horizon=2)
        for point in result.points:
            self.assertLessEqual(point.lower, point.point)
            self.assertLessEqual(point.point, point.upper)

    def test_negative_trend_clamped(self):
        declining = [mt(f"2025-0{i}", v) for i, v in enumerate([500, 400, 300, 200, 100], start=1)]
        result = forecast_months(declining, horizon=3, blend_weight=1.0)
        self.assertTrue(all(p.point >= 0 for p in result.points))

    def test_invalid_horizon_raises(self):
        with self.assertRaises(ValueError):
            forecast_months(MONTHLY, horizon=0)

    def test_invalid_blend_raises(self):
        with self.assertRaises(ValueError):
            forecast_months(MONTHLY, blend_weight=1.5)

    def test_year_rollover_label(self):
        data = [mt("2025-11", 10), mt("2025-12", 20)]
        result = forecast_months(data, horizon=1)
        self.assertEqual(result.points[0].label, "2026-01")


class BacktestTests(unittest.TestCase):
    def test_mape_exact(self):
        self.assertAlmostEqual(mape([100, 200], [110, 180]), 0.1)

    def test_mape_skips_zero_actuals(self):
        self.assertAlmostEqual(mape([0, 100], [50, 100]), 0.0)

    def test_mape_all_zero_none(self):
        self.assertIsNone(mape([0, 0], [1, 2]))

    def test_mape_length_mismatch_raises(self):
        with self.assertRaises(ValueError):
            mape([1], [1, 2])

    def test_mape_empty_raises(self):
        with self.assertRaises(ValueError):
            mape([], [])

    def test_backtest_perfect_line(self):
        result = backtest(MONTHLY, holdout=2, blend_weight=1.0)
        self.assertAlmostEqual(result.mape, 0.0)
        self.assertEqual(result.mae, 0.0)

    def test_backtest_rows(self):
        result = backtest(MONTHLY, holdout=3)
        self.assertEqual(len(result.rows), 3)
        self.assertEqual(result.rows[0][0], "2025-06")

    def test_backtest_too_short_raises(self):
        with self.assertRaises(ValueError):
            backtest(MONTHLY[:3], holdout=3)

    def test_backtest_bias_sign(self):
        result = backtest(MONTHLY, holdout=2, blend_weight=0.0, ma_window=3)
        self.assertLess(result.bias, 0)

    def test_naive_forecast_seasonal(self):
        data = [mt("2025-01", 100), mt("2025-02", 110), mt("2026-01", 200)]
        points = naive_forecast(data, horizon=1)
        self.assertEqual(points[0].label, "2026-02")
        self.assertEqual(points[0].point, Decimal("110.00"))

    def test_naive_forecast_fallback_last(self):
        points = naive_forecast([mt("2025-01", 100)], horizon=1)
        self.assertEqual(points[0].point, Decimal("100.00"))

    def test_naive_empty_raises(self):
        with self.assertRaises(ValueError):
            naive_forecast([])


if __name__ == "__main__":
    unittest.main()
