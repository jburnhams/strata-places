"""What the screens ask of the history: days, journeys, places. Everything is read from schema `location`; the only
write is a person's own name for a place."""

import datetime as dt
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Literal
from zoneinfo import ZoneInfo

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session
from strata_python import geo
from strata_python.contracts import ApiModel, Page

from strata_places import suspect
from strata_places.models import PlaceMerge, PlaceMove, PlaceName, Verdict, journeys, points, stays, tracks

PLACE_METRES = 150
NEARBY_METRES = 1000
VAGUE_METRES = 500
ROUTE_TOLERANCE_M = 8

Route = list[tuple[float, float]]


class Stop(ApiModel):
    start: dt.datetime
    end: dt.datetime
    minutes: int
    lat: float
    lon: float
    place: str  # the place's key
    name: str | None


class Trip(ApiModel):
    key: str  # "began-ended" in seconds: stable over a rebuild, unlike a row id, and apart for two begun together
    kind: Literal["journey", "gap"]
    start: dt.datetime
    end: dt.datetime
    minutes: int
    km: float
    mode: str
    mode_from: str
    sources: list[str]
    from_name: str | None
    to_name: str | None


class TripDetail(Trip):
    reasons: list[str]  # why it looks wrong, if it does
    verdict: Literal["hidden", "kept"] | None
    route: Route
    speeds: list[float]  # km/h, one per route point
    heights: list[float | None]
    date: dt.date


class Suspect(ApiModel):
    trip: Trip
    reasons: list[str]
    verdict: Literal["hidden", "kept"] | None


class Review(ApiModel):
    items: list[Suspect]  # longest first
    total: int
    hidden: int
    kept: int


class Entry(ApiModel):
    stop: Stop | None = None
    trip: Trip | None = None
    route: Route = []  # noqa: RUF012 (pydantic copies a default)


class Day(ApiModel):
    date: dt.date
    previous: dt.date | None
    next: dt.date | None
    km: float
    entries: list[Entry]


class DayCount(ApiModel):
    date: dt.date
    journeys: int
    km: float


class ModeTotal(ApiModel):
    mode: str
    journeys: int
    km: float


class YearTotal(ApiModel):
    year: int
    days: int
    journeys: int
    km: float
    modes: list[ModeTotal]


class Overview(ApiModel):
    first: dt.date | None
    last: dt.date | None
    journeys: int
    km: float
    places: int
    years: list[YearTotal]


class Place(ApiModel):
    key: str
    lat: float
    lon: float
    name: str | None
    visits: int
    hours: float
    first: dt.date
    last: dt.date


class Visit(ApiModel):
    start: dt.datetime
    end: dt.datetime
    minutes: int
    date: dt.date


class YearHours(ApiModel):
    year: int
    hours: float


class Nearby(ApiModel):
    key: str
    lat: float
    lon: float
    name: str | None
    visits: int
    metres: int


class Merged(ApiModel):
    id: int
    name: str | None
    visits: int


class PlaceDetail(ApiModel):
    place: Place
    moved: bool  # whether its position is one the person gave
    nearby: list[Nearby]  # other places within a kilometre, nearest first
    merged: list[Merged]  # places said to be this one
    years: list[YearHours]  # newest first, over every visit
    visits: list[Visit]  # newest first, at most 500


class Line(ApiModel):
    key: str
    date: dt.date
    mode: str
    km: float
    route: Route


def utc(at: dt.datetime) -> dt.datetime:
    return at.replace(tzinfo=dt.UTC) if at.tzinfo is None else at  # SQLite gives naive times back


def minutes(a: dt.datetime, b: dt.datetime) -> int:
    return round((b - a).total_seconds() / 60)


def key_of(lat: float, lon: float) -> str:
    return f"{lat:.5f},{lon:.5f}"


def key_at(start: dt.datetime, end: dt.datetime) -> str:
    return f"{int(utc(start).timestamp())}-{int(utc(end).timestamp())}"


