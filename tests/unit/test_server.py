import datetime as dt
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, insert, update
from strata_python.testing import assert_openapi_current

from strata_places import cli, settings, suspect
from strata_places.models import SOURCE_SCHEMA, journeys, points, stays, tracks
from strata_places.server import app as server_app
from strata_places.server.app import create_app
from tests.conftest import T0

OPENAPI = Path(__file__).parents[2] / "web" / "openapi.json"


def test_the_committed_schema_is_what_the_server_answers():
    assert_openapi_current(create_app, OPENAPI)


def test_overview_calendar_and_modes(client: TestClient):
    got = client.get("/api/overview").json()
    assert (got["journeys"], got["km"], got["places"], got["first"]) == (2, 11.3, 2, "2025-03-01")
    assert got["years"][0]["modes"][0]["mode"] == "running"
    assert client.get("/api/overview").json() == got
    assert client.get("/api/calendar?year=2025").json() == [{"date": "2025-03-01", "journeys": 2, "km": 11.3}]
    config = client.get("/api/config").json()
    assert (config["timezone"], config["modes"]) == ("UTC", ["cycling", "running"])


def test_a_day_is_stops_and_trips_in_order(client: TestClient):
    day = client.get("/api/days/2025-03-01").json()
    assert ["stop" if e["stop"] else e["trip"]["kind"] for e in day["entries"]] == [
        "stop", "journey", "stop", "journey", "stop"]  # fmt: skip
    later = client.get("/api/days/2025-03-02").json()["entries"]
    assert [e["trip"]["kind"] for e in later if e["trip"]] == ["gap"]
    ride = day["entries"][1]
    assert (ride["trip"]["from_name"], ride["trip"]["to_name"], len(ride["route"]) > 2) == ("Home", "Office", True)
    assert (day["previous"], day["next"]) == (None, "2025-03-02")
    assert client.get("/api/days/2025-03-02").json()["previous"] == "2025-03-01"
    assert client.get("/api/days/2030-01-01").json()["next"] is None


def test_journeys_page_by_cursor_and_open_one(client: TestClient):
    first = client.get("/api/journeys?limit=1").json()
    assert first["items"][0]["mode"] == "running"
    second = client.get("/api/journeys", params={"limit": 1, "after": first["next"]}).json()
    assert (second["items"][0]["mode"], second["next"]) == ("cycling", None)
    longest = client.get("/api/journeys?sort=longest&limit=1&year=2025").json()
    assert longest["items"][0]["km"] == 5.7
    rest = client.get("/api/journeys", params={"sort": "longest", "after": longest["next"]}).json()
    assert [t["km"] for t in rest["items"]] == [5.6]
    assert client.get("/api/journeys?mode=cycling").json()["items"][0]["mode"] == "cycling"
    one = client.get(f"/api/journeys/{second['items'][0]['key']}").json()
    assert len(one["route"]) == len(one["speeds"]) == len(one["heights"]) > 2
    assert max(one["speeds"]) > 5
    assert client.get("/api/journeys/1").status_code == 404
    assert client.get("/api/journeys/nonsense").status_code == 404
    assert [line["mode"] for line in client.get("/api/lines?year=2025").json()] == ["cycling", "running"]
    assert client.get("/api/lines?year=2025&mode=running").json()[0]["mode"] == "running"
    assert client.get("/api/lines?year=2001").json() == []


def test_places_can_be_found_and_named(client: TestClient):
    places = client.get("/api/places").json()
    assert [p["name"] for p in places] == ["Home", "Office"]
    assert [p["visits"] for p in client.get("/api/places?sort=visits").json()] == [2, 2]
    assert client.get("/api/places?sort=recent").json()[0]["name"] == "Office"
    assert [p["name"] for p in client.get("/api/places?q=off").json()] == ["Office"]
    assert [p["name"] for p in client.get("/api/places?near=51.05,-1.0").json()] == ["Office"]
    key = places[1]["key"]
    assert len(client.get(f"/api/places/{key}").json()["visits"]) == 2
    named = client.put(f"/api/places/{key}/name", json={"name": " Work "}).json()
    assert named["place"]["name"] == "Work"
    assert client.get("/api/days/2025-03-01").json()["entries"][2]["stop"]["name"] == "Work"
    assert client.put(f"/api/places/{key}/name", json={"name": ""}).json()["place"]["name"] == "Office"
    assert client.put(f"/api/places/{key}/name", json={"name": "x" * 121}).status_code == 400
    assert client.get("/api/places/0,0").status_code == 404
    assert client.get("/api/places/nonsense").status_code == 404


