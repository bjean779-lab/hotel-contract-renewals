from pathlib import Path

from hotel_contract_renewals.cli import main

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "contracts.csv"


def test_cli_lists_notice_and_renewal_and_spend(capsys):
    code = main([str(EXAMPLES), "--as-of", "2026-11-01", "--within", "90"])
    assert code == 0
    output = capsys.readouterr().out
    assert "Upcoming deadlines within 90 days of 2026-11-01" in output
    assert "Cancellation notice" in output
    assert "Harbor Networks" in output
    assert "Guest Wi-Fi" in output
    assert "Northlight PMS" in output
    assert "Annual spend by vendor" in output
    assert "86,400.00" in output
    assert "Total" in output


def test_cli_deadlines_only_hides_spend(capsys):
    code = main([str(EXAMPLES), "--as-of", "2026-11-01", "--deadlines-only"])
    assert code == 0
    output = capsys.readouterr().out
    assert "Upcoming deadlines" in output
    assert "Annual spend by vendor" not in output


def test_cli_spend_only_hides_deadlines(capsys):
    code = main([str(EXAMPLES), "--spend-only"])
    assert code == 0
    output = capsys.readouterr().out
    assert "Annual spend by vendor" in output
    assert "Upcoming deadlines" not in output


def test_cli_reports_missing_file(capsys):
    code = main(["/tmp/does-not-exist-hotel-contracts.csv"])
    assert code == 1
    err = capsys.readouterr().err
    assert "error:" in err
    assert "Could not read" in err


def test_cli_rejects_bad_as_of(capsys):
    code = main([str(EXAMPLES), "--as-of", "11/01/2026"])
    assert code == 2
    assert "YYYY-MM-DD" in capsys.readouterr().err
