"""CSV writer utility for standardized transaction output."""

import csv
import sys
from pathlib import Path
from typing import List, Optional

from financial_assistance.schema import CSV_HEADERS, Transaction


def write_transactions(
    transactions: List[Transaction],
    output_path: Optional[Path] = None,
) -> None:
    """Write a list of transactions to a CSV file or stdout.

    Args:
        transactions: List of normalized Transaction objects.
        output_path: Path to write the CSV file. If None, writes to stdout.
    """
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        fh = open(output_path, "w", newline="", encoding="utf-8")
        close_after = True
    else:
        fh = sys.stdout
        close_after = False

    try:
        writer = csv.DictWriter(fh, fieldnames=CSV_HEADERS)
        writer.writeheader()
        for tx in transactions:
            writer.writerow(tx.to_csv_row())
    finally:
        if close_after:
            fh.close()
