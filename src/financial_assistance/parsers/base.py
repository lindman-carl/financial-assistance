"""Abstract base class for all financial statement parsers."""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import List

from financial_assistance.schema import Transaction


class BaseParser(ABC):
    """All provider parsers must inherit from this class.

    To add support for a new bank/provider:
      1. Create a new file in this package, e.g. `mybank.py`
      2. Subclass BaseParser and implement `parse()`
      3. Register the parser in `__init__.py` PARSERS dict
    """

    #: Human-readable name of the provider this parser handles.
    provider: str = ""

    #: Supported file extensions (lowercase, with dot), e.g. [".pdf", ".csv"]
    supported_extensions: List[str] = []

    def __init__(self, input_path: Path) -> None:
        self.input_path = input_path

    def validate(self) -> None:
        """Raise ValueError if the input file is not usable."""
        if not self.input_path.exists():
            raise ValueError(f"Input file not found: {self.input_path}")

        suffix = self.input_path.suffix.lower()
        if self.supported_extensions and suffix not in self.supported_extensions:
            raise ValueError(
                f"Unsupported file type '{suffix}' for provider '{self.provider}'. "
                f"Expected one of: {self.supported_extensions}"
            )

    @abstractmethod
    def parse(self) -> List[Transaction]:
        """Parse the input file and return a list of normalized transactions.

        Returns:
            List of Transaction objects in chronological order.
        """
        ...