def test_settings_cli_and_server(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]):
    assert str(settings.timezone()) == "UTC"
    with pytest.raises(ValueError, match="unknown time zone"):
        settings.SETTINGS.save({"timezone": "Nowhere/None"})
    seen = {}
    monkeypatch.setattr(server_app, "main", lambda argv: seen.update(argv=argv))
    cli.run_server("127.0.0.1", 1)
    assert seen["argv"] == ["--host", "127.0.0.1", "--port", "1"]
    assert cli.main(["openapi", "--check"]) in (0, 1)
    assert cli.create_app().title == "strata-places"


def history_of(engine: Engine) -> Engine:
    """The engine that writes history rows: SQLite has no schemas."""
    return engine.execution_options(schema_translate_map={SOURCE_SCHEMA: None}) if engine.name == "sqlite" else engine


def test_a_new_install_says_there_is_no_history(db_env: str):
    if not db_env.startswith("sqlite"):
        pytest.skip("only the app's own SQLite file starts without schema `location`")
    with TestClient(server_app.create_app()) as c:
        assert c.get("/api/overview").json()["years"] == []
        assert c.get("/api/config").json()["modes"] == []


def test_a_name_belongs_to_one_place(client: TestClient, seeded: Engine):
    plain = history_of(seeded)
    with plain.begin() as c:  # a second place 167 m from home, whose stays pull the two centres close
        c.execute(insert(stays).values(account="me", start_at=T0 + dt.timedelta(days=30),
                  end_at=T0 + dt.timedelta(days=31), lat=51.0015, lon=-1.0, name="Shed"))  # fmt: skip
    places = client.get("/api/places").json()
    home, shed = (next(p for p in places if p["name"] == n) for n in ("Home", "Shed"))
    client.put(f"/api/places/{home['key']}/name", json={"name": "Gym"})
    client.put(f"/api/places/{shed['key']}/name", json={"name": "Cafe"})
    assert {"Gym", "Cafe"} <= {p["name"] for p in client.get("/api/places").json()}


def test_days_covered_by_something_long_are_not_skipped(client: TestClient, seeded: Engine):
    plain = history_of(seeded)
    with plain.begin() as c:
        c.execute(insert(stays).values(account="me", start_at=T0 + dt.timedelta(days=10),
                  end_at=T0 + dt.timedelta(days=17), lat=51.0, lon=-1.0))  # fmt: skip
    assert client.get("/api/days/2025-03-20").json()["previous"] == "2025-03-18"
    assert client.get("/api/days/2025-03-13").json()["next"] == "2025-03-14"
    assert client.get("/api/days/2025-03-13").json()["previous"] == "2025-03-12"


def test_an_activity_is_drawn_from_its_own_recording(client: TestClient, seeded: Engine):
    key = client.get("/api/journeys?mode=cycling").json()["items"][0]["key"]
    before = client.get(f"/api/journeys/{key}").json()["route"]
    with history_of(seeded).begin() as c:
        c.execute(insert(tracks).values(id=1, source="watch", ext_id="ride"))
        c.execute(update(points).values(source="watch", ext_id="ride"))
        c.execute(update(journeys).where(journeys.c.mode == "cycling").values(track_id=1))
        for n in range(5):  # someone else's recording at the same time, far away
            c.execute(insert(points).values(account="me", at=T0 + dt.timedelta(minutes=60 + n, seconds=30),
                      lat=57.0, lon=-4.0, used=True, source="watch", ext_id="other"))  # fmt: skip
    assert client.get(f"/api/journeys/{key}").json()["route"] == before


