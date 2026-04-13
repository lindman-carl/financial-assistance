"""Parser registry — maps provider names to parser classes.

To add a new provider:
  1. Create `parsers/<provider>.py` with a class that extends BaseParser
  2. Import it here and add it to the PARSERS dict
"""

from typing import Dict, Type

from financial_assistance.parsers.base import BaseParser
from financial_assistance.parsers.norwegian import NorwegianParser

#: Registry of all available parsers keyed by provider slug.
PARSERS: Dict[str, Type[BaseParser]] = {
    "norwegian": NorwegianParser,
}


def get_parser(provider: str) -> Type[BaseParser]:
    """Look up a parser class by provider name.

    Args:
        provider: Case-insensitive provider slug, e.g. 'norwegian' for Norwegian Bank.

    Returns:
        The parser class for the given provider.

    Raises:
        ValueError: If no parser is registered for the provider.
    """
    key = provider.lower()
    if key not in PARSERS:
        available = ", ".join(sorted(PARSERS.keys()))
        raise ValueError(
            f"Unknown provider '{provider}'. Available providers: {available}"
        )
    return PARSERS[key]
