"""Runnable demo: ingest a sample CSV and print a full Markdown report.

Run from the repository root:
    PYTHONPATH=src python3 examples/demo.py
"""

import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sales_report_automation import generate_markdown_report, ingest_csv_text

SAMPLE_CSV = """order_id,date,product,channel,salesperson,quantity,amount
A1001,2025-02-10,Widget,online,Alice,2,400.00
A1002,2025-02-18,Gadget,retail,Bob,1,150.00
A1003,2026-01-06,Widget,online,Alice,3,600.00
A1004,2026-01-21,Gadget,partner,Carol,2,320.00
A1005,2026-02-03,Widget,retail,Bob,1,220.00
A1006,2026-02-14,Gadget,online,Alice,4,640.00
A1006,2026-02-15,Gadget,online,Alice,1,999.00
A1007,2026-02-20,Widget,online,,1,100.00
A1008,2026-02-22,Gadget,retail,Bob,1,-80.00
"""

TARGETS = {
    "product": {"Widget": Decimal("1500.00"), "Gadget": Decimal("1200.00")},
    "salesperson": {"Alice": Decimal("1800.00"), "Bob": Decimal("500.00"), "Carol": Decimal("400.00")},
}


def main() -> None:
    result = ingest_csv_text(SAMPLE_CSV)
    print(f"Accepted: {result.accepted_count}  Rejected: {result.rejected_count}")
    for reject in result.rejects:
        print(f"  row {reject.row_number}: {reject.reason}")
    print()
    print(generate_markdown_report(result.orders, targets_by_dimension=TARGETS, ingest_result=result), end="")


if __name__ == "__main__":
    main()
