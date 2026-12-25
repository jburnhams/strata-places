// The one question: "What did I do that day?"
import { ChevronLeft, ChevronRight, MapPin } from 'lucide-react'
import { useMemo, useState } from 'react'
import { ButtonLink, DataView, EmptyState, Input, PageHeader, Skeleton, TextLink, useLoad, useSearchParam } from 'strata-react'
import { RouteMap } from 'strata-react/map'
import { api, clock, dayName, duration, km, modeColour, title, today, type Day, type Entry } from '../api'
import { useConfig } from '../useConfig'

function Line({ entry, zone }: { entry: Entry; zone: string }) {
  if (entry.stop) {
    const s = entry.stop
    return (
      <li className="grid grid-cols-[7rem_1fr] gap-3 py-2">
        <span className="type-body-sm text-muted-foreground tabular-nums">
          {clock(s.start, zone)} to {clock(s.end, zone)}
        </span>
        <span className="type-body-sm">
          <TextLink to={`/places/${s.place}`} icon={MapPin}>
            {s.name ?? 'Unnamed place'}
          </TextLink>
          <span className="text-muted-foreground"> {duration(s.minutes)}</span>
        </span>
      </li>
    )
  }
  const t = entry.trip!
  const words = t.kind === 'gap' ? 'Not recorded' : title(t.mode)
  return (
    <li className="grid grid-cols-[7rem_1fr] gap-3 py-2">
      <span className="type-body-sm text-muted-foreground tabular-nums">{clock(t.start, zone)}</span>
      <span className="type-body-sm">
        <TextLink to={`/journeys/${t.key}`}>{words}</TextLink>
        <span className="text-muted-foreground">
          {' '}
          {km(t.km)}, {duration(t.minutes)}
        </span>
      </span>
    </li>
  )
}

function DayView({ day }: { day: Day }) {
  const { tiles, zone } = useConfig()
  const [selected, setSelected] = useState<string | null>(null)
  const { routes, markers } = useMemo(
    () => ({
      routes: day.entries.flatMap(e =>
        e.trip && e.route.length > 1
          ? [
              {
                id: String(e.trip.key),
                label: e.trip.kind === 'gap' ? 'Not recorded' : `${title(e.trip.mode)}, ${km(e.trip.km)}`,
                points: e.route,
                colour: e.trip.kind === 'gap' ? 'var(--muted-foreground)' : modeColour(e.trip.mode),
                weight: e.trip.kind === 'gap' ? 1 : 4,
                arrows: e.trip.kind !== 'gap',
                ends: false,
              },
            ]
          : [],
      ),
      markers: day.entries.flatMap(e =>
        e.stop ? [{ id: e.stop.start, at: [e.stop.lat, e.stop.lon] as [number, number], label: e.stop.name ?? 'Unnamed place' }] : [],
      ),
    }),
    [day],
  )
  // a day spent in one place has no route to fit the map to
  const view = routes.length === 0 && markers.length > 0 ? { center: markers[0].at, zoom: 15 } : undefined
  return (
    <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-[1fr_22rem]">
      <RouteMap
        label={`Map of ${dayName(day.date)}`}
        routes={routes}
        markers={markers}
        markerKey={false}
        view={view}
        tiles={tiles}
        selectedId={selected}
        onSelect={setSelected}
      />
      <ol aria-label="The day in order" className="divide-y divide-border">
        {day.entries.map(e => (
          <Line key={e.stop ? `s${e.stop.start}` : `t${e.trip!.key}`} entry={e} zone={zone} />
        ))}
      </ol>
    </div>
  )
}

export function DayScreen() {
  const { zone } = useConfig()
  const [date, setDate] = useSearchParam('d', { default: today(zone) })
  const day = useLoad({
    queryKey: ['day', date],
    queryFn: ({ signal }) => api.get('/api/days/{date}', { path: { date }, signal }),
  })
  const data = day.status === 'ready' ? day.data : undefined
  return (
    <>
      <PageHeader
        title="Day"
        scope={`${dayName(date)}${data && data.km ? `, ${km(data.km)}` : ''}`}
        actions={
          <div className="flex items-center gap-2">
            {data?.previous && (
              <ButtonLink to={`/day?d=${data.previous}`} icon={ChevronLeft}>
                Earlier
              </ButtonLink>
            )}
            <Input type="date" aria-label="Date" value={date} onChange={e => e.target.value && setDate(e.target.value)} />
            {data?.next && (
              <ButtonLink to={`/day?d=${data.next}`} icon={ChevronRight}>
                Later
              </ButtonLink>
            )}
          </div>
        }
      />
      <DataView
        state={day}
        isEmpty={d => d.entries.length === 0}
        skeleton={<Skeleton className="h-96 w-full" />}
        empty={<EmptyState title="Nothing recorded this day">Step to an earlier or later day, or pick a date.</EmptyState>}
      >
        {d => <DayView day={d} />}
      </DataView>
    </>
  )
}
