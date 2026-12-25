# strata-places

Browse where you have been: years, days, journeys and places, on a map. A FastAPI backend (`src/strata_places/`) and a React app (`web/`) on [strata-react](https://github.com/jburnhams/strata-react), made from python-app-template.

It reads schema `location` of a Postgres database, written by [strata-takeout](https://github.com/jburnhams/strata-takeout) (`strata-takeout-location`), and never changes it. Its own schema holds only the names you give places and your verdicts on journeys.

## Run

```bash
uv sync
cd web && npm ci && npm run build && cd ..
PLACES_DATABASE_URL=postgresql+psycopg://... uv run places serve   # http://127.0.0.1:8378/
uv run places set timezone Europe/London                           # where a "day" is cut
uv run places set account me                                        # whose history, if it holds several (default: most journeys)
```

Map tiles come from OpenStreetMap unless `places set tiles <url template>` says otherwise: the browser asks that server for the areas you look at. Nothing else leaves the machine.

## Screens

| | |
|---|---|
| Years | a calendar of distance per day, the year's longest routes on a map, totals by way of travelling |
| Day | the day's stays and journeys in order, on a map |
| Journeys | every journey, filtered by way and year, newest or longest first; one opens with its route, speed and height |
| Review | journeys that cannot be right (too fast or far, or two places at once): hide them from totals, maps and lists, or keep them |
| Places | stays grouped within 150 m, by time, visits or recency; name them yourself, see every visit |

## Tests

`scripts/check` for Python; in `web/`: `npm run lint`, `typecheck`, `api-types:check`, `test:coverage:gate`, `test:visual`. Conventions in [AGENTS.md](AGENTS.md).
