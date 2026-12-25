"""User settings: one JSON file, `~/.places/settings.json` (the folder moves with PLACES_HOME).

PLACES_TIMEZONE and PLACES_TILES override the file.

  timezone   the IANA zone a "day" is cut in (default UTC).
  account    whose history to show (default: the account with the most journeys).
  tiles      the map tile URL template (default OpenStreetMap's standard tiles)."""

from zoneinfo import ZoneInfo

from strata_python.settings import Setting, Settings, non_empty


def _zone(value: str) -> str:
    name = non_empty(value)
    try:
        ZoneInfo(name)
    except (KeyError, ValueError) as e:
        raise ValueError(f"unknown time zone: {name}") from e
    return name


SETTINGS = Settings(
    "places",
    [
        Setting("timezone", default="UTC", normalise=_zone),
        Setting("account", default="", normalise=str.strip),
        Setting("tiles", default="https://tile.openstreetmap.org/{z}/{x}/{y}.png", normalise=non_empty),
    ],
)


def timezone() -> ZoneInfo:
    return ZoneInfo(SETTINGS.get("timezone"))
