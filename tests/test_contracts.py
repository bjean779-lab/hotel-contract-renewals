from datetime import date
from decimal import Decimal
from io import StringIO
from pathlib import Path

import pytest

from hotel_contract_renewals import load_contracts, spend_by_vendor, upcoming_deadlines
from hotel_contract_renewals.contracts import ContractError

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "contracts.csv"

SAMPLE = """vendor,service,start,end,notice_days,annual_cost
Harbor Networks,Guest Wi-Fi,2025-01-01,2027-01-31,90,38400.00
Northlight PMS,Property management system,2024-06-01,2026-12-31,60,24000.00
Harbor Networks,Staff internet,2025-01-01,2026-12-15,30,7200.00
"""


def test_load_example_csv():
    contracts = load_contracts(EXAMPLES)
    assert len(contracts) == 6
    first = contracts[0]
    assert first.vendor == "Harbor Networks"
    assert first.service == "Guest Wi-Fi"
    assert first.start == date(2025, 1, 1)
    assert first.end == date(2027, 1, 31)
    assert first.notice_days == 90
    assert first.annual_cost == Decimal("38400.00")
    assert first.notice_deadline == date(2026, 11, 2)


def test_load_accepts_dollar_signs_and_commas():
    csv_text = StringIO(
        "vendor,service,start,end,notice_days,annual_cost\n"
        "Acme,Wi-Fi,2025-01-01,2026-12-31,30,\"$12,500.50\"\n"
    )
    contracts = load_contracts(csv_text)
    assert contracts[0].annual_cost == Decimal("12500.50")


def test_load_skips_blank_rows():
    csv_text = StringIO(SAMPLE + ",,,,,\n")
    assert len(load_contracts(csv_text)) == 3


def test_missing_column_raises():
    csv_text = StringIO("vendor,service,start,end,annual_cost\nAcme,Wi-Fi,2025-01-01,2026-12-31,100\n")
    with pytest.raises(ContractError, match="missing required columns: notice_days"):
        load_contracts(csv_text)


def test_invalid_date_raises():
    csv_text = StringIO(
        "vendor,service,start,end,notice_days,annual_cost\n"
        "Acme,Wi-Fi,2025-01-01,31-12-2026,30,100\n"
    )
    with pytest.raises(ContractError, match="end must be YYYY-MM-DD"):
        load_contracts(csv_text)


def test_end_before_start_raises():
    csv_text = StringIO(
        "vendor,service,start,end,notice_days,annual_cost\n"
        "Acme,Wi-Fi,2026-12-31,2025-01-01,30,100\n"
    )
    with pytest.raises(ContractError, match="end date 2025-01-01 is before start date"):
        load_contracts(csv_text)


def test_upcoming_deadlines_are_inclusive():
    contracts = load_contracts(StringIO(SAMPLE))
    as_of = date(2026, 11, 1)
    # 45 days from 2026-11-01 is 2026-12-16.
    # PMS notice is 2026-12-31 minus 60 days = 2026-11-01 (included as the start of the window).
    # Staff internet renewal is 2026-12-15, which is inside 45 days, so it appears too.
    deadlines = upcoming_deadlines(contracts, within_days=45, as_of=as_of)
    by_key = {(item.kind, item.contract.service): item.date for item in deadlines}
    assert by_key[("notice", "Guest Wi-Fi")] == date(2026, 11, 2)
    assert by_key[("notice", "Staff internet")] == date(2026, 11, 15)
    assert by_key[("notice", "Property management system")] == date(2026, 11, 1)
    assert by_key[("renewal", "Staff internet")] == date(2026, 12, 15)
    assert ("renewal", "Property management system") not in by_key
    assert all(as_of <= item.date <= date(2026, 12, 16) for item in deadlines)


def test_upcoming_renewal_and_notice_can_both_appear():
    contracts = load_contracts(StringIO(SAMPLE))
    deadlines = upcoming_deadlines(contracts, within_days=60, as_of=date(2026, 11, 1))
    staff = [item for item in deadlines if item.contract.service == "Staff internet"]
    kinds = {item.kind: item.date for item in staff}
    assert kinds["notice"] == date(2026, 11, 15)
    assert kinds["renewal"] == date(2026, 12, 15)


def test_deadlines_outside_window_are_omitted():
    contracts = load_contracts(StringIO(SAMPLE))
    deadlines = upcoming_deadlines(contracts, within_days=10, as_of=date(2026, 6, 1))
    assert deadlines == []


def test_spend_by_vendor_sums_and_sorts():
    contracts = load_contracts(StringIO(SAMPLE))
    spend = spend_by_vendor(contracts)
    assert [(item.vendor, item.annual_cost) for item in spend] == [
        ("Harbor Networks", Decimal("45600.00")),
        ("Northlight PMS", Decimal("24000.00")),
    ]


def test_example_csv_spend_total():
    spend = spend_by_vendor(load_contracts(EXAMPLES))
    total = sum((item.annual_cost for item in spend), Decimal("0.00"))
    assert total == Decimal("86400.00")
