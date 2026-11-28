"""Load vendor contracts from a CSV and compute deadlines and spend."""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Iterable, TextIO, Union

REQUIRED_COLUMNS = (
    "vendor",
    "service",
    "start",
    "end",
    "notice_days",
    "annual_cost",
)

Source = Union[str, Path, TextIO]


class ContractError(ValueError):
    """Raised when a contracts CSV cannot be read or a row is invalid."""


@dataclass(frozen=True)
class Contract:
    vendor: str
    service: str
    start: date
    end: date
    notice_days: int
    annual_cost: Decimal
    row_number: int = 0

    @property
    def notice_deadline(self) -> date:
        """Last day to give cancellation notice before the contract end date."""
        return self.end - timedelta(days=self.notice_days)


@dataclass(frozen=True)
class Deadline:
    kind: str  # "notice" or "renewal"
    date: date
    contract: Contract

    def days_until(self, as_of: date) -> int:
        return (self.date - as_of).days


@dataclass(frozen=True)
class VendorSpend:
    vendor: str
    annual_cost: Decimal


def load_contracts(source: Source) -> list[Contract]:
    """Load contracts from a CSV file path or file object."""
    if isinstance(source, (str, Path)):
        path = Path(source)
        try:
            text = path.read_text(encoding="utf-8-sig")
        except OSError as exc:
            raise ContractError(f"Could not read {path}: {exc}") from exc
        return _parse_csv(io.StringIO(text), origin=str(path))
    return _parse_csv(source, origin=getattr(source, "name", "csv"))


def upcoming_deadlines(
    contracts: Iterable[Contract],
    *,
    within_days: int = 90,
    as_of: date | None = None,
) -> list[Deadline]:
    """Return notice and renewal dates from as_of through as_of + within_days.

    Dates are inclusive. A contract can produce both a notice deadline and a
    renewal date if both fall in the window.
    """
    if within_days < 0:
        raise ContractError("within_days must be 0 or greater.")
    start = as_of or date.today()
    end = start + timedelta(days=within_days)
    results: list[Deadline] = []
    for contract in contracts:
        notice = contract.notice_deadline
        if start <= notice <= end:
            results.append(Deadline(kind="notice", date=notice, contract=contract))
        if start <= contract.end <= end:
            results.append(Deadline(kind="renewal", date=contract.end, contract=contract))
    results.sort(key=lambda item: (item.date, item.kind, item.contract.vendor, item.contract.service))
    return results


def spend_by_vendor(contracts: Iterable[Contract]) -> list[VendorSpend]:
    """Sum annual cost by vendor, highest spend first."""
    totals: dict[str, Decimal] = {}
    for contract in contracts:
        totals[contract.vendor] = totals.get(contract.vendor, Decimal("0")) + contract.annual_cost
    return [
        VendorSpend(vendor=vendor, annual_cost=total)
        for vendor, total in sorted(totals.items(), key=lambda item: (-item[1], item[0]))
    ]


def _parse_csv(handle: TextIO, *, origin: str) -> list[Contract]:
    reader = csv.DictReader(_clean_lines(handle))
    if reader.fieldnames is None:
        raise ContractError(f"{origin} has no header row.")
    columns = [_normalize_column(name) for name in reader.fieldnames]
    missing = [name for name in REQUIRED_COLUMNS if name not in columns]
    if missing:
        raise ContractError(
            f"{origin} is missing required columns: {', '.join(missing)}. "
            f"Expected: {', '.join(REQUIRED_COLUMNS)}."
        )
    if len(columns) != len(set(columns)):
        raise ContractError(f"{origin} has duplicate column names.")

    contracts: list[Contract] = []
    for index, raw_row in enumerate(reader, start=2):
        row = {_normalize_column(key): (value or "").strip() for key, value in raw_row.items()}
        if not any(row.get(name) for name in REQUIRED_COLUMNS):
            continue
        contracts.append(_row_to_contract(row, row_number=index, origin=origin))
    return contracts


def _clean_lines(handle: TextIO) -> Iterable[str]:
    for line in handle:
        yield line


def _normalize_column(name: str | None) -> str:
    return (name or "").strip().lower()


def _row_to_contract(row: dict[str, str], *, row_number: int, origin: str) -> Contract:
    prefix = f"{origin} row {row_number}"
    vendor = row.get("vendor") or ""
    service = row.get("service") or ""
    if not vendor:
        raise ContractError(f"{prefix}: vendor is required.")
    if not service:
        raise ContractError(f"{prefix}: service is required.")
    start = _parse_date(row.get("start") or "", field="start", prefix=prefix)
    end = _parse_date(row.get("end") or "", field="end", prefix=prefix)
    if end < start:
        raise ContractError(f"{prefix}: end date {end.isoformat()} is before start date {start.isoformat()}.")
    notice_days = _parse_int(row.get("notice_days") or "", field="notice_days", prefix=prefix)
    if notice_days < 0:
        raise ContractError(f"{prefix}: notice_days must be 0 or greater.")
    annual_cost = _parse_money(row.get("annual_cost") or "", field="annual_cost", prefix=prefix)
    if annual_cost < 0:
        raise ContractError(f"{prefix}: annual_cost must be 0 or greater.")
    return Contract(
        vendor=vendor,
        service=service,
        start=start,
        end=end,
        notice_days=notice_days,
        annual_cost=annual_cost,
        row_number=row_number,
    )


def _parse_date(value: str, *, field: str, prefix: str) -> date:
    if not value:
        raise ContractError(f"{prefix}: {field} is required (use YYYY-MM-DD).")
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ContractError(f"{prefix}: {field} must be YYYY-MM-DD, got {value!r}.") from exc


def _parse_int(value: str, *, field: str, prefix: str) -> int:
    if not value:
        raise ContractError(f"{prefix}: {field} is required.")
    try:
        return int(value)
    except ValueError as exc:
        raise ContractError(f"{prefix}: {field} must be a whole number, got {value!r}.") from exc


def _parse_money(value: str, *, field: str, prefix: str) -> Decimal:
    if not value:
        raise ContractError(f"{prefix}: {field} is required.")
    cleaned = value.replace("$", "").replace(",", "").strip()
    try:
        amount = Decimal(cleaned)
    except InvalidOperation as exc:
        raise ContractError(f"{prefix}: {field} must be a number, got {value!r}.") from exc
    return amount.quantize(Decimal("0.01"))