def position(key: str) -> tuple[float, float]:
    try:
        lat, lon = (float(x) for x in key.split(","))
    except ValueError as e:
        raise KeyError(f"no such place: {key}") from e
    return lat, lon


@dataclass
class Absorbed:
    """A place merged into another, as it was on its own."""

    merge: int
    at: tuple[float, float]
    name: str | None
    visits: int


@dataclass
class Spot:
    """One place: its cluster of stays."""

    at: tuple[float, float]
    seconds: float
    stays: list[Any]
    name: str | None
    moved: tuple[float, float] | None = None
    merged: list["Absorbed"] = field(default_factory=list["Absorbed"])

    @property
    def shown(self) -> tuple[float, float]:
        """Where to draw it. `at` still says which place it is."""
        return self.moved or self.at


class Places:
    """The stays grouped into places. Worked out once per rebuild of the history, as it takes a second or two."""

    def __init__(self, s: Session, account: str, moves: list[PlaceMove], merges: list[PlaceMerge]):
        rows = s.execute(
            select(stays).where(stays.c.account == account).order_by(stays.c.start_at)
        ).all()  # fmt: skip
        seconds = [max((r.end_at - r.start_at).total_seconds(), 1.0) for r in rows]
        self.spots: list[Spot] = []
        self.of_stay: dict[dt.datetime, Spot] = {}
        for c in geo.cluster([(r.lat, r.lon) for r in rows], PLACE_METRES, seconds):
            members = [rows[i] for i in sorted(c.members)]
            named: dict[str, float] = defaultdict(float)
            for i in c.members:
                if rows[i].name or rows[i].label:
                    named[rows[i].name or rows[i].label.title()] += seconds[i]
            spot = Spot(c.at, c.weight, members, max(named, key=named.__getitem__, default=None))
            self.spots.append(spot)
        anchors = {spot.at: spot for spot in self.spots}  # every place found, to the one it is now part of
        self.found = _Grid((at, at) for at in anchors)
        visits = {at: len(spot.stays) for at, spot in anchors.items()}

        def at_(lat: float, lon: float) -> Spot | None:
            own = self.own(lat, lon)
            return anchors[own] if own else None

        for m in moves:  # before merging: a position belongs to the place it was given for, not to what takes it in
            if spot := at_(m.lat, m.lon):
                spot.moved = (m.to_lat, m.to_lon)

        for m in merges:
            gone, into = at_(m.from_lat, m.from_lon), at_(m.into_lat, m.into_lon)
            if gone is None or into is None or gone is into:
                continue
            into.stays = sorted(into.stays + gone.stays, key=lambda r: r.start_at)
            into.seconds += gone.seconds
            into.merged += [Absorbed(m.id, gone.at, gone.name, visits[gone.at]), *gone.merged]
            into.name = into.name or gone.name
            for at, spot in anchors.items():
                if spot is gone:
                    anchors[at] = into
        self.spots = sorted({id(s): s for s in anchors.values()}.values(), key=lambda s: -s.seconds)
        for spot in self.spots:
            for r in spot.stays:
                self.of_stay[utc(r.start_at)] = spot
        moved = [(spot.moved, spot) for spot in self.spots if spot.moved]
        self.index = _Grid([*anchors.items(), *moved])

    def own(self, lat: float, lon: float) -> tuple[float, float] | None:
        """The place as found, before any merge, that something saved at this position belongs to."""
        near = self.found.within((lat, lon), PLACE_METRES)
        return near[0][1] if near else None

    def within(self, at: tuple[float, float], metres: float) -> list[tuple[float, Spot]]:
        """Each place within reach once, nearest first."""
        seen: dict[int, tuple[float, Spot]] = {}
        for d, spot in self.index.within(at, metres):
            seen.setdefault(id(spot), (d, spot))
        return list(seen.values())

    def near(self, lat: float, lon: float, metres: float = PLACE_METRES) -> "Spot | None":
        found = self.index.within((lat, lon), metres)
        return found[0][1] if found else None


