# hotel-contract-renewals

A small Python library and command-line tool that reads a CSV of hotel vendor contracts and lists upcoming renewal dates and cancellation-notice dates. It also totals annual spend by vendor.

By Jean Bessard (Techorph, https://techorph.com).

## Install

From this repository:

```bash
python3 -m pip install -e ".[dev]"
```

Requires Python 3.10 or later.

## CSV format

The file must have a header row with these columns:

- `vendor`
- `service`
- `start` (YYYY-MM-DD)
- `end` (YYYY-MM-DD)
- `notice_days` (whole number of days before `end` when cancellation notice is due)
- `annual_cost` (number; `$` and commas are allowed; quote the field if it contains commas)

Empty rows are skipped.

## Command line

```bash
hotel-contract-renewals examples/contracts.csv
hotel-contract-renewals examples/contracts.csv --within 60 --as-of 2026-11-28
hotel-contract-renewals examples/contracts.csv --spend-only
hotel-contract-renewals examples/contracts.csv --deadlines-only
```

`--within` is the number of days to look ahead from the as-of date (default: 90). Both ends of that window are included. `--as-of` defaults to today.

## Library

```python
from datetime import date
from hotel_contract_renewals import load_contracts, upcoming_deadlines, spend_by_vendor

contracts = load_contracts("examples/contracts.csv")
deadlines = upcoming_deadlines(contracts, within_days=90, as_of=date(2026, 11, 28))
spend = spend_by_vendor(contracts)

for item in deadlines:
    print(item.kind, item.date, item.contract.vendor, item.contract.service)

for item in spend:
    print(item.vendor, item.annual_cost)
```

A deadline `kind` is `notice` (last day to give cancellation notice) or `renewal` (contract end date). One contract can produce both if both dates fall in the window.

## Example CSV

```csv
vendor,service,start,end,notice_days,annual_cost
Harbor Networks,Guest Wi-Fi,2025-01-01,2027-01-31,90,38400.00
Northlight PMS,Property management system,2024-06-01,2026-12-31,60,24000.00
Keyline Access,Door locks and access control,2025-03-15,2027-03-14,30,9600.00
Harbor Networks,Staff internet,2025-01-01,2026-12-15,30,7200.00
ClearCall,Phone system,2023-09-01,2026-08-31,45,5400.00
SafeWatch,Fire alarm monitoring,2025-07-01,2027-06-30,60,1800.00
```

## Tests

```bash
python3 -m pytest
```

## License

MIT License. Copyright (c) 2026 Jean Bessard.
