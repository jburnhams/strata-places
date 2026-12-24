// The one question: "When was I here?"
import { useQueryClient } from '@tanstack/react-query'
import { useMemo, useState } from 'react'
import { useParams } from 'react-router'
import {
  AsyncButton,
  BarList,
  DataView,
  EmptyState,
  Field,
  format,
  Input,
  PageHeader,
  Skeleton,
  TextLink,
  useAsyncAction,
  useLoad,
} from 'strata-react'
import { RouteMap } from 'strata-react/map'
import { api, clock, duration, type PlaceDetail } from '../api'
import { useConfig } from '../useConfig'

function Rename({ detail }: { detail: PlaceDetail }) {
  const queries = useQueryClient()
  const [name, setName] = useState(detail.place.name ?? '')
  const save = useAsyncAction(async () => {
    await api.put('/api/places/{key}/name', { path: { key: detail.place.key }, json: { name } })
    await queries.invalidateQueries()
  })
  return (
    <form
      className="flex items-end gap-3"
      onSubmit={e => {
        e.preventDefault()
        void save.run()
      }}
    >
      <Field label="Your name for this place" className="w-72">
        <Input value={name} maxLength={120} onChange={e => setName(e.target.value)} />
      </Field>
      <AsyncButton type="submit" phase={save.phase} error={save.error} labels={{ idle: 'Save name', pending: 'Saving', done: 'Saved' }} />
    </form>
  )
}

function Detail({ detail }: { detail: PlaceDetail }) {
  const { tiles, zone } = useConfig()
  const { place, visits } = detail
  const markers = useMemo(
    () => [{ id: place.key, at: [place.lat, place.lon] as [number, number], label: place.name ?? 'This place' }],
    [place],
  )
  const view = useMemo(() => ({ center: [place.lat, place.lon] as [number, number], zoom: 16 }), [place])
  const routes = useMemo(() => [], [])
  const years = useMemo(() => {
    const hours = new Map<string, number>()
    for (const v of visits) hours.set(v.date.slice(0, 4), (hours.get(v.date.slice(0, 4)) ?? 0) + v.minutes / 60)
    return [...hours]
      .sort(([a], [b]) => a.localeCompare(b))
      .reverse()
      .map(([year, value]) => ({ id: year, label: year, value: Math.round(value) }))
  }, [visits])
  return (
    <>
      <p className="type-body-sm">
        {format.integer(place.visits)} visits, {duration(Math.round(place.hours * 60))} in all, from {place.first} to {place.last}.
      </p>
      <Rename detail={detail} />
      <RouteMap label="Map of this place" routes={routes} markers={markers} view={view} tiles={tiles} markerKey={false} />
      <BarList label="Hours here each year" sort="none" items={years} formatValue={h => `${format.integer(h)} h`} />
      <ol aria-label="Visits, newest first" className="divide-y divide-border">
        {visits.slice(0, 100).map(v => (
          <li key={v.start} className="flex gap-4 py-2 type-body-sm">
            <span className="w-32">
              <TextLink to={`/day?d=${v.date}`}>{format.date(v.start)}</TextLink>
            </span>
            <span className="text-muted-foreground tabular-nums">
              {clock(v.start, zone)}, {duration(v.minutes)}
            </span>
          </li>
        ))}
      </ol>
    </>
  )
}

export function PlaceScreen() {
  const key = useParams().key!
  const place = useLoad({ queryKey: ['place', key], queryFn: ({ signal }) => api.get('/api/places/{key}', { path: { key }, signal }) })
  return (
    <>
      <PageHeader title={(place.status === 'ready' && place.data.place.name) || 'Place'} />
      <DataView
        state={place}
        isEmpty={() => false}
        skeleton={<Skeleton className="h-96 w-full" />}
        empty={<EmptyState title="No such place" />}
      >
        {d => (
          <div className="grid grid-cols-1 gap-4">
            <Detail key={d.place.key} detail={d} />
          </div>
        )}
      </DataView>
    </>
  )
}