def test_wrong_journeys_are_flagged_and_can_be_hidden(client: TestClient, seeded: Engine):
    with history_of(seeded).begin() as c:  # a swim of 900 km while cycling somewhere else
        c.execute(insert(journeys).values(account="me", kind="journey", start_at=T0 + dt.timedelta(minutes=65),
                  end_at=T0 + dt.timedelta(minutes=75), start_lat=57.0, start_lon=-4.0, end_lat=57.0, end_lon=-4.0,
                  distance_m=900_000.0, fixes=2, mode="swimming", mode_from="activity", sources=["x"]))  # fmt: skip
    review = client.get("/api/review").json()
    assert (review["total"], [i["trip"]["mode"] for i in review["items"]]) == (2, ["swimming", "cycling"])
    swim, ride = (i["trip"]["key"] for i in review["items"])
    assert len(review["items"][0]["reasons"]) == 3  # too fast, very far, and at the same time as the ride
    before = client.get("/api/overview").json()["km"]
    hidden = client.put(f"/api/journeys/{swim}/verdict", json={"verdict": "hidden"}).json()
    assert hidden["verdict"] == "hidden"
    assert client.get("/api/review").json()["total"] == 0  # the ride is no longer accused by it
    assert client.get("/api/overview").json()["km"] == pytest.approx(before - 900, abs=0.2)
    assert [t["mode"] for t in client.get("/api/journeys").json()["items"]] == ["running", "cycling"]
    assert "swimming" not in client.get("/api/config").json()["modes"]
    assert len(client.get("/api/days/2025-03-01").json()["entries"]) == 5
    client.put(f"/api/journeys/{ride}/verdict", json={"verdict": "kept"})
    counts = client.get("/api/review?show=kept").json()
    assert (counts["total"], counts["hidden"], counts["kept"]) == (0, 1, 1)
    assert counts["items"][0]["trip"]["key"] == ride
    assert client.get("/api/review?show=hidden").json()["items"][0]["trip"]["key"] == swim
    client.put(f"/api/journeys/{swim}/verdict", json={"verdict": None})
    assert client.get("/api/overview").json()["km"] == pytest.approx(before, abs=0.2)
    assert client.put("/api/journeys/5/verdict", json={"verdict": "hidden"}).status_code == 404
    gap = next(e["trip"]["key"] for e in client.get("/api/days/2025-03-02").json()["entries"]
               if e["trip"] and e["trip"]["kind"] == "gap")  # fmt: skip
    assert client.put(f"/api/journeys/{gap}/verdict", json={"verdict": "hidden"}).status_code == 400


def test_being_on_the_way_is_not_being_in_two_places():
    def at(minutes):
        return T0 + dt.timedelta(minutes=minutes)

    def row(i, start, end, a, b, mode):
        return SimpleNamespace(
            id=i, start_at=at(start), end_at=at(end), start_lat=a, start_lon=0.0, end_lat=b, end_lon=0.0, mode=mode,
            distance_m=500.0,
        )  # fmt: skip

    train, walk = row(1, 0, 360, 51.0, 55.0, "train"), row(2, 300, 310, 54.0, 54.0, "walking")
    assert suspect.reasons([train, walk]) == {}
    assert set(suspect.reasons([row(1, 0, 360, 51.0, 51.0, "walking"), walk])) == {1, 2}


