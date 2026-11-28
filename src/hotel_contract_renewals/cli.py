"""Command line entry point for hotel-contract-renewals."""

from __future__ import annotations

import argparse
import sys
from datetime import date, datetime
from decimal import Decimal

from hotel_contract_renewals.contracts import (
    ContractError,
    Deadline,
    VendorSpend,
    load_contracts,
    spend_by_vendor,
    upcoming_deadlines,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="hotel-contract-renewals",
        description=(
            "Read a CSV of vendor contracts and list upcoming renewal and "
            "cancellation-notice dates, plus annual spend by vendor."
        ),
    )
    parser.add_argument("csv", help="Path to a contracts CSV file.")
    parser.add_argument(
        "--within",
        type=int,
        default=90,
        metavar="DAYS",
        help="Include deadlines from the as-of date through this many days (default: 90).",
    )
    parser.add_argument(
        "--as-of",
        dest="as_of",
        default=None,
        metavar="YYYY-MM-DD",
        help="Date to measure from (default: today).",
    )
    parser.add_argument(
        "--spend-only",
        action="store_true",
        help="Show only annual spend by vendor.",
    )
    parser.add_argument(
        "--deadlines-only",
        action="store_true",
        help="Show only upcoming deadlines.",
    )
    args = parser.parse_args(argv)

    if args.within < 0:
        print("error: --within must be 0 or greater.", file=sys.stderr)
        return 2

    as_of = date.today()
    if args.as_of:
        try:
            as_of = datetime.strptime(args.as_of, "%Y-%m-%d").date()
        except ValueError:
            print("error: --as-of must be YYYY-MM-DD.", file=sys.stderr)
            return 2

    try:
        contracts = load_contracts(args.csv)
    except ContractError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    show_deadlines = not args.spend_only
    show_spend = not args.deadlines_only
    sections: list[str] = []

    if show_deadlines:
        deadlines = upcoming_deadlines(contracts, within_days=args.within, as_of=as_of)
        sections.append(_format_deadlines(deadlines, within_days=args.within, as_of=as_of))
    if show_spend:
        sections.append(_format_spend(spend_by_vendor(contracts)))

    print("\n\n".join(sections))
    return 0


def _format_deadlines(deadlines: list[Deadline], *, within_days: int, as_of: date) -> str:
    header = (
        f"Upcoming deadlines within {within_days} days of {as_of.isoformat()}"
    )
    if not deadlines:
        return f"{header}\nNone."

    rows = [
        [
            "Date",
            "Kind",
            "Vendor",
            "Service",
            "Days",
            "Annual cost",
        ]
    ]
    for item in deadlines:
        kind = "Cancellation notice" if item.kind == "notice" else "Renewal"
        rows.append(
            [
                item.date.isoformat(),
                kind,
                item.contract.vendor,
                item.contract.service,
                str(item.days_until(as_of)),
                _money(item.contract.annual_cost),
            ]
        )
    return header + "\n" + _table(rows)


def _format_spend(items: list[VendorSpend]) -> str:
    header = "Annual spend by vendor"
    if not items:
        return f"{header}\nNone."
    rows = [["Vendor", "Annual cost"]]
    total = Decimal("0.00")
    for item in items:
        rows.append([item.vendor, _money(item.annual_cost)])
        total += item.annual_cost
    rows.append(["Total", _money(total)])
    return header + "\n" + _table(rows)


def _money(value: Decimal) -> str:
    return f"{value:,.2f}"


def _table(rows: list[list[str]]) -> str:
    widths = [max(len(row[index]) for row in rows) for index in range(len(rows[0]))]
    lines: list[str] = []
    for row_index, row in enumerate(rows):
        line = "  ".join(cell.ljust(widths[index]) for index, cell in enumerate(row))
        lines.append(line.rstrip())
        if row_index == 0:
            lines.append("  ".join("-" * width for width in widths))
    return "\n".join(lines)


if __name__ == "__main__":
    sys.exit(main())
