"""CLI entry point for financial-assistance.

Usage:
    financial-assistance [OPTIONS] COMMAND [ARGS]...
    financial-assistance parse [OPTIONS] PROVIDER INPUT_FILE

Examples:
    financial-assistance parse norwegian ./data/norwegian-bank-statement.pdf
    financial-assistance parse norwegian ./data/norwegian-bank.csv --output ./out/transactions.csv
"""

from pathlib import Path
from typing import Optional

import click

from financial_assistance import __version__
from financial_assistance.parsers import PARSERS, get_parser
from financial_assistance.writer import write_transactions


@click.group()
@click.version_option(version=__version__, prog_name="financial-assistance")
def main() -> None:
    """Financial Assistance — parse bank statements into standardized CSV."""


@main.command()
@click.argument("provider", type=str)
@click.argument("input_file", type=click.Path(exists=True, path_type=Path))
@click.option(
    "--output",
    "-o",
    type=click.Path(path_type=Path),
    default=None,
    help=(
        "Path to write the output CSV file. "
        "Defaults to out/<provider>-transactions.csv"
    ),
)
def parse(provider: str, input_file: Path, output: Optional[Path]) -> None:
    """Parse a bank statement and output a standardized CSV.

    \b
    PROVIDER    Bank or provider slug, e.g. 'norwegian' (Norwegian Bank)
    INPUT_FILE  Path to the input statement file (PDF, CSV, Excel)

    \b
    Available providers:
    """
    # Append dynamic provider list to help text (shown at runtime)
    provider_list = ", ".join(sorted(PARSERS.keys()))
    if provider.lower() not in PARSERS:
        raise click.UsageError(
            f"Unknown provider '{provider}'. Available: {provider_list}"
        )

    # Resolve output path
    if output is None:
        output = Path("out") / f"{provider.lower()}-transactions.csv"

    click.echo(f"Provider : {provider.lower()}")
    click.echo(f"Input    : {input_file}")
    click.echo(f"Output   : {output}")

    # Instantiate and run parser
    parser_class = get_parser(provider)
    parser = parser_class(input_file)

    try:
        transactions = parser.parse()
    except NotImplementedError as exc:
        raise click.ClickException(str(exc)) from exc
    except ValueError as exc:
        raise click.UsageError(str(exc)) from exc

    write_transactions(transactions, output_path=output)
    click.echo(f"Done. Wrote {len(transactions)} transaction(s) to {output}")


@main.command(name="list-providers")
def list_providers() -> None:
    """List all available bank/provider parsers."""
    click.echo("Available providers:")
    for name in sorted(PARSERS.keys()):
        parser_cls = PARSERS[name]
        exts = ", ".join(parser_cls.supported_extensions) or "any"
        click.echo(f"  {name:<20} (supported formats: {exts})")
