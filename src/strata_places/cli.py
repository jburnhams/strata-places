"""Command line, from strata-python: `doctor`, `set`, `serve` and `openapi`."""

import argparse
from collections.abc import Sequence
from typing import TYPE_CHECKING

from strata_python import cli as shared

from strata_places import __version__, settings

if TYPE_CHECKING:
    from fastapi import FastAPI


def run_server(host: str, port: int) -> None:
    from strata_places.server import app as server_app  # here, so the other commands do not import the routes

    server_app.main(["--host", host, "--port", str(port)])


def create_app() -> "FastAPI":
    from strata_places.server.app import create_app as create

    return create()


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="places")
    sub = p.add_subparsers(dest="cmd", required=True)
    shared.add_doctor(sub, "places", __version__, ("fastapi", "uvicorn", "pydantic", "sqlalchemy", "strata_python"))
    shared.add_set(sub, settings.SETTINGS)
    shared.add_serve(sub, run_server, default_port=8378)
    shared.add_openapi(sub, create_app)
    a = p.parse_args(argv)
    return a.fn(a)
