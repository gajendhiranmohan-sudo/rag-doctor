"""Command-line interface."""

from __future__ import annotations

import typer

import ragdoctor

app = typer.Typer(
    name="ragdoctor",
    help="Why your RAG is bad, and a gate that keeps it fixed.",
    no_args_is_help=True,
    add_completion=False,
)


def _version(value: bool) -> None:
    if value:
        typer.echo(f"ragdoctor {ragdoctor.__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        False, "--version", callback=_version, is_eager=True, help="Show the version and exit."
    ),
) -> None:
    """Why your RAG is bad, and a gate that keeps it fixed."""
