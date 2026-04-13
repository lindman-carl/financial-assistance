"""Norwegian Bank (banknorwegian.se) statement and invoice parser.

Supported formats: PDF (.pdf)

The parser auto-detects whether the PDF is a **statement** ("Kontoutdrag")
or an **invoice** ("Faktura") and handles both transparently.

Statement column layout (amounts in SEK):
  Bokföring    x0 ~76–128   YYYY-MM-DD transaction date
  Räntedatum   x0 ~143–194  interest date  (ignored)
  Beskrivning  x0 ~211–380  description (may wrap to next line)
  In till konto x0 ~386–450  credit amount (positive)
  Ut från konto x0 ~457–519  debit amount  (positive, money out)

Invoice column layout:
  Datum         x0 ~23       DD.MM.YYYY transaction date
  Beskrivning   x0 ~74–265  description (includes ,Location suffix)
  Kortnr        x0 ~266     card number  (ignored)
  Lokal Valuta  x0 ~379     local currency amount (ignored)
  Valuta        x0 ~431     currency code (ignored)
  Valutakurs    x0 ~458     exchange rate (ignored)
  Belopp i SEK  x0 ~515+    final SEK amount (sign negated for output)

The page footer (top > ~730) is ignored.
"""

import re
from typing import List, Optional, Tuple

try:
    import pdfplumber
except ImportError as exc:  # pragma: no cover
    raise ImportError(
        "pdfplumber is required for PDF parsing. "
        "Install it with: pip install pdfplumber"
    ) from exc

from financial_assistance.parsers.base import BaseParser
from financial_assistance.schema import Transaction

# ── Statement column boundaries ───────────────────────────────────────────────
# x < this → word belongs to Bokföring / Räntedatum / Beskrivning zones
_X_AMOUNT_ZONE = 380.0
# x < this → amount is in "In till konto" (credit); x ≥ this → "Ut från konto"
_X_SPLIT_IN_OUT = 450.0
# x ≥ this → word is part of the description column
_X_BESKRIVNING_START = 200.0

# ── Invoice column boundaries ────────────────────────────────────────────────
# Description zone for invoices: between date and card number columns
_INV_X_DESC_START = 70.0
_INV_X_DESC_END = 265.0
# "Belopp i SEK" column (rightmost) starts around x0 ~515
_INV_X_SEK_AMOUNT = 510.0

# ── Shared constants ─────────────────────────────────────────────────────────
# Words below this y-coordinate on a page are footer noise
_Y_FOOTER_TOP = 730.0

# Date pattern YYYY-MM-DD (statement format)
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# Date pattern DD.MM.YYYY (invoice format)
_INV_DATE_RE = re.compile(r"^\d{2}\.\d{2}\.\d{4}$")
# A decimal amount like "980,00" or "82,03"
_DECIMAL_RE = re.compile(r"^\d+,\d{2}$")
# A pure integer that precedes a decimal token (thousands group)
_THOUSANDS_INT_RE = re.compile(r"^\d+$")
# An amount token that may include thousands separator and/or sign: "-18.000,00" or "1.115,10"
_INV_AMOUNT_RE = re.compile(r"^-?\d[\d.]*,\d{2}$")
# Account number from "Kontoutdrag - XXXXXXXXXX"
_ACCOUNT_RE = re.compile(r"Kontoutdrag\s*-\s*(\d+)")
# OCR-nummer from invoice header
_OCR_RE = re.compile(r"OCR-nummer\s+(\d+)")


def _parse_invoice_amount(text: str) -> float:
    """Convert invoice amount like "1.115,10" or "-18.000,00" → float.

    Invoice amounts use period as thousands separator and comma as decimal.
    """
    return float(text.replace(".", "").replace(",", "."))


def _parse_amount(text: str) -> float:
    """Convert statement amount "1 980,00" or "82,03" → float."""
    return float(text.replace(" ", "").replace(",", "."))


def _convert_invoice_date(date_str: str) -> str:
    """Convert DD.MM.YYYY → YYYY-MM-DD."""
    day, month, year = date_str.split(".")
    return f"{year}-{month}-{day}"


def _format_amount(value: float) -> str:
    """Format float → "1980,00" (comma as decimal separator)."""
    return f"{value:.2f}".replace(".", ",")


