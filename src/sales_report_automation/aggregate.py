"""Sales aggregation by product, channel and salesperson."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from .ingest import Order

DIMENSIONS = ("product", "channel", "salesperson")


@dataclass(frozen=True)
class Summary:
    key: str
    amount: Decimal
    order_count: int
    quantity_total: int

    @property
    def average_order_value(self) -> Decimal:
        if self.order_count == 0:
            return Decimal("0.00")
        return (self.amount / Decimal(self.order_count)).quantize(Decimal("0.01"))


@dataclass(frozen=True)
class MonthlyTotal:
    month: str
    amount: Decimal
    order_count: int
    quantity_total: int


def summarize_by(orders: list[Order], dimension: str) -> list[Summary]:
    if dimension not in DIMENSIONS:
        raise ValueError(f"unsupported dimension: {dimension!r}, expected one of {DIMENSIONS}")
    buckets: dict[str, dict[str, Decimal | int]] = {}
    for order in orders:
        key = getattr(order, dimension)
        bucket = buckets.setdefault(key, {"amount": Decimal("0.00"), "count": 0, "qty": 0})
        bucket["amount"] = bucket["amount"] + order.amount  # type: ignore[operator]
        bucket["count"] = int(bucket["count"]) + 1
        bucket["qty"] = int(bucket["qty"]) + order.quantity
    summaries = [
        Summary(key=key, amount=value["amount"], order_count=int(value["count"]), quantity_total=int(value["qty"]))  # type: ignore[arg-type]
        for key, value in buckets.items()
    ]
    summaries.sort(key=lambda item: (-item.amount, item.key))
    return summaries


def total_summary(orders: list[Order]) -> Summary:
    amount = sum((order.amount for order in orders), Decimal("0.00"))
    quantity = sum(order.quantity for order in orders)
    return Summary(key="TOTAL", amount=amount, order_count=len(orders), quantity_total=quantity)


def monthly_totals(orders: list[Order]) -> list[MonthlyTotal]:
    buckets: dict[str, dict[str, Decimal | int]] = {}
    for order in orders:
        month = f"{order.date.year:04d}-{order.date.month:02d}"
        bucket = buckets.setdefault(month, {"amount": Decimal("0.00"), "count": 0, "qty": 0})
        bucket["amount"] = bucket["amount"] + order.amount  # type: ignore[operator]
        bucket["count"] = int(bucket["count"]) + 1
        bucket["qty"] = int(bucket["qty"]) + order.quantity
    return [
        MonthlyTotal(month=month, amount=buckets[month]["amount"], order_count=int(buckets[month]["count"]), quantity_total=int(buckets[month]["qty"]))  # type: ignore[arg-type]
        for month in sorted(buckets)
    ]
