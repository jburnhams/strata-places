// The one question: "Where do I go?"
import { useMemo, useState } from 'react'
import { useNavigate } from 'react-router'
import { DataView, EmptyState, format, Input, PageHeader, Skeleton, TextLink, ToggleGroup, useLoad, useSearchParam } from 'strata-react'
import { RouteMap } from 'strata-react/map'
import { api, duration, type Place } from '../api'
import { useConfig } from '../useConfig'

function List({ places }: { places: Place[] }) {
  const go = useNavigate()
  const { tiles } = useConfig()
  const markers = useMemo(
    () => places.map(p => ({ id: p.key, at: [p.lat, p.lon] as [number, number], label: p.name ?? 'Unnamed place' })),
    [places],
  )
  // fit the map to the places: an invisible line through them is the only thing RouteMap fits
  const view = useMemo(() => ({ center: [places[0].lat, places[0].lon] as [number, number], zoom: 11 }), [places])
  const routes = useMemo(() => [], [])
  return (
    <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-[1fr_24rem]">
      <RouteMap
        label="Map of these places"
        routes={routes}
        markers={markers}
        view={view}
        tiles={tiles}
        markerKey={false}
        onMarkerSelect={id => void go(`/places/${id}`)}
      />
      <ol aria-label="Places" className="divide-y divide-border">
        {places.map(p => (
          <li key={p.key} className="grid gap-0.5 py-2">
            <TextLink to={`/places/${p.key}`}>{p.name ?? `Unnamed place at ${p.lat.toFixed(3)}, ${p.lon.toFixed(3)}`}</TextLink>
            <span className="type-caption text-muted-foreground">
              {format.integer(p.visits)} visits, {duration(Math.round(p.hours * 60))}, last {p.last}
            </span>
          </li>
        ))}
      </ol>
    </div>
  )
}

export function PlacesScreen() {
  const [sort] = useSearchParam<'time' | 'visits' | 'recent'>('sort', { default: 'time' })
  const [query, setQuery] = useState('')
  const places = useLoad({
    queryKey: ['places', sort, query],
    queryFn: ({ signal }) => api.get('/api/places', { query: { sort, q: query }, signal }),
  })
  return (
    <>
      <PageHeader title="Places" scope="Where the time went" />
      <div className="flex flex-wrap items-center gap-3">
        <Input
          type="search"
          aria-label="Find a place by name"
          placeholder="Find a place by name"
          value={query}
          onChange={e => setQuery(e.target.value)}
          className="w-72"
        />
        <ToggleGroup
          label="Order"
          param="sort"
          options={[
            { value: 'time', label: 'Most time' },
            { value: 'visits', label: 'Most visits' },
            { value: 'recent', label: 'Latest' },
          ]}
        />
      </div>
      <DataView
        state={places}
        isEmpty={p => p.length === 0}
        skeleton={<Skeleton className="h-96 w-full" />}
        empty={<EmptyState title="No places match">Try part of the name.</EmptyState>}
      >
        {p => <List places={p} />}
      </DataView>
    </>
  )
}
