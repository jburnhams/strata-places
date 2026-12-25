// The one question: "Which way did I go, and how fast?"
import { useMemo } from 'react'
import { useParams } from 'react-router'
import { CursorScope, DataView, EmptyState, format, geo, LineChart, PageHeader, Skeleton, TextLink, useLoad } from 'strata-react'
import { RouteMap } from 'strata-react/map'
import { api, clock, duration, km, modeColour, shortDate, title, type TripDetail } from '../api'
import { useConfig } from '../useConfig'
import { VerdictButtons } from '../VerdictButtons'

function Detail({ trip }: { trip: TripDetail }) {
  const { tiles, zone } = useConfig()
  const routes = useMemo(
    () => (trip.route.length > 1 ? [{ id: 'trip', label: title(trip.mode), points: trip.route, colour: modeColour(trip.mode) }] : []),
    [trip],
  )
  const series = useMemo(() => {
    const along = geo.cumulative(trip.route)
    const length = along.at(-1) ?? 0
    return {
      ticks: [0, length / 4, length / 2, (length * 3) / 4, length],
      speed: trip.speeds.map((y, i) => ({ x: along[i], y })),
      height: trip.heights.flatMap((y, i) => (y === null ? [] : [{ x: along[i], y }])),
    }
  }, [trip])
  return (
    <CursorScope>
      {(trip.reasons.length > 0 || trip.verdict === 'hidden') && (
        <p role="note" className="type-body-sm">
          {trip.verdict === 'hidden' ? 'Hidden: left out of totals, maps and lists. ' : ''}
          {trip.reasons.join('. ')}
        </p>
      )}
      {trip.kind === 'journey' && <VerdictButtons journey={trip.key} verdict={trip.verdict} flagged={trip.reasons.length > 0} />}
      <p className="type-body-sm">
        <TextLink to={`/day?d=${trip.date}`}>{shortDate(trip.start, zone)}</TextLink>, {clock(trip.start, zone)} to {clock(trip.end, zone)}.{' '}
        {km(trip.km)} in {duration(trip.minutes)}
        {trip.from_name && `, from ${trip.from_name}`}
        {trip.to_name && ` to ${trip.to_name}`}.
      </p>
      <p className="type-caption text-muted-foreground">
        Way of travelling from {trip.mode_from === 'speed' ? 'its speed' : trip.mode_from === 'google' ? 'Google' : 'the activity'}.
        Positions from {trip.sources.join(', ')}.
      </p>
      {routes.length > 0 ? (
        <RouteMap label="Route of this journey" routes={routes} tiles={tiles} cursor />
      ) : (
        <EmptyState title="No route was recorded">The place changed, but nothing followed the way there.</EmptyState>
      )}
      {series.speed.length > 2 && (
        <LineChart
          label="Speed along the way"
          series={series.speed}
          seriesLabel="Speed"
          xTicks={series.ticks}
          formatX={x => km(x / 1000)}
          xLabel="Distance"
          formatY={y => `${format.integer(y)} km/h`}
          cursor
        />
      )}
      {series.height.length > 2 && (
        <LineChart
          label="Height along the way"
          series={series.height}
          seriesLabel="Height"
          xTicks={series.ticks}
          formatX={x => km(x / 1000)}
          xLabel="Distance"
          formatY={y => `${format.integer(y)} m`}
          cursor
        />
      )}
    </CursorScope>
  )
}

export function JourneyScreen() {
  const key = useParams().key!
  const trip = useLoad({ queryKey: ['journey', key], queryFn: ({ signal }) => api.get('/api/journeys/{key}', { path: { key }, signal }) })
  return (
    <>
      <PageHeader title={trip.status === 'ready' ? (trip.data.kind === 'gap' ? 'Not recorded' : title(trip.data.mode)) : 'Journey'} />
      <DataView
        state={trip}
        isEmpty={() => false}
        skeleton={<Skeleton className="h-96 w-full" />}
        empty={<EmptyState title="No such journey" />}
      >
        {t => (
          <div className="grid grid-cols-1 gap-4">
            <Detail trip={t} />
          </div>
        )}
      </DataView>
    </>
  )
}
