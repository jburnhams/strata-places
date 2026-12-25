// The one question: "Where has each year taken me?"
import { useMemo } from 'react'
import { useNavigate } from 'react-router'
import {
  BarList,
  DataView,
  EmptyState,
  format,
  NativeSelect,
  PageHeader,
  Skeleton,
  useLoad,
  useSearchParam,
  YearCalendar,
} from 'strata-react'
import { RouteMap } from 'strata-react/map'
import { api, km, modeColour, title, type Overview } from '../api'
import { useConfig } from '../useConfig'

function Calendar({ year }: { year: number }) {
  const go = useNavigate()
  const days = useLoad({
    queryKey: ['calendar', year],
    queryFn: ({ signal }) => api.get('/api/calendar', { query: { year }, signal }),
  })
  return (
    <DataView
      state={days}
      isEmpty={d => d.length === 0}
      skeleton={<Skeleton className="h-28 w-full" />}
      empty={<EmptyState title="No journeys that year" />}
    >
      {d => (
        <YearCalendar
          label={`Distance travelled each day of ${year}`}
          year={year}
          values={new Map(d.map(x => [x.date, x.km]))}
          formatValue={km}
          onSelect={date => void go(`/day?d=${date}`)}
        />
      )}
    </DataView>
  )
}

function YearMap({ year }: { year: number }) {
  const go = useNavigate()
  const { tiles } = useConfig()
  const lines = useLoad({
    queryKey: ['lines', year],
    queryFn: ({ signal }) => api.get('/api/lines', { query: { year }, signal }),
  })
  const data = lines.status === 'ready' ? lines.data : undefined
  const routes = useMemo(
    () =>
      (data ?? []).map(l => ({
        id: String(l.key),
        label: `${title(l.mode)}, ${l.date}, ${km(l.km)}`,
        points: l.route,
        colour: modeColour(l.mode),
        weight: 2,
        arrows: false,
        ends: false,
      })),
    [data],
  )
  if (lines.status === 'loading') return <Skeleton className="h-96 w-full" />
  return <RouteMap label={`Longest routes of ${year}`} routes={routes} tiles={tiles} onSelect={id => void go(`/journeys/${id}`)} />
}

function Years({ overview }: { overview: Overview }) {
  const latest = String(overview.years[0].year)
  const [chosen, setYear] = useSearchParam('year', { default: latest })
  const year = overview.years.find(y => String(y.year) === chosen) ?? overview.years[0]
  return (
    <>
      <p className="type-body-sm text-muted-foreground">
        {format.integer(overview.journeys)} journeys, {km(overview.km)} and {format.integer(overview.places)} places, from {overview.first}{' '}
        to {overview.last}.
      </p>
      <NativeSelect aria-label="Year" value={String(year.year)} onChange={e => setYear(e.target.value)} className="w-40">
        {overview.years.map(y => (
          <option key={y.year} value={y.year}>
            {y.year}
          </option>
        ))}
      </NativeSelect>
      <p className="type-body-sm">
        {format.integer(year.days)} days out, {format.integer(year.journeys)} journeys, {km(year.km)}.
      </p>
      <Calendar year={year.year} />
      <YearMap year={year.year} />
      <BarList
        label={`Distance in ${year.year} by way of travelling`}
        items={year.modes.map(m => ({ id: m.mode, label: title(m.mode), value: m.km, note: `${format.integer(m.journeys)} journeys` }))}
        formatValue={km}
      />
      <BarList
        label="Distance each year"
        sort="none"
        highlight={String(year.year)}
        items={overview.years.map(y => ({ id: String(y.year), label: String(y.year), value: y.km }))}
        formatValue={km}
      />
    </>
  )
}

export function YearsScreen() {
  const overview = useLoad({ queryKey: ['overview'], queryFn: ({ signal }) => api.get('/api/overview', { signal }) })
  return (
    <>
      <PageHeader title="Years" scope="Everywhere you have been" />
      <DataView
        state={overview}
        isEmpty={o => o.years.length === 0}
        skeleton={<Skeleton className="h-96 w-full" />}
        empty={<EmptyState title="No history yet">Load a location history with strata-takeout, then come back.</EmptyState>}
      >
        {o => (
          <div className="grid grid-cols-1 gap-6">
            <Years overview={o} />
          </div>
        )}
      </DataView>
    </>
  )
}
