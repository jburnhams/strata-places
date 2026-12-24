"""Fixtures: the strata-python plugin's, plus a small history to browse."""

import datetime as dt
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, insert, text

from strata_places.models import SOURCE_SCHEMA, journeys, points, source, stays

T0 = dt.datetime(2025, 3, 1, 8, tzinfo=dt.UTC)
HOME, WORK = (51.0, -1.0), (51.05, -1.0)


def _at(minutes: int) -> dt.datetime:
    return T0 + dt.timedelta(minutes=minutes)


@pytest.fixture
def seeded(db_url: str) -> Iterator[Engine]:
    """Two days of home, work and the way between, and a gap."""
    db_engine = create_engine(db_url)
    engine = db_engine
    if engine.dialect.name == "sqlite":
        engine = engine.execution_options(schema_translate_map={SOURCE_SCHEMA: None})
    with db_engine.begin() as c:
        if engine.dialect.name != "sqlite":
            c.execute(text(f"DROP SCHEMA IF EXISTS {SOURCE_SCHEMA} CASCADE"))
            c.execute(text(f"CREATE SCHEMA {SOURCE_SCHEMA}"))
    with engine.begin() as c:
        source.create_all(c)
        for start, end, at, name in ((0, 60, HOME, None), (80, 500, WORK, "Office"), (520, 1400, HOME, None),
                                     (1700, 1800, WORK, "Office")):  # fmt: skip
            c.execute(insert(stays).values(account="me", start_at=_at(start), end_at=_at(end), lat=at[0], lon=at[1],
                                           name=name, label=None if name else "home"))  # fmt: skip
        for kind, start, end, a, b, mode, metres in (
            ("journey", 60, 80, HOME, WORK, "cycling", 5600.0),
            ("journey", 500, 520, WORK, HOME, "running", 5700.0),
            ("gap", 1400, 1700, HOME, WORK, "unknown", 5560.0),
        ):
            c.execute(insert(journeys).values(
                account="me", kind=kind, start_at=_at(start), end_at=_at(end), start_lat=a[0], start_lon=a[1],
                end_lat=b[0], end_lon=b[1], distance_m=metres, fixes=21, mode=mode, mode_from="speed", sources=["x"],
            ))  # fmt: skip
            for n in range(21 if kind == "journey" else 0):
                c.execute(insert(points).values(
                    account="me", at=_at(start + n), lat=a[0] + (b[0] - a[0]) * n / 20,
                    lon=a[1] + (0.001 if n % 10 == 5 else 0), used=True, ele=10.0,
                ))  # fmt: skip
    yield db_engine
    db_engine.dispose()


@pytest.fixture
def client(db_env: str, seeded: Engine) -> Iterator[TestClient]:
    from strata_places.server.app import create_app

    with TestClient(create_app()) as c:
        yield c
