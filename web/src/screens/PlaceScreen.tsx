// The one question: "When was I here?"
import { useQueryClient } from '@tanstack/react-query'
import { useMemo, useState } from 'react'
import { useNavigate, useParams } from 'react-router'
import {
  AsyncButton,
  BarList,
  Button,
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
import { api, clock, duration, shortDate, type PlaceDetail } from '../api'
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

function Act({ label, run }: { label: string; run: () => Promise<unknown> }) {
  const queries = useQueryClient()
  const act = useAsyncAction(async () => {
    await run()
    await queries.invalidateQueries()
  })
  return (
    <AsyncButton
      type="button"
      onClick={() => void act.run()}
      phase={act.phase}
      error={act.error}
      labels={{ idle: label, pending: 'Saving', done: 'Saved' }}
    />
  )
}

/** The map of a place and its neighbours, on which its true position can be chosen. */
function Where({ detail }: { detail: PlaceDetail }) {
  const { tiles } = useConfig()
  const go = useNavigate()
  const { place, nearby, moved } = detail
  const key = place.key
  const [picking, setPicking] = useState(false)
  const [chosen, setChosen] = useState<[number, number] | null>(null)
  const markers = useMemo(
    () => [
      {
        id: key,
        at: chosen ?? ([place.lat, place.lon] as [number, number]),
        label: place.name ?? 'This place',
        selected: true, // larger, ringed and on top, among its neighbours
        colour: 'var(--danger)',
      },
      ...nearby.map(n => ({ id: n.key, at: [n.lat, n.lon] as [number, number], label: n.name ?? 'Unnamed place' })),
    ],
    [key, place, nearby, chosen],
  )
  const view = useMemo(() => ({ center: [place.lat, place.lon] as [number, number], zoom: 16 }), [place])
  const routes = useMemo(() => [], [])
  const done = () => {
    setPicking(false)
    setChosen(null)
  }
  const save = async (at: { lat: number; lon: number } | null) => {
    await api.put('/api/places/{key}/position', { path: { key }, json: { at } })
    done()
  }
  return (
    <div className="grid gap-2">
      <RouteMap
        label="Map of this place"
        routes={routes}
        markers={markers}
        view={view}
        tiles={tiles}
        markerKey={false}
        selectedId={key}
        picking={picking}
        onPick={at => setChosen([at[0], at[1]])}
        onPickCancel={done}
        pickBanner={
          <span className="rounded-md border border-border bg-background px-3 py-1 type-body-sm shadow">
            Click where the place really is; Escape cancels
          </span>
        }
        onMarkerSelect={id => void (picking || id === key || go(`/places/${id}`))}
      />
      <div className="flex flex-wrap items-center gap-2">
        {!picking && <Button onClick={() => setPicking(true)}>Set its true position</Button>}
        {picking && chosen && <Act label="Save position" run={() => save({ lat: chosen[0], lon: chosen[1] })} />}
        {picking && <Button onClick={done}>Cancel</Button>}
        {!picking && moved && <Act label="Use the recorded position" run={() => save(null)} />}
      </div>
    </div>
  )
}

function Neighbours({ detail }: { detail: PlaceDetail }) {
  const key = detail.place.key
  return (
    <>
      {detail.nearby.length > 0 && (
        <ul aria-label="Places nearby" className="divide-y divide-border">
          {detail.nearby.map(n => (
            <li key={n.key} className="flex flex-wrap items-center justify-between gap-3 py-2 type-body-sm">
              <span>
                <TextLink to={`/places/${n.key}`}>{n.name ?? 'Unnamed place'}</TextLink>
                <span className="text-muted-foreground">
                  {' '}
                  {format.integer(n.metres)} m away, {format.integer(n.visits)} visits
                </span>
              </span>
              <Act
                label="Merge into this place"
                run={() => api.post('/api/places/{key}/merge', { path: { key }, json: { other: n.key } })}
              />
            </li>
          ))}
        </ul>
      )}
      {detail.merged.length > 0 && (
        <ul aria-label="Merged into this place" className="divide-y divide-border">
          {detail.merged.map(m => (
            <li key={m.id} className="flex flex-wrap items-center justify-between gap-3 py-2 type-body-sm">
              <span>
                {m.name ?? 'Unnamed place'}, {format.integer(m.visits)} visits, merged in
              </span>
              <Act label="Separate again" run={() => api.delete('/api/places/{key}/merge/{merge_id}', { path: { key, merge_id: m.id } })} />
            </li>
          ))}
        </ul>
      )}
    </>
  )
}

function Detail({ detail }: { detail: PlaceDetail }) {
  const { zone } = useConfig()
  const { place, visits } = detail
  const years = detail.years.map(y => ({ id: String(y.year), label: String(y.year), value: Math.round(y.hours) }))
  return (
    <>
      <p className="type-body-sm">
        {format.integer(place.visits)} visits, {duration(Math.round(place.hours * 60))} in all, from {place.first} to {place.last}.
      </p>
      <Rename detail={detail} />
      <Where key={place.key} detail={detail} />
      <Neighbours detail={detail} />
      <BarList label="Hours here each year" sort="none" items={years} formatValue={h => `${format.integer(h)} h`} />
      {place.visits > 100 && <p className="type-caption text-muted-foreground">The newest 100 of {format.integer(place.visits)} visits.</p>}
      <ol aria-label="Visits, newest first" className="divide-y divide-border">
        {visits.slice(0, 100).map(v => (
          <li key={v.start} className="flex gap-4 py-2 type-body-sm">
            <span className="w-32">
              <TextLink to={`/day?d=${v.date}`}>{shortDate(v.start, zone)}</TextLink>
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
