"""Tests for the schema and CSV writer."""

import csv
import io

from financial_assistance.schema import CSV_HEADERS, Transaction
from financial_assistance.writer import write_transactions


def make_tx(**kwargs) -> Transaction:
    defaults = dict(
        date="2024-01-15",
        description="Coffee shop",
        amount=-42.50,
        currency="NOK",
        provider="norwegian",
    )
    defaults.update(kwargs)
    return Transaction(**defaults)


def test_transaction_to_csv_row():
    tx = make_tx()
    row = tx.to_csv_row()
    assert row["date"] == "2024-01-15"
    assert row["name"] == "Coffee shop"
    assert row["amount"] == "-42,50"


def test_csv_headers_complete():
    assert CSV_HEADERS == ["date", "name", "amount"]


def test_write_transactions_to_file(tmp_path):
    txs = [
        make_tx(date="2024-01-01", description="Groceries", amount=-200.0),
        make_tx(date="2024-01-02", description="Salary", amount=30000.0, category="income"),
    ]
    out = tmp_path / "out.csv"
    write_transactions(txs, output_path=out)

    assert out.exists()
    with open(out, newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    assert len(rows) == 2
    assert rows[0]["name"] == "Groceries"
    assert rows[1]["amount"] == "30000,00"


def test_write_transactions_stdout(capsys):
    txs = [make_tx()]
    write_transactions(txs, output_path=None)
    captured = capsys.readouterr()
    assert "date" in captured.out
    assert "Coffee shop" in captured.out
