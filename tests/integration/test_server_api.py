"""The real server: the app under uvicorn on a loopback port (the plugin's `live_app`), answering real HTTP requests,
over a small seeded history."""

import json
import urllib.request
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager
from typing import Any

import pytest
from fastapi import FastAPI
from sqlalchemy import Engine


@pytest.fixture
def server(db_env: str, seeded: Engine, live_app: Callable[[FastAPI], AbstractContextManager[str]]) -> Iterator[str]:
    from strata_places.server.app import create_app

    with live_app(create_app()) as base:
        yield base


def get(base: str, path: str) -> Any:
    with urllib.request.urlopen(base + path, timeout=10) as r:  # noqa: S310 - loopback
        return json.loads(r.read())


def test_the_history_is_served_over_http(server: str):
    assert get(server, "/api/health")["ok"] is True
    assert get(server, "/api/overview")["journeys"] == 2


def test_a_reload_on_any_screen_gets_the_app(server: str):
    with urllib.request.urlopen(server + "/places?sort=visits", timeout=10) as r:  # noqa: S310 - loopback
        assert r.status == 200
        assert '<base href="./">' in r.read().decode()
