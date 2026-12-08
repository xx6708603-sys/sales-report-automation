"""Order CSV ingestion and cleaning.

Normalizes amount, date and quantity fields, records a rejection reason
for every row that cannot be accepted, and drops duplicate order ids
(keeping the first occurrence).
"""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

REQUIRED_FIELDS = ("order_id", "date", "product", "channel", "salesperson", "quantity", "amount")

_DATE_FORMATS = (
    "%Y-%m-%d",
    "%Y/%m/%d",
    "%Y-%m-%d %H:%M:%S",
    "%Y/%m/%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S",
    "%d/%m/%Y",
    "%m/%d/%Y",
)

_AMOUNT_STRIP = re.compile(r"[¥$€,\s]")


@dataclass(frozen=True)
class Order:
    order_id: str
    date: date
    product: str
    channel: str
    salesperson: str
    quantity: int
    amount: Decimal


@dataclass(frozen=True)
class Reject:
    row_number: int
    reason: str
    raw: dict[str, str]


@dataclass
class IngestResult:
    orders: list[Order] = field(default_factory=list)
    rejects: list[Reject] = field(default_factory=list)

    @property
    def accepted_count(self) -> int:
        return len(self.orders)

    @property
    def rejected_count(self) -> int:
        return len(self.rejects)


def parse_amount(raw: str) -> Decimal:
    cleaned = _AMOUNT_STRIP.sub("", raw.strip())
    if cleaned.startswith("(") and cleaned.endswith(")"):
        cleaned = "-" + cleaned[1:-1]
    value = Decimal(cleaned)
    return value.quantize(Decimal("0.01"))


def parse_date(raw: str) -> date:
    text = raw.strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"unrecognized date format: {raw!r}")


def parse_quantity(raw: str) -> int:
    text = raw.strip().replace(",", "")
    value = Decimal(text)
    if value != value.to_integral_value():
        raise ValueError(f"quantity is not an integer: {raw!r}")
    return int(value)


def _clean_row(row: dict[str, str | None]) -> dict[str, str]:
    cleaned: dict[str, str] = {}
    for key, value in row.items():
        if key is None:
            continue
        cleaned[key.strip().lower()] = (value or "").strip()
    return cleaned


def ingest_rows(rows: list[dict[str, str | None]]) -> IngestResult:
    result = IngestResult()
    seen_ids: set[str] = set()
    for index, raw_row in enumerate(rows, start=2):
        row = _clean_row(raw_row)
        missing = [name for name in REQUIRED_FIELDS if not row.get(name)]
        if missing:
            result.rejects.append(Reject(index, f"missing_field:{','.join(missing)}", dict(row)))
            continue
        order_id = row["order_id"]
        if order_id in seen_ids:
            result.rejects.append(Reject(index, "duplicate_order_id", dict(row)))
            continue
        try:
            order_date = parse_date(row["date"])
        except ValueError:
            result.rejects.append(Reject(index, "invalid_date", dict(row)))
            continue
        try:
            quantity = parse_quantity(row["quantity"])
        except (ValueError, InvalidOperation):
            result.rejects.append(Reject(index, "invalid_quantity", dict(row)))
            continue
        if quantity <= 0:
            result.rejects.append(Reject(index, "non_positive_quantity", dict(row)))
            continue
        try:
            amount = parse_amount(row["amount"])
        except (ValueError, InvalidOperation):
            result.rejects.append(Reject(index, "invalid_amount", dict(row)))
            continue
        if amount <= 0:
            result.rejects.append(Reject(index, "non_positive_amount", dict(row)))
            continue
        seen_ids.add(order_id)
        result.orders.append(
            Order(
                order_id=order_id,
                date=order_date,
                product=row["product"],
                channel=row["channel"],
                salesperson=row["salesperson"],
                quantity=quantity,
                amount=amount,
            )
        )
    return result


def ingest_csv_text(text: str) -> IngestResult:
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None:
        return IngestResult()
    return ingest_rows(list(reader))


def ingest_csv_file(path: str | Path) -> IngestResult:
    text = Path(path).read_text(encoding="utf-8-sig")
    return ingest_csv_text(text)
