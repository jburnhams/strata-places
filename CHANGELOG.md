# Changelog

## 2026-12-29: browser faults are logged

- Takes strata-react 3.24.4 and starts its client log in the web app's `main.tsx`, so errors and slow or failed requests reach the site's collector.

## 2026-12-25

**Review:** journeys that cannot be right (too fast, too far, or two places at once) are flagged, and can be hidden or kept. Hidden ones leave totals, maps and lists. Asked: flag them and have a screen to hide them.

- **new** `src/strata_places/suspect.py`: the rules. **new** migration `verdicts`; `models.py`: the table.
- `history.py`, `server/app.py`: `/api/review`, `/api/journeys/{key}/verdict`; a journey's key is now "began-ended".
- **new** `web/src/screens/ReviewScreen.tsx`, `web/src/VerdictButtons.tsx`; `JourneyScreen.tsx`, `Layout.tsx`, `routes.tsx`, mocks, stories, visual routes and baselines.
- `README.md`, `AGENTS.md`, tests.

**An activity is drawn from its own recording.** Two recordings at once, far apart, made routes jump between them.

## 2026-12-24

**Review fixes:** dates in the set zone; a place's years count every visit; a name belongs to one place; days under long stays are not skipped; an `account` setting; a new install shows no history instead of an error.

**The app: browse journeys and places.** Asked: connect the new repo to the database and make it a great way to browse all journeys and places.

## 2026-12-24: Python 3.13 or later

- `requires-python`, `uv.lock` and the lint and type-check targets now say 3.13, the version CI and the deployments already run.

## 2026-12-24: one CI job per PR

- `.github/workflows/ci.yml`: one Linux job with parallel steps replaces the separate jobs a PR waited for.
- `.github/workflows/extended.yml`: other platforms and older Pythons, which nothing waits for.

## 2026-12-23

- Renamed the template to `strata_places`; **new** `history.py` (every query), `models.py`, screens Years, Day, Journeys, Place; sample greeting code removed.
