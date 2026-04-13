# financial-assistance

A lightweight Python CLI for parsing personal financial statements (PDF, Excel, CSV) into a standardized CSV format.

## Requirements

- [uv](https://docs.astral.sh/uv/) — install via `curl -LsSf https://astral.sh/uv/install.sh | sh`

## Installation

```bash
# Install dependencies and create virtualenv
uv sync

# Install with PDF support
uv sync --extra pdf

# Install with Excel support
uv sync --extra excel
```

## Usage

```
financial-assistance [OPTIONS] COMMAND [ARGS]
```

### Parse a statement

```bash
uv run financial-assistance parse <provider> <input-file> [--output <output-file>]
```

**Examples:**

```bash
# Parse a Norwegian Bank credit card PDF (writes to out/norwegian-transactions.csv)
uv run financial-assistance parse norwegian ./data/norwegian-bank-statement.pdf

# Parse a Norwegian Bank CSV with explicit output path
uv run financial-assistance parse norwegian ./data/norwegian-bank.csv --output ./out/2024-q1.csv
```

### List available providers

```bash
uv run financial-assistance list-providers
```

### Help

```bash
uv run financial-assistance --help
uv run financial-assistance parse --help
```

## Output Format

All parsers produce a CSV with the following columns:

| Column | Type | Description |
|--------|------|-------------|
| `date` | YYYY-MM-DD | Transaction date |
| `description` | string | Transaction description |
| `amount` | float | Amount (negative = debit, positive = credit) |
| `currency` | string | ISO 4217 code (e.g. `NOK`, `USD`) |
| `category` | string | Optional category label |
| `provider` | string | Source bank/provider (e.g. `norwegian` for Norwegian Bank) |
| `reference` | string | Transaction reference/ID if available |

## Adding a New Provider

1. Create `src/financial_assistance/parsers/<name>.py`
2. Subclass `BaseParser` and implement `parse() -> List[Transaction]`
3. Register in `src/financial_assistance/parsers/__init__.py`:

```python
from financial_assistance.parsers.mybank import MyBankParser

PARSERS: Dict[str, Type[BaseParser]] = {
    "norwegian": NorwegianParser,
    "mybank": MyBankParser,   # add here
}
```

## Development

```bash
# Install dev dependencies
uv sync --extra dev

# Run tests
uv run pytest

# Run tests with coverage
uv run pytest --cov=financial_assistance
```

## Project Structure

```
src/financial_assistance/
├── __init__.py        # Package version
├── cli.py             # Click CLI entry point
├── schema.py          # Transaction dataclass + CSV headers
├── writer.py          # CSV writer utility
└── parsers/
    ├── __init__.py    # Parser registry
    ├── base.py        # Abstract base parser
    └── norwegian.py   # Norwegian Bank parser (stub)
```
