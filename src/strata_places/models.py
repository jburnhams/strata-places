"""The app's own tables, and read-only descriptions of the tables it browses.

`place_names` is what a person called a place. Places are worked out afresh from the stays, so a name is kept by
position, not by an id.

The history is schema `location`, written by strata-takeout (`strata-takeout-location`); this app never changes it."""

import datetime

from sqlalchemy import JSON, Boolean, Column, DateTime, Float, Integer, MetaData, String, Table, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, MappedAsDataclass, mapped_column
from strata_python.db import NAMING_CONVENTION


class Base(MappedAsDataclass, DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class PlaceName(Base):
    __tablename__ = "place_names"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, init=False)
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    name: Mapped[str] = mapped_column(String(120))
    updated: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True))


class Verdict(Base):
    """What a person said of a journey: hidden (left out of everything) or kept (no longer pointed out). Held by its
    times, as a rebuild of the history gives it a new id."""

    __tablename__ = "verdicts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, init=False)
    start_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True))
    end_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True))
    verdict: Mapped[str] = mapped_column(String(8))
    updated: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True))


class PlaceMove(Base):
    """Where a place really is, when the positions recorded there put it wrong. `lat`, `lon` say which place."""

    __tablename__ = "place_moves"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, init=False)
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    to_lat: Mapped[float] = mapped_column(Float)
    to_lon: Mapped[float] = mapped_column(Float)
    updated: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True))


class PlaceMerge(Base):
    """One place said to be another: the visits to the first are shown as visits to the second."""

    __tablename__ = "place_merges"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, init=False)
    from_lat: Mapped[float] = mapped_column(Float)
    from_lon: Mapped[float] = mapped_column(Float)
    into_lat: Mapped[float] = mapped_column(Float)
    into_lon: Mapped[float] = mapped_column(Float)
    updated: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True))


SOURCE_SCHEMA = "location"
source = MetaData(schema=SOURCE_SCHEMA)

stays = Table(
    "stays", source,
    Column("id", Integer, primary_key=True), Column("account", String(32)),
    Column("start_at", DateTime(timezone=True)), Column("end_at", DateTime(timezone=True)),
    Column("lat", Float), Column("lon", Float), Column("name", Text), Column("place_id", String(200)),
    Column("label", String(64)),
)  # fmt: skip

journeys = Table(
    "journeys", source,
    Column("id", Integer, primary_key=True), Column("account", String(32)), Column("kind", String(8)),
    Column("start_at", DateTime(timezone=True)), Column("end_at", DateTime(timezone=True)),
    Column("start_lat", Float), Column("start_lon", Float), Column("end_lat", Float), Column("end_lon", Float),
    Column("distance_m", Float), Column("fixes", Integer), Column("mode", String(64)), Column("mode_from", String(8)),
    Column("sources", JSON), Column("track_id", Integer),
)  # fmt: skip

tracks = Table(
    "tracks", source,
    Column("id", Integer, primary_key=True), Column("source", String(32)), Column("ext_id", String(300)),
)  # fmt: skip

points = Table(
    "points", source,
    Column("id", Integer, primary_key=True), Column("account", String(32)), Column("at", DateTime(timezone=True)),
    Column("lat", Float), Column("lon", Float), Column("ele", Float), Column("accuracy_m", Float),
    Column("used", Boolean), Column("doubt", String(32)), Column("source", String(32)), Column("ext_id", Text),
)  # fmt: skip
