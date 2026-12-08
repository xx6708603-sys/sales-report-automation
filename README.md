# sales-report-automation

Zero-dependency Python 3.11+ toolkit that turns raw order CSV exports into a
clean, auditable sales report: ingestion with rejection reasons, summaries by
product / channel / salesperson, month-over-month and year-over-year
comparison, target achievement, and a Markdown report.

## Use cases

- Sales operations teams that receive daily or monthly order exports from an
  ERP, CRM or e-commerce backend and currently rebuild the same pivot tables
  by hand.
- Small e-commerce sellers who need product, channel and salesperson rollups
  plus target tracking without a BI platform.
- Freelance data-automation work: drop the library into a client script,
  point it at their CSV, and deliver a Markdown report they can paste into
  Notion, Lark/Feishu, GitHub or email.

## Install

No third-party dependencies. Clone the repository and either install it or
run it straight from the source tree:

```bash
pip install .
# or, without installing:
PYTHONPATH=src python3 examples/demo.py
```

Requires Python 3.11 or newer.

## Quick start

```python
from decimal import Decimal
from sales_report_automation import generate_markdown_report, ingest_csv_file

result = ingest_csv_file("orders.csv")
print(result.accepted_count, result.rejected_count)
report = generate_markdown_report(
    result.orders,
    targets_by_dimension={"product": {"Widget": Decimal("1500.00")}},
    ingest_result=result,
)
print(report)
```

Input CSV columns: `order_id,date,product,channel,salesperson,quantity,amount`.
Amounts may carry currency symbols and thousands separators (for example
`¥1,200.50`); dates may be `YYYY-MM-DD`, `YYYY/MM/DD` or include a time part.
Rows with missing fields, non-positive quantity or amount, invalid dates or
amounts, or a duplicate `order_id` are rejected with a recorded reason instead
of silently corrupting totals.

## Real example

The output below is the verbatim output of `PYTHONPATH=src python3 examples/demo.py`:

```text
Accepted: 6  Rejected: 3
  row 8: duplicate_order_id
  row 9: missing_field:salesperson
  row 10: non_positive_amount

# Sales Report

## Overview

- Total amount: 2,330.00
- Orders: 6
- Quantity sold: 13
- Average order value: 388.33
- Rejected rows: 3

## By Product

| Key | Amount | Orders | Quantity | Avg Order Value |
| --- | ---: | ---: | ---: | ---: |
| Widget | 1,220.00 | 3 | 6 | 406.67 |
| Gadget | 1,110.00 | 3 | 7 | 370.00 |

## By Channel

| Key | Amount | Orders | Quantity | Avg Order Value |
| --- | ---: | ---: | ---: | ---: |
| online | 1,640.00 | 3 | 9 | 546.67 |
| retail | 370.00 | 2 | 2 | 185.00 |
| partner | 320.00 | 1 | 2 | 320.00 |

## By Salesperson

| Key | Amount | Orders | Quantity | Avg Order Value |
| --- | ---: | ---: | ---: | ---: |
| Alice | 1,640.00 | 3 | 9 | 546.67 |
| Bob | 370.00 | 2 | 2 | 185.00 |
| Carol | 320.00 | 1 | 2 | 320.00 |

## Monthly Comparison (MoM / YoY)

| Month | Amount | MoM Change | MoM Rate | YoY Change | YoY Rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2025-02 | 550.00 | n/a | n/a | n/a | n/a |
| 2026-01 | 920.00 | n/a | n/a | n/a | n/a |
| 2026-02 | 860.00 | -60.00 | -6.52% | +310.00 | 56.36% |

## Target Achievement

### product

| Key | Actual | Target | Achievement Rate | Gap |
| --- | ---: | ---: | ---: | ---: |
| Widget | 1,220.00 | 1,500.00 | 81.33% | 280.00 |
| Gadget | 1,110.00 | 1,200.00 | 92.50% | 90.00 |

### salesperson

| Key | Actual | Target | Achievement Rate | Gap |
| --- | ---: | ---: | ---: | ---: |
| Alice | 1,640.00 | 1,800.00 | 91.11% | 160.00 |
| Bob | 370.00 | 500.00 | 74.00% | 130.00 |
| Carol | 320.00 | 400.00 | 80.00% | 80.00 |

## Rejected Rows

| Row | Reason |
| ---: | --- |
| 8 | duplicate_order_id |
| 9 | missing_field:salesperson |
| 10 | non_positive_amount |
```

## How it works

- `ingest.py` — CSV parsing and cleaning: amount/date/quantity normalization,
  missing / negative / duplicate handling, per-row rejection reasons.
- `aggregate.py` — summaries by product, channel and salesperson (amount,
  order count, quantity, average order value) plus monthly totals. Money is
  `Decimal`, never float.
- `compare.py` — MoM and YoY change and rate per month (a zero base yields a
  `None` rate, rendered as `n/a`, never a division error), and target
  achievement rate with gap per dimension key.
- `report.py` — deterministic Markdown report: overview, three dimension
  tables, monthly comparison, target achievement, rejected rows.

## Tests

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

The suite includes randomized differential tests
(`tests/test_random_differential.py`) that generate random order sets and
compare every summary, monthly total, MoM/YoY figure and achievement value
against an independent brute-force reference implementation written inside
the test file.

## Limitations

- CSV input only; Excel, database and API ingestion are not included.
- One currency per file: amounts are normalized to plain decimals, with no
  FX conversion.
- Refunds and returns are treated as non-positive amounts and rejected;
  model them as separate positive return orders if you need net reporting.
- Dates are interpreted as calendar dates in the file's own timezone; there
  is no timezone conversion.
- Targets are supplied by the caller as dictionaries; there is no target
  file format or forecasting.

## Monetization / service fit

This repository is built to support paid data-automation services:

- One-off report automation gigs: adapt `ingest.py` column mapping to a
  client's export format and deliver a scheduled Markdown/HTML report.
- Retainer reporting: wrap `generate_markdown_report` in a cron job or
  serverless function that emails the weekly sales pack automatically.
- Upsell path: add Excel output, charts, cohort or refund handling as paid
  extensions on top of the tested core.

Because the core is zero-dependency and differential-tested, it runs
anywhere Python 3.11+ runs and its numbers can be defended line by line
when a client questions a total.

## Roadmap

- Excel (.xlsx) input and output via an optional extra.
- Refund/return netting mode.
- Weekly and quarterly comparison periods alongside monthly.
- HTML report template with charts.
- CLI entry point (`sales-report orders.csv --targets targets.json`).

## License

MIT. See [LICENSE](LICENSE).
