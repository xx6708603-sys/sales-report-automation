# Changelog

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
