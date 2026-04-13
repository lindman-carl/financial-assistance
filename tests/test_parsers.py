"""Tests for the parser registry and Norwegian parser."""

from pathlib import Path

import pytest

from financial_assistance.parsers import PARSERS, get_parser
from financial_assistance.parsers.norwegian import (
    NorwegianParser,
    _convert_invoice_date,
    _parse_invoice_amount,
)

# ── Sample data paths ────────────────────────────────────────────────────────
_DATA_DIR = Path(__file__).resolve().parent.parent / "data"
_STATEMENT_PDF = _DATA_DIR / "norwegian-statement.pdf"
_INVOICE_PDF = _DATA_DIR / "norwegian-invoice.pdf"


# ── Registry tests ───────────────────────────────────────────────────────────

def test_registry_contains_norwegian():
    """Norwegian Bank is registered under the 'norwegian' slug."""
    assert "norwegian" in PARSERS


def test_get_parser_norwegian():
    """get_parser returns NorwegianParser for 'norwegian' slug."""
    cls = get_parser("norwegian")
    assert cls is NorwegianParser


def test_get_parser_case_insensitive():
    """Provider lookup is case-insensitive (Norwegian Bank)."""
    cls = get_parser("Norwegian")
    assert cls is NorwegianParser


def test_get_parser_unknown_raises():
    with pytest.raises(ValueError, match="Unknown provider"):
        get_parser("unknownbank")


# ── Invoice helper unit tests ────────────────────────────────────────────────

def test_convert_invoice_date():
    assert _convert_invoice_date("16.01.2026") == "2026-01-16"
    assert _convert_invoice_date("01.02.2026") == "2026-02-01"


def test_parse_invoice_amount_simple():
    assert _parse_invoice_amount("140,00") == 140.0


def test_parse_invoice_amount_thousands():
    assert _parse_invoice_amount("1.115,10") == 1115.10


def test_parse_invoice_amount_negative():
    assert _parse_invoice_amount("-18.000,00") == -18000.0


# ── Format detection ─────────────────────────────────────────────────────────

@pytest.mark.skipif(not _STATEMENT_PDF.exists(), reason="statement PDF not available")
def test_detect_statement():
    """Statement PDF is detected as non-invoice."""
    import pdfplumber

    with pdfplumber.open(_STATEMENT_PDF) as pdf:
        assert NorwegianParser._detect_invoice(pdf) is False


@pytest.mark.skipif(not _INVOICE_PDF.exists(), reason="invoice PDF not available")
def test_detect_invoice():
    """Invoice PDF is detected as invoice."""
    import pdfplumber

    with pdfplumber.open(_INVOICE_PDF) as pdf:
        assert NorwegianParser._detect_invoice(pdf) is True


# ── Statement integration tests ──────────────────────────────────────────────

@pytest.mark.skipif(not _STATEMENT_PDF.exists(), reason="statement PDF not available")
def test_parse_statement_pdf():
    """Statement PDF produces 69 transactions."""
    parser = NorwegianParser(_STATEMENT_PDF)
    txs = parser.parse()
    assert len(txs) == 69
    assert parser.account_number == "10694929001"


@pytest.mark.skipif(not _STATEMENT_PDF.exists(), reason="statement PDF not available")
def test_statement_spot_check():
    """Spot-check a few statement transactions."""
    parser = NorwegianParser(_STATEMENT_PDF)
    txs = parser.parse()
    # First transaction
    assert txs[0].date == "2026-04-12"
    assert txs[0].amount == -128.43
    assert "OPENROUTER" in txs[0].description
    # Credit/payment row
    payment = [t for t in txs if t.amount > 0]
    assert len(payment) == 1
    assert payment[0].amount == 10165.0


# ── Invoice integration tests ────────────────────────────────────────────────

@pytest.mark.skipif(not _INVOICE_PDF.exists(), reason="invoice PDF not available")
def test_parse_invoice_pdf():
    """Invoice PDF produces 59 transactions."""
    parser = NorwegianParser(_INVOICE_PDF)
    txs = parser.parse()
    assert len(txs) == 59
    assert parser.account_number == "1069492900133"


@pytest.mark.skipif(not _INVOICE_PDF.exists(), reason="invoice PDF not available")
def test_invoice_payment_row():
    """Payment row in invoice has positive amount after negation."""
    parser = NorwegianParser(_INVOICE_PDF)
    txs = parser.parse()
    payment = txs[0]
    assert payment.date == "2026-01-23"
    assert payment.amount == 18000.0
    assert "Inbetalning" in payment.description


@pytest.mark.skipif(not _INVOICE_PDF.exists(), reason="invoice PDF not available")
def test_invoice_debit_row():
    """Regular purchase in invoice has negative amount."""
    parser = NorwegianParser(_INVOICE_PDF)
    txs = parser.parse()
    # Second transaction is SURF*HJDENS PEPERONI
    tx = txs[1]
    assert tx.date == "2026-01-16"
    assert tx.amount == -140.0


@pytest.mark.skipif(not _INVOICE_PDF.exists(), reason="invoice PDF not available")
def test_invoice_foreign_currency():
    """Foreign currency transaction uses SEK amount."""
    parser = NorwegianParser(_INVOICE_PDF)
    txs = parser.parse()
    # OPENAI *CHATGPT SUBSCR — 23 EUR → 249.44 SEK
    openai = [t for t in txs if "OPENAI" in t.description]
    assert len(openai) == 1
    assert openai[0].amount == -249.44


@pytest.mark.skipif(not _INVOICE_PDF.exists(), reason="invoice PDF not available")
def test_invoice_thousands_amount():
    """Thousands-separator amount parsed correctly (e.g. 2.320,00)."""
    parser = NorwegianParser(_INVOICE_PDF)
    txs = parser.parse()
    vasttrafik = [t for t in txs if "VASTTRAFIK" in t.description]
    assert len(vasttrafik) == 1
    assert vasttrafik[0].amount == -2320.0


@pytest.mark.skipif(not _INVOICE_PDF.exists(), reason="invoice PDF not available")
def test_invoice_output_format_matches_statement():
    """Invoice transactions use same schema as statement (date, description, amount, SEK)."""
    parser = NorwegianParser(_INVOICE_PDF)
    txs = parser.parse()
    for tx in txs:
        assert tx.currency == "SEK"
        assert tx.provider == "norwegian"
        # Date is YYYY-MM-DD
        assert len(tx.date) == 10
        assert tx.date[4] == "-" and tx.date[7] == "-"
