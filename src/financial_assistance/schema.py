"""Standardized transaction schema for CSV output."""

from dataclasses import dataclass, field, fields
from typing import Optional


# Canonical CSV column order
CSV_HEADERS = [
    "date",
    "name",
    "amount",
]


@dataclass
class Transaction:
    """Represents a single normalized financial transaction."""

    date: str
    """Transaction date in YYYY-MM-DD format."""

    description: str
    """Human-readable transaction description."""

    amount: float
    """Transaction amount. Negative = debit (money out), positive = credit (money in)."""

    currency: str
    """ISO 4217 currency code, e.g. 'NOK', 'USD', 'EUR'."""

    provider: str
    """Source bank or financial provider name, e.g. 'norwegian' for Norwegian Bank."""

    category: Optional[str] = field(default=None)
    """Optional category label. Empty if unclassified."""

    reference: Optional[str] = field(default=None)
    """Transaction reference or ID from the source statement, if available."""

    def to_csv_row(self) -> dict:
        """Return a dict ordered by CSV_HEADERS for csv.DictWriter."""
        return {
            "date": self.date,
            "name": self.description,
            "amount": f"{self.amount:.2f}".replace(".", ","),
        }