class NorwegianParser(BaseParser):
    """Parser for Norwegian Bank (banknorwegian.se) credit card PDFs.

    Supports both statement ("Kontoutdrag") and invoice ("Faktura") formats.
    Auto-detects the format from the PDF content.

    Extracts three fields per transaction:
      date        – YYYY-MM-DD
      description – Beskrivning column text
      amount      – negative = debit (money out), positive = credit (money in)

    After calling parse(), the account_number attribute is populated and
    suggested_filename() returns the canonical output path.
    """

    provider = "norwegian"
    supported_extensions = [".pdf", ".csv"]

    account_number: Optional[str] = None

    def parse(self) -> List[Transaction]:
        """Parse the input file and return a list of normalized transactions."""
        self.validate()
        if self.input_path.suffix.lower() == ".pdf":
            return self._parse_pdf()
        raise NotImplementedError(
            f"Norwegian Bank parser not implemented for "
            f"'{self.input_path.suffix}' files."
        )

    # ── PDF ───────────────────────────────────────────────────────────────────

    def _parse_pdf(self) -> List[Transaction]:
        with pdfplumber.open(self.input_path) as pdf:
            is_invoice = self._detect_invoice(pdf)
            if is_invoice:
                return self._parse_invoice_pdf(pdf)
            return self._parse_statement_pdf(pdf)

    @staticmethod
    def _detect_invoice(pdf) -> bool:
        """Return True if the PDF is an invoice, False if it is a statement."""
        first_page = pdf.pages[0]
        words = first_page.extract_words(keep_blank_chars=False)
        text = " ".join(w["text"] for w in words)
        return "Faktura" in text

    # ── Invoice ───────────────────────────────────────────────────────────────

    def _parse_invoice_pdf(self, pdf) -> List[Transaction]:
        transactions: List[Transaction] = []
        for page in pdf.pages:
            raw_words = page.extract_words(keep_blank_chars=False)
            words = [w for w in raw_words if w["top"] < _Y_FOOTER_TOP]
            self._extract_account_number_invoice(words)
            transactions.extend(self._extract_invoice_transactions(words))
        return transactions

    def _extract_account_number_invoice(self, words: list) -> None:
        if self.account_number:
            return
        full_text = " ".join(w["text"] for w in words)
        m = _OCR_RE.search(full_text)
        if m:
            self.account_number = m.group(1)

    def _extract_invoice_transactions(self, words: list) -> List[Transaction]:
        # ── bucket into visual rows ───────────────────────────────────────────
        rows: List[List[dict]] = []
        for word in words:
            placed = False
            for row in rows:
                if abs(row[0]["top"] - word["top"]) <= 2.0:
                    row.append(word)
                    placed = True
                    break
            if not placed:
                rows.append([word])

        rows.sort(key=lambda r: r[0]["top"])
        for row in rows:
            row.sort(key=lambda w: w["x0"])

        # ── find header row ("Datum" + "Beskrivning") ────────────────────────
        header_top: Optional[float] = None
        for row in rows:
            texts = {w["text"] for w in row}
            if "Datum" in texts and "Beskrivning" in texts:
                header_top = row[0]["top"]
                break

        if header_top is not None:
            data_rows = [r for r in rows if r[0]["top"] > header_top + 2]
        else:
            # No header on this page — not a transaction page
            return []

        # ── parse rows ────────────────────────────────────────────────────────
        transactions: List[Transaction] = []
        for row in data_rows:
            date_candidates = [
                w for w in row if _INV_DATE_RE.match(w["text"]) and w["x0"] < 70
            ]
            if not date_candidates:
                continue

            date_str = _convert_invoice_date(date_candidates[0]["text"])

            # Description: words in the description zone
            desc_words = [
                w for w in row if _INV_X_DESC_START <= w["x0"] < _INV_X_DESC_END
            ]
            desc = " ".join(w["text"] for w in desc_words)

            # "Belopp i SEK": rightmost amount column
            sek_words = [w for w in row if w["x0"] >= _INV_X_SEK_AMOUNT]
            if not sek_words:
                continue
            sek_words.sort(key=lambda w: w["x0"])
            amount_text = " ".join(w["text"] for w in sek_words)

            if not _INV_AMOUNT_RE.match(amount_text.replace(" ", "")):
                continue

            amount = _parse_invoice_amount(amount_text.replace(" ", ""))
            # Negate: invoice amounts have opposite sign convention
            amount = -amount

            transactions.append(
                Transaction(
                    date=date_str,
                    description=desc,
                    amount=amount,
                    currency="SEK",
                    provider="norwegian",
                )
            )

        return transactions

    # ── Statement ─────────────────────────────────────────────────────────────

    def _parse_statement_pdf(self, pdf) -> List[Transaction]:
        transactions: List[Transaction] = []
        for page in pdf.pages:
            raw_words = page.extract_words(keep_blank_chars=False)
            # Strip footer noise
            words = [w for w in raw_words if w["top"] < _Y_FOOTER_TOP]
            self._extract_account_number(words)
            transactions.extend(self._extract_transactions(words))
        return transactions

    def _extract_account_number(self, words: list) -> None:
        if self.account_number:
            return
        full_text = " ".join(w["text"] for w in words)
        m = _ACCOUNT_RE.search(full_text)
        if m:
            self.account_number = m.group(1)

    def _extract_transactions(self, words: list) -> List[Transaction]:
        # ── bucket into visual rows (2-pt vertical tolerance) ─────────────────
        rows: List[List[dict]] = []
        for word in words:
            placed = False
            for row in rows:
                if abs(row[0]["top"] - word["top"]) <= 2.0:
                    row.append(word)
                    placed = True
                    break
            if not placed:
                rows.append([word])

        rows.sort(key=lambda r: r[0]["top"])
        for row in rows:
            row.sort(key=lambda w: w["x0"])

        # ── find header row (only present on first page) ──────────────────────
        header_top: Optional[float] = None
        for row in rows:
            if any(w["text"] == "Bokföring" for w in row):
                header_top = row[0]["top"]
                break

        if header_top is not None:
            # Skip address block and header itself; data starts below it.
            data_rows = [r for r in rows if r[0]["top"] > header_top + 2]
        else:
            # Continuation pages: all rows are data rows.
            data_rows = rows

        # ── parse rows ────────────────────────────────────────────────────────
        transactions: List[Transaction] = []
        current_date: Optional[str] = None
        current_desc_parts: List[str] = []
        current_amount: Optional[float] = None

        def flush() -> None:
            if current_date and current_amount is not None:
                desc = " ".join(current_desc_parts).strip()
                transactions.append(
                    Transaction(
                        date=current_date,
                        description=desc,
                        amount=current_amount,
                        currency="SEK",
                        provider="norwegian",
                    )
                )

        for row in data_rows:
            # Separate words by zone
            date_candidates = [
                w for w in row if _DATE_RE.match(w["text"]) and w["x0"] < 140
            ]
            desc_words = [
                w for w in row if _X_BESKRIVNING_START <= w["x0"] < _X_AMOUNT_ZONE
            ]
            amount_zone_words = [w for w in row if w["x0"] >= _X_AMOUNT_ZONE]

            # Parse amount from this row (if any)
            row_amount, row_is_credit = self._parse_amount_words(amount_zone_words)
            signed_amount = (
                None
                if row_amount is None
                else (row_amount if row_is_credit else -row_amount)
            )

            if date_candidates:
                # New transaction row
                flush()
                current_date = date_candidates[0]["text"]
                current_desc_parts = [w["text"] for w in desc_words]
                current_amount = signed_amount
            else:
                # Continuation line (e.g. "MARKMYNTSGATAN 2") or
                # a dateless entry like "Team Halsa i Goteborg 1 980,00"
                if current_date is None:
                    # First row(s) before any dated entry — treat as new entry
                    # but we have no Bokföring date; skip silently.
                    continue

                # Append description continuation
                for w in desc_words:
                    current_desc_parts.append(w["text"])

                # Fill in amount if missing
                if current_amount is None and signed_amount is not None:
                    current_amount = signed_amount

        flush()
        return transactions

    @staticmethod
    def _parse_amount_words(
        words: List[dict],
    ) -> Tuple[Optional[float], bool]:
        """Extract (amount, is_credit) from words in the amount zone.

        Handles split thousands tokens, e.g. ["1", "980,00"] → 1980.0.
        Returns (None, False) when no valid amount is found.
        """
        in_words = [w for w in words if w["x0"] < _X_SPLIT_IN_OUT]
        out_words = [w for w in words if w["x0"] >= _X_SPLIT_IN_OUT]

        for candidate_words, is_credit in [(in_words, True), (out_words, False)]:
            if not candidate_words:
                continue

            # Sort left-to-right so thousands digit precedes decimal token.
            candidate_words = sorted(candidate_words, key=lambda w: w["x0"])
            texts = [w["text"] for w in candidate_words]

            # Case 1: single token "82,03"
            if len(texts) == 1 and _DECIMAL_RE.match(texts[0]):
                return _parse_amount(texts[0]), is_credit

            # Case 2: two tokens "1" + "980,00" (thousands split)
            if (
                len(texts) == 2
                and _THOUSANDS_INT_RE.match(texts[0])
                and _DECIMAL_RE.match(texts[1])
            ):
                combined = texts[0] + " " + texts[1]
                return _parse_amount(combined), is_credit

            # Case 3: three+ tokens — join and validate
            combined = " ".join(texts)
            stripped = combined.replace(" ", "")
            if re.match(r"^\d+,\d{2}$", stripped):
                return _parse_amount(combined), is_credit

        return None, False

    def suggested_filename(self, transactions: List[Transaction]) -> str:
        """Return canonical output filename: norwegian_<account>_<last_date>.csv"""
        account = self.account_number or "unknown"
        last_date = max((t.date for t in transactions), default="unknown")
        return f"norwegian_{account}_{last_date}.csv"