def test_a_place_can_be_put_where_it_really_is(client: TestClient, seeded: Engine):
    home = next(p for p in client.get("/api/places").json() if p["name"] == "Home")
    url = f"/api/places/{home['key']}"
    client.put(f"{url}/name", json={"name": "Flat"})
    moved = client.put(f"{url}/position", json={"at": {"lat": 51.002, "lon": -1.001}}).json()
    assert (moved["moved"], moved["place"]["lat"], moved["place"]["lon"], moved["place"]["key"]) == (
        True, 51.002, -1.001, home["key"])  # fmt: skip
    assert moved["place"]["name"] == "Flat"
    entries = client.get("/api/days/2025-03-01").json()["entries"]
    stops = [e["stop"] for e in entries if e["stop"] and e["stop"]["place"] == home["key"]]
    assert stops
    assert all((s["lat"], s["lon"]) == (51.002, -1.001) for s in stops)
    again = client.put(f"{url}/position", json={"at": {"lat": 51.003, "lon": -1.0}}).json()
    assert again["place"]["lat"] == 51.003
    back = client.put(f"{url}/position", json={"at": None}).json()
    assert (back["moved"], back["place"]["lat"]) == (False, home["lat"])
    assert client.put(f"{url}/position", json={"at": {"lat": 91, "lon": 0}}).status_code == 422


def test_places_can_be_merged_and_separated(client: TestClient, seeded: Engine):
    plain = history_of(seeded)
    with plain.begin() as c:  # a second place some 330 m from home
        c.execute(insert(stays).values(account="me", start_at=T0 + dt.timedelta(days=30),
                  end_at=T0 + dt.timedelta(days=31), lat=51.003, lon=-1.0, name="Shed"))  # fmt: skip
    home, shed = (next(p for p in client.get("/api/places").json() if p["name"] == n) for n in ("Home", "Shed"))
    url = f"/api/places/{home['key']}"
    near = client.get(url).json()["nearby"]
    assert [(n["name"], n["metres"]) for n in near] == [("Shed", 334)]

    merged = client.post(f"{url}/merge", json={"other": shed["key"]}).json()
    assert merged["place"]["visits"] == home["visits"] + 1
    assert merged["nearby"] == []
    assert [(m["name"], m["visits"]) for m in merged["merged"]] == [("Shed", 1)]
    assert merged["place"]["name"] == "Home"  # its own name, not the one merged in
    assert "Shed" not in {p["name"] for p in client.get("/api/places").json()}
    assert client.get(f"/api/places/{shed['key']}").json()["place"]["key"] == home["key"]  # old links still work
    assert client.post(f"{url}/merge", json={"other": shed["key"]}).status_code == 400

    apart = client.delete(f"{url}/merge/{merged['merged'][0]['id']}").json()
    assert apart["place"]["visits"] == home["visits"]
    assert [n["name"] for n in apart["nearby"]] == ["Shed"]
    assert client.delete(f"{url}/merge/999").status_code == 404


def test_a_merged_place_keeps_its_own_name_and_position(client: TestClient, seeded: Engine):
    plain = history_of(seeded)
    with plain.begin() as c:
        c.execute(insert(stays).values(account="me", start_at=T0 + dt.timedelta(days=30),
                  end_at=T0 + dt.timedelta(days=31), lat=51.003, lon=-1.0, name="Shed"))  # fmt: skip
    home, shed = (next(p for p in client.get("/api/places").json() if p["name"] == n) for n in ("Home", "Shed"))
    client.put(f"/api/places/{shed['key']}/name", json={"name": "Barn"})
    client.put(f"/api/places/{shed['key']}/position", json={"at": {"lat": 51.004, "lon": -1.0}})
    url = f"/api/places/{home['key']}"
    merged = client.post(f"{url}/merge", json={"other": shed["key"]}).json()
    assert (merged["moved"], merged["place"]["lat"]) == (False, home["lat"])
    assert [m["name"] for m in merged["merged"]] == ["Barn"]
    client.put(f"{url}/name", json={"name": "Den"})
    client.put(f"{url}/position", json={"at": {"lat": 51.0001, "lon": -1.0}})
    client.put(f"{url}/position", json={"at": None})
    client.delete(f"{url}/merge/{merged['merged'][0]['id']}")
    apart = client.get(f"/api/places/{shed['key']}").json()
    assert (apart["place"]["name"], apart["moved"], apart["place"]["lat"]) == ("Barn", True, 51.004)
