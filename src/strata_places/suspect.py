"""Which journeys cannot be right: too fast or too far for the way of travelling, or at the same time as another one
somewhere else. They are only pointed out; what to do about one is the person's choice."""

from collections.abc import Sequence
from math import cos, radians
from typing import Any

from strata_python import geo

# the most each way of travelling averages (m/s) and covers (km); anything else is held to the speed of a fast train
SPEED = {"walking": 5.0, "hiking": 5.0, "running": 7.0, "swimming": 2.5, "cycling": 20.0, "flying": 350.0}
FAR_KM = {"walking": 80, "hiking": 80, "running": 170, "swimming": 25, "cycling": 500}
OTHER_SPEED = 90.0
NOTICE_M = 1000  # shorter than this, rough positions make any speed
APART_M = 50_000


def off_way(at: tuple[float, float], start: tuple[float, float], end: tuple[float, float]) -> float:
    """Metres from a position to the straight way between two others (flat-earth, which is near enough at 50 km)."""
    shrink = cos(radians(at[0]))
    (ax, ay), (bx, by) = (((lon - at[1]) * shrink, lat - at[0]) for lat, lon in (start, end))
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, -(ax * dx + ay * dy) / (dx * dx + dy * dy))) if dx or dy else 0.0
    return geo.distance_m(at, (at[0] + ay + t * dy, at[1] + (ax + t * dx) / shrink))


def reasons(rows: Sequence[Any]) -> dict[int, list[str]]:
    """By row id, why each doubtful journey is. `rows` are journeys in the order they began."""
    found: dict[int, list[str]] = {}
    open_: list[Any] = []  # those still going when the next begins
    for r in rows:
        took = max((r.end_at - r.start_at).total_seconds(), 1.0)
        km = r.distance_m / 1000
        if r.distance_m > NOTICE_M and r.distance_m / took > SPEED.get(r.mode, OTHER_SPEED):
            found.setdefault(r.id, []).append(
                f"Too fast for {r.mode}: {r.distance_m / took * 3.6:,.0f} km/h on average"
            )
        if km > FAR_KM.get(r.mode, float("inf")):
            found.setdefault(r.id, []).append(f"Very far for {r.mode}: {km:,.0f} km")
        open_ = [o for o in open_ if o.end_at > r.start_at]
        for o in open_:
            apart = off_way((r.start_lat, r.start_lon), (o.start_lat, o.start_lon), (o.end_lat, o.end_lon))
            if apart > APART_M:
                for one, other in ((r, o), (o, r)):
                    found.setdefault(one.id, []).append(f"At the same time as {other.mode} {apart / 1000:,.0f} km away")
        open_.append(r)
    return found
