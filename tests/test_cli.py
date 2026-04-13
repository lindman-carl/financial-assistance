"""Tests for the CLI entry point."""

from click.testing import CliRunner

from financial_assistance.cli import main


def test_help():
    runner = CliRunner()
    result = runner.invoke(main, ["--help"])
    assert result.exit_code == 0
    assert "parse" in result.output
    assert "list-providers" in result.output


def test_version():
    runner = CliRunner()
    result = runner.invoke(main, ["--version"])
    assert result.exit_code == 0
    assert "0.1.0" in result.output


def test_parse_help():
    runner = CliRunner()
    result = runner.invoke(main, ["parse", "--help"])
    assert result.exit_code == 0
    assert "PROVIDER" in result.output
    assert "INPUT_FILE" in result.output


def test_list_providers():
    runner = CliRunner()
    result = runner.invoke(main, ["list-providers"])
    assert result.exit_code == 0
    assert "norwegian" in result.output


def test_parse_unknown_provider(tmp_path):
    dummy = tmp_path / "file.csv"
    dummy.write_text("dummy")
    runner = CliRunner()
    result = runner.invoke(main, ["parse", "fakebank", str(dummy)])
    assert result.exit_code != 0
    assert "fakebank" in result.output


def test_parse_not_implemented(tmp_path):
    """Norwegian Bank CSV parser raises NotImplementedError → ClickException."""
    dummy = tmp_path / "statement.csv"
    dummy.write_text("dummy content")
    runner = CliRunner()
    result = runner.invoke(main, ["parse", "norwegian", str(dummy)])
    assert result.exit_code != 0
    assert "not implemented" in result.output