class _Grid:
    """Positions by cell, so that "what is near here" does not walk every place."""

    def __init__(self, items: Any):
        self.cells: dict[tuple[int, int], list[tuple[tuple[float, float], Any]]] = defaultdict(list)
        for at, value in items:
            self.cells[(int(at[0] * 100), int(at[1] * 100))].append((at, value))

    def within(self, at: tuple[float, float], metres: float) -> list[tuple[float, Any]]:
        rows = int(metres / 1100) + 1
        columns = rows * 4
        row, column = int(at[0] * 100), int(at[1] * 100)
        found = [
            (d, value)
            for r in range(row - rows, row + rows + 1)
            for c in range(column - columns, column + columns + 1)
            for there, value in self.cells.get((r, c), ())
            if (d := geo.distance_m(at, there)) <= metres
        ]
        return sorted(found, key=lambda f: f[0])


class History:
    """The reads for one account in one time zone. `cache` outlives a request: it holds what takes long to work out."""

    def __init__(self, s: Session, zone: ZoneInfo, cache: dict[str, Any], account: str = ""):
        self.s, self.zone, self.cache = s, zone, cache
        most = select(journeys.c.account).group_by(journeys.c.account).order_by(func.count().desc())
        self.account: str = account or s.execute(most.limit(1)).scalar() or ""

    def date(self, at: dt.datetime) -> dt.date:
        return utc(at).astimezone(self.zone).date()

    def midnight(self, day: dt.date) -> dt.datetime:
        return dt.datetime.combine(day, dt.time(), self.zone).astimezone(dt.UTC)

    def _edits(self) -> tuple[list[tuple[float, ...]], list[tuple[float, ...]]]:
        return (
            [(m.lat, m.lon, m.to_lat, m.to_lon) for m in self._moved()],
            [(m.id, m.from_lat, m.from_lon, m.into_lat, m.into_lon) for m in self._merged()],
        )

    def _moved(self) -> list[PlaceMove]:
        return list(self.s.scalars(select(PlaceMove).order_by(PlaceMove.id)))

    def _merged(self) -> list[PlaceMerge]:
        return list(self.s.scalars(select(PlaceMerge).order_by(PlaceMerge.id)))

    def _version(self) -> tuple[Any, ...]:
        """Changes when the history is rebuilt, or the account or zone it is read in."""
        stamps = [
            tuple(self.s.execute(select(func.count(), func.max(t.c.id)).where(t.c.account == self.account)).one())
            for t in (stays, journeys)
        ]
        return (self.account, str(self.zone), *stamps, str(self._edits()))

    @property
    def places(self) -> Places:
        version = self._version()
        if self.cache.get("version") != version:
            self.cache.clear()
            self.cache.update(version=version, places=Places(self.s, self.account, self._moved(), self._merged()))
        return self.cache["places"]

    def _owner(self, name: PlaceName) -> Spot | None:
        """The one place a saved name belongs to: the nearest, so a neighbour never takes it too."""
        return self.places.near(name.lat, name.lon)

    def names(self) -> dict[tuple[float, float], str]:
        owned = [(spot, n) for n in self.s.scalars(select(PlaceName)) if (spot := self._owner(n))]
        owned.sort(key=lambda o: -geo.distance_m((o[1].lat, o[1].lon), o[0].at))  # the nearest is written last
        return {spot.at: n.name for spot, n in owned}

    def name_of(self, spot: Spot | None, names: dict[tuple[float, float], str]) -> str | None:
        return None if spot is None else names.get(spot.at, spot.name)

    def _verdicts(self) -> dict[tuple[dt.datetime, dt.datetime], Any]:
        return {(utc(v.start_at), utc(v.end_at)): v.verdict for v in self.s.scalars(select(Verdict))}

    def _judged(self) -> str:
        """Names the verdicts as they stand, for caching what leaves hidden journeys out."""
        return str(sorted((start.timestamp(), end.timestamp(), v) for (start, end), v in self._verdicts().items()))

    def _shown(self) -> Any:
        """The condition that leaves hidden journeys out."""
        hidden = [times for times, verdict in self._verdicts().items() if verdict == "hidden"]
        if not hidden:
            return journeys.c.account == self.account
        q = select(journeys.c.id, journeys.c.start_at, journeys.c.end_at).where(
            journeys.c.account == self.account, journeys.c.start_at.in_([start for start, _ in hidden])
        )
        ids = [r.id for r in self.s.execute(q) if (utc(r.start_at), utc(r.end_at)) in hidden]
        return (journeys.c.account == self.account) & journeys.c.id.notin_(ids)

    def _reasons(self) -> dict[int, list[str]]:
        _ = self.places  # drops the cache after a rebuild
        held = f"reasons {self._judged()}"
        if held not in self.cache:
            q = select(journeys).where(self._shown(), journeys.c.kind == "journey")
            self.cache[held] = suspect.reasons(self.s.execute(q.order_by(journeys.c.start_at)).all())
        return self.cache[held]

    def review(self, show: Literal["flagged", "hidden", "kept"], limit: int = 100) -> Review:
        limit = limit if show == "flagged" else 100_000  # every judgement can be taken back
        """Journeys to look at: those that look wrong and nobody has judged, or those judged."""
        reasons, verdicts = self._reasons(), self._verdicts()
        q = select(journeys).where(journeys.c.account == self.account, journeys.c.kind == "journey")
        times = [start for start, _ in verdicts]
        rows = self.s.execute(q.where(journeys.c.id.in_(list(reasons)) | journeys.c.start_at.in_(times))).all()
        groups: dict[str, list[Any]] = {"flagged": [], "hidden": [], "kept": []}
        for r in rows:
            verdict = verdicts.get((utc(r.start_at), utc(r.end_at)))
            if verdict or r.id in reasons:
                groups[verdict or "flagged"].append(r)
        chosen = sorted(groups[show], key=lambda r: -r.distance_m)[:limit]
        names = self.names()
        items = [
            Suspect(trip=self._trip(r, names), reasons=reasons.get(r.id, []),
                    verdict=None if show == "flagged" else show)
            for r in chosen
        ]  # fmt: skip
        return Review(items=items, total=len(groups["flagged"]), hidden=len(groups["hidden"]), kept=len(groups["kept"]))

    def judge(self, key: str, verdict: Literal["hidden", "kept"] | None) -> TripDetail:
        row = self._row(key)
        if row.kind != "journey":
            raise ValueError("Only a journey can be hidden or kept.")
        start, end = utc(row.start_at), utc(row.end_at)
        for v in self.s.scalars(select(Verdict).where(Verdict.start_at == start)).all():
            if utc(v.end_at) == end:
                self.s.delete(v)
        if verdict:
            self.s.add(Verdict(start_at=start, end_at=end, verdict=verdict, updated=dt.datetime.now(dt.UTC)))
        self.s.commit()
        return self.journey(key)

    def _trip(self, r: Any, names: dict[tuple[float, float], str]) -> Trip:
        places = self.places
        start, end = utc(r.start_at), utc(r.end_at)
        return Trip(
            key=key_at(start, end), kind=r.kind, start=start, end=end, minutes=minutes(start, end),
            km=round(r.distance_m / 1000, 2), mode=r.mode, mode_from=r.mode_from, sources=list(r.sources or []),
            from_name=self.name_of(places.near(r.start_lat, r.start_lon, PLACE_METRES * 2), names),
            to_name=self.name_of(places.near(r.end_lat, r.end_lon, PLACE_METRES * 2), names),
        )  # fmt: skip

    def _route(self, r: Any) -> list[Any]:
        """A journey's positions: an activity's own recording where it has one, else all there are in its time."""
        start, end = utc(r.start_at), utc(r.end_at)
        if r.track_id is not None:
            t = self.s.execute(select(tracks.c.source, tracks.c.ext_id).where(tracks.c.id == r.track_id)).first()
            if t and len(own := self._fixes(start, end, points.c.source == t.source, points.c.ext_id == t.ext_id)) > 1:
                return own
        return self._fixes(start, end)

    def _fixes(self, start: dt.datetime, end: dt.datetime, *where: Any) -> list[Any]:
        q = select(points.c.at, points.c.lat, points.c.lon, points.c.ele).where(
            points.c.account == self.account,
            *where,
            points.c.at >= start,
            points.c.at <= end,
            points.c.used,
            points.c.doubt.is_(None),
            (points.c.accuracy_m.is_(None)) | (points.c.accuracy_m <= VAGUE_METRES),
        )
        return list(self.s.execute(q.order_by(points.c.at)).all())

    def day(self, day: dt.date) -> Day:
        start, end = self.midnight(day), self.midnight(day + dt.timedelta(days=1))
        names, places = self.names(), self.places

        def overlapping(table: Any, *more: Any) -> list[Any]:
            mine = table.c.account == self.account
            q = select(table).where(mine, table.c.start_at < end, table.c.end_at > start, *more)
            return list(self.s.execute(q.order_by(table.c.start_at)).all())

        entries: list[tuple[dt.datetime, Entry]] = []
        km = 0.0
        for r in overlapping(stays):
            spot = places.of_stay.get(utc(r.start_at))
            at = spot.at if spot else (r.lat, r.lon)
            lat, lon = spot.shown if spot else at
            stop = Stop(
                start=utc(r.start_at), end=utc(r.end_at), minutes=minutes(r.start_at, r.end_at), lat=lat, lon=lon,
                place=key_of(*at), name=self.name_of(spot, names),
            )  # fmt: skip
            entries.append((stop.start, Entry(stop=stop)))
        shown = self._shown()
        for r in overlapping(journeys, shown):
            trip = self._trip(r, names)
            route: Route = []
            if trip.kind == "journey":
                if trip.start >= start:  # counted on the day it began, as in the calendar
                    km += trip.km
                fixes = self._route(r)
                route = geo.simplify([(f.lat, f.lon) for f in fixes], ROUTE_TOLERANCE_M)
            else:
                route = [(r.start_lat, r.start_lon), (r.end_lat, r.end_lon)]
            entries.append((trip.start, Entry(trip=trip, route=route)))
        return Day(
            date=day, previous=self._neighbour(start, before=True), next=self._neighbour(end, before=False),
            km=round(km, 2), entries=[e for _, e in sorted(entries, key=lambda x: x[0])],
        )  # fmt: skip

    def _neighbour(self, edge: dt.datetime, before: bool) -> dt.date | None:
        """The nearest day before or after that has anything, including something lasting over several days."""
        found: list[dt.datetime] = []
        for t in (journeys, stays):
            mine = self._shown() if t is journeys else t.c.account == self.account
            if before:
                q = select(func.max(t.c.end_at)).where(mine, t.c.start_at < edge)
            elif self.s.execute(select(t.c.id).where(mine, t.c.start_at < edge, t.c.end_at > edge).limit(1)).first():
                return self.date(edge)
            else:
                q = select(func.min(t.c.start_at)).where(mine, t.c.start_at >= edge)
            if (value := self.s.execute(q).scalar()) is not None:
                found.append(utc(value))
        if not found:
            return None
        if before:
            return self.date(min(max(found), edge - dt.timedelta(microseconds=1)))
        return self.date(min(found))

    def _moves(self, *where: Any) -> list[Any]:
        q = select(journeys.c.start_at, journeys.c.distance_m, journeys.c.mode).where(
            self._shown(), journeys.c.kind == "journey", *where
        )
        return list(self.s.execute(q).all())

    def calendar(self, year: int) -> list[DayCount]:
        start, end = self.midnight(dt.date(year, 1, 1)), self.midnight(dt.date(year + 1, 1, 1))
        days: dict[dt.date, list[float]] = defaultdict(list)
        for r in self._moves(journeys.c.start_at >= start, journeys.c.start_at < end):
            days[self.date(r.start_at)].append(r.distance_m)
        return [DayCount(date=d, journeys=len(v), km=round(sum(v) / 1000, 2)) for d, v in sorted(days.items())]

    def overview(self) -> Overview:
        places = len(self.places.spots)  # first: it drops the cache after a rebuild
        held = f"overview {self._judged()}"
        if found := self.cache.get(held):
            return found
        years: dict[int, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
        days: dict[int, set[dt.date]] = defaultdict(set)
        for r in self._moves():
            date = self.date(r.start_at)
            years[date.year][r.mode].append(r.distance_m)
            days[date.year].add(date)
        totals = [
            YearTotal(
                year=year, days=len(days[year]), journeys=sum(len(v) for v in modes.values()),
                km=round(sum(map(sum, modes.values())) / 1000, 1),
                modes=sorted(
                    (ModeTotal(mode=m, journeys=len(v), km=round(sum(v) / 1000, 1)) for m, v in modes.items()),
                    key=lambda m: -m.km,
                ),
            )
            for year, modes in sorted(years.items(), reverse=True)
        ]  # fmt: skip
        every = [d for found_days in days.values() for d in found_days]
        result = Overview(
            first=min(every, default=None), last=max(every, default=None), journeys=sum(y.journeys for y in totals),
            km=round(sum(y.km for y in totals), 1), places=places, years=totals,
        )  # fmt: skip
        self.cache[held] = result
        return result

    def modes(self) -> list[str]:
        q = select(journeys.c.mode).where(self._shown(), journeys.c.kind == "journey")
        return sorted(self.s.execute(q.distinct()).scalars())

    def journeys(self, mode: str | None, year: int | None, sort: str, after: str | None, limit: int) -> Page[Trip]:
        """One page, newest or longest first; the cursor is the last row's sort value and id."""
        column = journeys.c.distance_m if sort == "longest" else journeys.c.start_at
        q = select(journeys).where(self._shown(), journeys.c.kind == "journey")
        if mode:
            q = q.where(journeys.c.mode == mode)
        if year:
            q = q.where(
                journeys.c.start_at >= self.midnight(dt.date(year, 1, 1)),
                journeys.c.start_at < self.midnight(dt.date(year + 1, 1, 1)),
            )
        if after:
            value, _, last = after.partition("~")
            edge: Any = float(value) if sort == "longest" else dt.datetime.fromisoformat(value)
            q = q.where((column < edge) | ((column == edge) & (journeys.c.id < int(last))))
        rows = self.s.execute(q.order_by(column.desc(), journeys.c.id.desc()).limit(limit + 1)).all()
        names = self.names()
        more = len(rows) > limit
        rows = rows[:limit]
        cursor = None
        if more:
            tail = rows[-1]
            value = tail.distance_m if sort == "longest" else utc(tail.start_at).isoformat()
            cursor = f"{value}~{tail.id}"
        return Page[Trip](items=[self._trip(r, names) for r in rows], next=cursor)

    def _row(self, key: str) -> Any:
        try:
            start = dt.datetime.fromtimestamp(int(key.partition("-")[0]), dt.UTC)
        except (ValueError, OverflowError, OSError) as e:
            raise KeyError(f"no such journey: {key}") from e
        q = select(journeys).where(
            journeys.c.account == self.account,
            journeys.c.start_at >= start,
            journeys.c.start_at < start + dt.timedelta(seconds=1),
        )
        for row in self.s.execute(q):
            if key_at(row.start_at, row.end_at) == key:
                return row
        raise KeyError(f"no such journey: {key}")

    def journey(self, key: str) -> TripDetail:
        row = self._row(key)
        trip = self._trip(row, self.names())
        fixes = self._route(row) if trip.kind == "journey" else []
        full = [(f.lat, f.lon) for f in fixes]
        kept = set(geo.simplify(full, ROUTE_TOLERANCE_M / 2))
        route: Route = []
        speeds: list[float] = []
        heights: list[float | None] = []
        previous = None
        for f in fixes:
            if (f.lat, f.lon) not in kept:
                continue
            if previous is not None:
                seconds = (f.at - previous.at).total_seconds()
                speed = geo.distance_m((previous.lat, previous.lon), (f.lat, f.lon)) / seconds * 3.6 if seconds else 0
            else:
                speed = 0.0
            route.append((f.lat, f.lon))
            speeds.append(round(speed, 1))
            heights.append(f.ele)
            previous = f
        return TripDetail(
            **trip.model_dump(), route=route, speeds=speeds, heights=heights, date=self.date(trip.start),
            reasons=self._reasons().get(row.id, []), verdict=self._verdicts().get((trip.start, trip.end)),
        )  # fmt: skip

    def lines(self, year: int, mode: str | None, limit: int = 800) -> list[Line]:
        """A year's longest routes, thinned hard, to draw together."""
        _ = self.places  # drops the cache after a rebuild
        wanted = f"lines {year} {mode} {limit} {self._judged()}"
        if wanted in self.cache:
            return self.cache[wanted]
        where = [
            self._shown(),
            journeys.c.kind == "journey",
            journeys.c.start_at >= self.midnight(dt.date(year, 1, 1)),
            journeys.c.start_at < self.midnight(dt.date(year + 1, 1, 1)),
        ]
        if mode:
            where.append(journeys.c.mode == mode)
        q = select(journeys).where(*where).order_by(journeys.c.distance_m.desc()).limit(limit)
        lines: list[Line] = []
        for r in sorted(self.s.execute(q).all(), key=lambda r: r.start_at):
            fixes = self._route(r)  # this journey's only, not the whole year's
            route = geo.simplify([(f.lat, f.lon) for f in fixes], 40)
            if len(route) > 1:
                lines.append(
                    Line(key=key_at(r.start_at, r.end_at), date=self.date(r.start_at), mode=r.mode,
                         km=round(r.distance_m / 1000, 2), route=route)
                )  # fmt: skip
        self.cache[wanted] = lines
        return lines

    def _place(self, spot: Spot, names: dict[tuple[float, float], str]) -> Place:
        return Place(
            key=key_of(*spot.at), lat=spot.shown[0], lon=spot.shown[1], name=self.name_of(spot, names),
            visits=len(spot.stays), hours=round(spot.seconds / 3600, 1), first=self.date(spot.stays[0].start_at),
            last=self.date(spot.stays[-1].start_at),
        )  # fmt: skip

    def place_list(self, sort: str, q: str, near: str | None, limit: int) -> list[Place]:
        """Places by time spent, visits or last visit; `near` keeps those within 2 km of a position, nearest first."""
        names = self.names()
        if near:
            spots = [spot for _, spot in self.places.within(position(near), 2000)]
        else:
            spots = self.places.spots
            if sort == "visits":
                spots = sorted(spots, key=lambda p: -len(p.stays))
            elif sort == "recent":
                spots = sorted(spots, key=lambda p: -utc(p.stays[-1].start_at).timestamp())
        if q:
            spots = [p for p in spots if q.lower() in (self.name_of(p, names) or "").lower()]
        return [self._place(p, names) for p in spots[:limit]]

    def _spot(self, key: str) -> Spot:
        spot = self.places.near(*position(key))
        if spot is None:
            raise KeyError(f"no such place: {key}")
        return spot

    def place(self, key: str) -> PlaceDetail:
        spot = self._spot(key)
        visits = [
            Visit(start=utc(r.start_at), end=utc(r.end_at), minutes=minutes(r.start_at, r.end_at),
                  date=self.date(r.start_at))
            for r in reversed(spot.stays[-500:])
        ]  # fmt: skip
        hours: dict[int, float] = defaultdict(float)
        for r in spot.stays:
            hours[self.date(r.start_at).year] += (r.end_at - r.start_at).total_seconds() / 3600
        years = [YearHours(year=y, hours=round(h, 1)) for y, h in sorted(hours.items(), reverse=True)]
        names = self.names()
        nearby = [
            Nearby(key=key_of(*o.at), lat=o.shown[0], lon=o.shown[1], name=self.name_of(o, names),
                   visits=len(o.stays), metres=round(geo.distance_m(spot.shown, o.shown)))
            for _, o in self.places.within(spot.shown, NEARBY_METRES)
            if o is not spot
        ]  # fmt: skip
        return PlaceDetail(
            place=self._place(spot, names), years=years, visits=visits, moved=spot.moved is not None,
            nearby=sorted(nearby, key=lambda n: n.metres)[:20],
            merged=[Merged(id=m.merge, name=self._given(m.at) or m.name, visits=m.visits) for m in spot.merged],
        )  # fmt: skip

    def rename(self, key: str, name: str) -> PlaceDetail:
        """Call a place something; an empty name goes back to what the history says."""
        name = name.strip()
        if len(name) > 120:
            raise ValueError("Use at most 120 characters for the name.")
        spot = self._spot(key)
        places = self.places
        for n in self.s.scalars(select(PlaceName)).all():
            if places.own(n.lat, n.lon) == spot.at:  # names of places merged in are kept for separating
                self.s.execute(delete(PlaceName).where(PlaceName.id == n.id))
        if name:
            self.s.add(PlaceName(lat=spot.at[0], lon=spot.at[1], name=name, updated=dt.datetime.now(dt.UTC)))
        self.s.commit()
        return self.place(key)

    def _given(self, at: tuple[float, float]) -> str | None:
        """The name the person gave the place found at `at`."""
        places = self.places
        return next((n.name for n in self.s.scalars(select(PlaceName)) if places.own(n.lat, n.lon) == at), None)

    def move(self, key: str, to: tuple[float, float] | None) -> PlaceDetail:
        """Say where a place really is; None goes back to where its recorded positions put it."""
        spot = self._spot(key)
        places = self.places  # once: deleting changes what it would be rebuilt from
        for m in self._moved():
            if places.own(m.lat, m.lon) == spot.at:
                self.s.delete(m)
        if to:
            now = dt.datetime.now(dt.UTC)
            self.s.add(PlaceMove(lat=spot.at[0], lon=spot.at[1], to_lat=to[0], to_lon=to[1], updated=now))
        self.s.commit()
        return self.place(key)

    def merge(self, key: str, other: str) -> PlaceDetail:
        """Count the visits to `other` as visits to this place."""
        into, gone = self._spot(key), self._spot(other)
        if into is gone:
            raise ValueError("That is already this place.")
        now = dt.datetime.now(dt.UTC)
        self.s.add(
            PlaceMerge(from_lat=gone.at[0], from_lon=gone.at[1], into_lat=into.at[0], into_lon=into.at[1], updated=now)
        )
        self.s.commit()
        return self.place(key_of(*into.at))

    def separate(self, key: str, merge_id: int) -> PlaceDetail:
        spot = self._spot(key)
        if merge_id not in [m.merge for m in spot.merged]:
            raise KeyError(f"no such merge: {merge_id}")
        self.s.execute(delete(PlaceMerge).where(PlaceMerge.id == merge_id))
        self.s.commit()
        return self.place(key)
