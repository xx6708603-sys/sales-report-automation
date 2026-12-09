"""Monthly cohort retention tables (v2).

A cohort is the set of keys (customers, accounts, salespeople -- whatever
the caller maps orders to) whose first purchase falls in the same calendar
month. For each cohort we report, per month offset (0 = cohort month,
1 = next month, ...), how many cohort members were active again and the
retention rate. Offsets beyond the last observed month are omitted rather
than reported as zero, so "no data yet" is never confused with "churned".
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from .compare import _shift_month
from .ingest import Order


@dataclass(frozen=True)
class CohortEvent:
    """One purchase event attributed to a cohort key."""

    key: str
    day: date
    amount: Decimal = Decimal("0.00")


@dataclass(frozen=True)
class CohortRow:
    cohort_month: str
    cohort_size: int
    retained: tuple[int, ...]  # retained[offset] = active members at offset
    retention_rates: tuple[float, ...]
    revenue_by_offset: tuple[Decimal, ...]
    total_revenue: Decimal

    @property
    def max_offset(self) -> int:
        return len(self.retained) - 1

    def rate_at(self, offset: int) -> float | None:
        if 0 <= offset < len(self.retention_rates):
            return self.retention_rates[offset]
        return None


@dataclass(frozen=True)
class CohortTable:
    rows: tuple[CohortRow, ...]
    last_month: str

    def row_for(self, cohort_month: str) -> CohortRow | None:
        for row in self.rows:
            if row.cohort_month == cohort_month:
                return row
        return None

    @property
    def total_keys(self) -> int:
        return sum(row.cohort_size for row in self.rows)


def _month_of(day: date) -> str:
    return f"{day.year:04d}-{day.month:02d}"


def _month_offset(start_month: str, month: str) -> int:
    start_total = int(start_month[:4]) * 12 + int(start_month[5:7])
    total = int(month[:4]) * 12 + int(month[5:7])
    return total - start_total


def events_from_orders(
    orders: list[Order],
    key_of: Callable[[Order], str] | None = None,
) -> list[CohortEvent]:
    """Adapt orders to cohort events.

    ``key_of`` extracts the cohort key from an order. The default uses the
    salesperson field, which makes the table a "salesperson cohort" view;
    pass a customer-id mapping when customer data is available externally.
    """
    extract = key_of or (lambda order: order.salesperson)
    return [CohortEvent(key=extract(order), day=order.date, amount=order.amount) for order in orders]


def build_cohorts(events: list[CohortEvent]) -> CohortTable:
    """Build the retention table from purchase events.

    Empty input yields an empty table with last_month == "".
    """
    if not events:
        return CohortTable(rows=(), last_month="")
    first_month: dict[str, str] = {}
    active_months: dict[str, set[str]] = {}
    revenue: dict[tuple[str, str], Decimal] = {}
    last_month = ""
    for event in events:
        if not event.key.strip():
            raise ValueError("cohort event key must not be blank")
        month = _month_of(event.day)
        if month > last_month:
            last_month = month
        if event.key not in first_month or month < first_month[event.key]:
            first_month[event.key] = month
        active_months.setdefault(event.key, set()).add(month)
        revenue[(event.key, month)] = revenue.get((event.key, month), Decimal("0.00")) + event.amount

    cohorts: dict[str, list[str]] = {}
    for key, month in first_month.items():
        cohorts.setdefault(month, []).append(key)

    rows: list[CohortRow] = []
    for cohort_month in sorted(cohorts):
        members = cohorts[cohort_month]
        size = len(members)
        span = _month_offset(cohort_month, last_month)
        retained: list[int] = []
        rates: list[float] = []
        revenues: list[Decimal] = []
        for offset in range(span + 1):
            month = _shift_month(cohort_month, offset)
            active = sum(1 for key in members if month in active_months[key])
            retained.append(active)
            rates.append(active / size if size else 0.0)
            revenues.append(
                sum((revenue.get((key, month), Decimal("0.00")) for key in members), Decimal("0.00"))
            )
        rows.append(
            CohortRow(
                cohort_month=cohort_month,
                cohort_size=size,
                retained=tuple(retained),
                retention_rates=tuple(rates),
                revenue_by_offset=tuple(revenues),
                total_revenue=sum(revenues, Decimal("0.00")),
            )
        )
    return CohortTable(rows=tuple(rows), last_month=last_month)


def average_retention_at(table: CohortTable, offset: int) -> float | None:
    """Size-weighted average retention at a month offset across cohorts
    that have data for that offset. None when no cohort reaches it."""
    weighted = 0.0
    weight = 0
    for row in table.rows:
        rate = row.rate_at(offset)
        if rate is None:
            continue
        weighted += rate * row.cohort_size
        weight += row.cohort_size
    if weight == 0:
        return None
    return weighted / weight


def repeat_purchase_rate(events: list[CohortEvent]) -> float | None:
    """Share of keys with purchases in at least two distinct months."""
    if not events:
        return None
    months_by_key: dict[str, set[str]] = {}
    for event in events:
        months_by_key.setdefault(event.key, set()).add(_month_of(event.day))
    repeaters = sum(1 for months in months_by_key.values() if len(months) >= 2)
    return repeaters / len(months_by_key)


def cohort_revenue_share(table: CohortTable) -> list[tuple[str, float | None]]:
    """Each cohort's share of total revenue (None when total is zero)."""
    total = sum((row.total_revenue for row in table.rows), Decimal("0.00"))
    shares: list[tuple[str, float | None]] = []
    for row in table.rows:
        shares.append((row.cohort_month, float(row.total_revenue / total) if total > 0 else None))
    return shares


def render_cohort_markdown(table: CohortTable) -> str:
    """Render the retention table as a Markdown matrix of percentages."""
    lines = ["| Cohort | Size | " + " | ".join(f"M{i}" for i in range(_max_span(table) + 1)) + " |"]
    lines.append("| --- | ---: |" + " ---: |" * (_max_span(table) + 1))
    for row in table.rows:
        cells = [f"{rate * 100:.1f}%" for rate in row.retention_rates]
        cells += [""] * (_max_span(table) + 1 - len(cells))
        lines.append(f"| {row.cohort_month} | {row.cohort_size} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _max_span(table: CohortTable) -> int:
    if not table.rows:
        return 0
    return max(row.max_offset for row in table.rows)
