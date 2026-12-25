"""The server: `places serve`. From strata-python: health, settings, system, error answers and the web app's pages.
This app's own routes read the location history (`history`); the only writes are a place's name and a verdict on a journey."""

import datetime as dt
import os
from collections.abc import Sequence
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Query, Request
from pydantic import BaseModel, Field
from strata_python import web
from strata_python.contracts import Page
from strata_python.db.web import DbSession, add_database

from strata_places import __version__, db, settings
from strata_places.history import Day, DayCount, History, Line, Overview, Place, PlaceDetail, Review, Trip, TripDetail

HERE = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(HERE, "static")
LANDING = os.path.join(HERE, "landing.html")
COMMIT = web.source_commit(__file__)


class NameIn(BaseModel):
    name: str


class VerdictIn(BaseModel):
    verdict: Literal["hidden", "kept"] | None


class Point(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class PositionIn(BaseModel):
    at: Point | None


class MergeIn(BaseModel):
    other: str  # the key of the place to take into this one


class Config(BaseModel):
    """What the web app needs to draw: the tile server and the zone days are cut in."""

    tiles: str
    timezone: str
    modes: list[str]


def history(request: Request, s: DbSession) -> History:
    return History(db.reading(s), settings.timezone(), request.app.state.cache, settings.SETTINGS.get("account"))


Reads = Annotated[History, Depends(history)]


def create_app() -> FastAPI:
    app = web.base_app("strata-places", __version__, settings.SETTINGS, commit=COMMIT)
    web.add_error_handlers(app)
    add_database(app, db.PROJECT, default=db.default_url)
    web.add_system(app, __version__, commit=COMMIT, folders={"home": settings.SETTINGS.home})
    app.state.cache = {}

    @app.get("/api/config")
    def get_config(h: Reads) -> Config:
        return Config(tiles=settings.SETTINGS.get("tiles"), timezone=str(h.zone), modes=h.modes())

    @app.get("/api/overview")
    def get_overview(h: Reads) -> Overview:
        return h.overview()

    @app.get("/api/calendar")
    def get_calendar(h: Reads, year: Annotated[int, Query(ge=1990, le=2100)]) -> list[DayCount]:
        return h.calendar(year)

    @app.get("/api/days/{date}")
    def get_day(h: Reads, date: dt.date) -> Day:
        return h.day(date)

    @app.get("/api/journeys")
    def get_journeys(
        h: Reads,
        mode: str | None = None,
        year: int | None = None,
        sort: Literal["recent", "longest"] = "recent",
        after: str | None = None,
        limit: Annotated[int, Query(ge=1, le=200)] = 30,
    ) -> Page[Trip]:
        return h.journeys(mode, year, sort, after, limit)

    @app.get("/api/journeys/{key}")
    def get_journey(h: Reads, key: str) -> TripDetail:
        return h.journey(key)

    @app.get("/api/review")
    def get_review(h: Reads, show: Literal["flagged", "hidden", "kept"] = "flagged") -> Review:
        return h.review(show)

    @app.put("/api/journeys/{key}/verdict")
    def put_verdict(h: Reads, key: str, b: VerdictIn) -> TripDetail:
        return h.judge(key, b.verdict)

    @app.get("/api/lines")
    def get_lines(h: Reads, year: int, mode: str | None = None) -> list[Line]:
        return h.lines(year, mode)

    @app.get("/api/places")
    def get_places(
        h: Reads,
        sort: Literal["time", "visits", "recent"] = "time",
        q: str = "",
        near: str | None = None,
        limit: Annotated[int, Query(ge=1, le=1000)] = 100,
    ) -> list[Place]:
        return h.place_list(sort, q, near, limit)

    @app.get("/api/places/{key}")
    def get_place(h: Reads, key: str) -> PlaceDetail:
        return h.place(key)

    @app.put("/api/places/{key}/position")
    def put_position(h: Reads, key: str, b: PositionIn) -> PlaceDetail:
        return h.move(key, (b.at.lat, b.at.lon) if b.at else None)

    @app.post("/api/places/{key}/merge")
    def post_merge(h: Reads, key: str, b: MergeIn) -> PlaceDetail:
        return h.merge(key, b.other)

    @app.delete("/api/places/{key}/merge/{merge_id}")
    def delete_merge(h: Reads, key: str, merge_id: int) -> PlaceDetail:
        return h.separate(key, merge_id)

    @app.put("/api/places/{key}/name")
    def put_name(h: Reads, key: str, b: NameIn) -> PlaceDetail:
        return h.rename(key, b.name)

    web.add_web(app, STATIC, LANDING)
    return app


def main(argv: Sequence[str] | None = None) -> None:
    web.serve(create_app(), argv, default_port=8378, banner=f"settings: {settings.SETTINGS.home()}")
