# Changelog

## 2.0.0 - 2026-12-10

- Multi-period comparison: MoM/YoY/QoQ growth with explicit zero-division
  semantics, calendar-quarter comparison, rolling 3-month sums, growth
  summary and CAGR.
- Funnel conversion analysis: step rates, overall conversion, drop-off
  ranking, data-quality warnings for gaining stages, and required-top
  sizing for a target outcome.
- Monthly cohort retention tables: first-purchase cohorts, retention by
  month offset, revenue by offset, repeat-purchase rate.
- Daily-revenue anomaly flags: z-score and IQR methods with configurable
  thresholds, gap-filled daily series and descriptive statistics.
- Forecasting: OLS linear trend blended with a moving average, naive
  prediction intervals from residual spread, holdout backtest with MAPE,
  and a seasonal-naive baseline.
- Excel-compatible CSV export: UTF-8 BOM, CRLF endings, and a
  formula-injection guard for cells starting with =, +, - or @.
- Markdown executive report combining headline growth, top contributors,
  funnel, cohort retention, anomalies and forecast with backtest error.
- CLI with summary/compare/funnel/cohort/anomaly/forecast/export/report/
  executive subcommands (`python -m sales_report_automation`).
- Benchmark script (20,000 orders), CI workflow content, llms.txt.
- Test suite grows from 29 to 191 tests, including randomized oracle
  tests for growth, funnel rates, forecast MAPE and anomaly flags.

## 0.1.0 - 2026-12-09

- CSV order ingestion with amount/date/quantity normalization, missing,
  non-positive and duplicate handling, and per-row rejection reasons.
- Sales summaries by product, channel and salesperson with amount, order
  count, quantity and average order value.
- Monthly totals with month-over-month and year-over-year comparison,
  including zero-base handling.
- Target achievement rate and gap by dimension.
- Markdown report generation with rejected-row listing.
- Randomized differential tests against an independent brute-force reference.
