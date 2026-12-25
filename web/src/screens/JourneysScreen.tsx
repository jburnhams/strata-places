// The one question: "Which journey was it?"
import {
  apiPage,
  EmptyState,
  InfiniteList,
  NativeSelect,
  PageHeader,
  Skeleton,
  TextLink,
  ToggleGroup,
  useInfiniteLoad,
  useLoad,
  useSearchParam,
} from 'strata-react'
import { api, duration, km, shortDate, title, type Trip } from '../api'
import { useConfig } from '../useConfig'

function Row({ t }: { t: Trip }) {
  const { zone } = useConfig()
  return (
    <div className="grid grid-cols-[9rem_1fr_auto] items-baseline gap-3 py-2 type-body-sm">
      <span className="text-muted-foreground tabular-nums">{shortDate(t.start, zone)}</span>
      <span className="min-w-0 truncate">
        <TextLink to={`/journeys/${t.key}`}>{title(t.mode)}</TextLink>
        {(t.from_name || t.to_name) && (
          <span className="text-muted-foreground">
            {' '}
            {t.from_name ?? 'somewhere'} to {t.to_name ?? 'somewhere'}
          </span>
        )}
      </span>
      <span className="text-right tabular-nums">
        {km(t.km)}
        <span className="text-muted-foreground"> {duration(t.minutes)}</span>
      </span>
    </div>
  )
}

export function JourneysScreen() {
  const { modes } = useConfig()
  const [mode, setMode] = useSearchParam<string>('mode', { default: '' })
  const [year, setYear] = useSearchParam<string>('year', { default: '' })
  const [sort] = useSearchParam<'recent' | 'longest'>('sort', { default: 'recent' })
  const overview = useLoad({ queryKey: ['overview'], queryFn: ({ signal }) => api.get('/api/overview', { signal }) })
  const trips = useInfiniteLoad({
    queryKey: ['journeys', mode, year, sort],
    queryFn: ({ cursor, signal }) =>
      api.get('/api/journeys', {
        query: { mode: mode || null, year: year ? Number(year) : null, sort, after: cursor === undefined ? null : String(cursor) },
        signal,
      }),
    itemKey: (t: Trip) => String(t.key),
    ...apiPage<Trip>(),
  })
  return (
    <>
      <PageHeader title="Journeys" scope="Every movement from one place to another" />
      <div className="flex flex-wrap items-center gap-3">
        <NativeSelect aria-label="Way of travelling" value={mode} onChange={e => setMode(e.target.value || null)} className="w-48">
          <option value="">Every way</option>
          {modes.map(m => (
            <option key={m} value={m}>
              {title(m)}
            </option>
          ))}
        </NativeSelect>
        <NativeSelect aria-label="Year" value={year} onChange={e => setYear(e.target.value || null)} className="w-32">
          <option value="">Every year</option>
          {overview.status === 'ready' &&
            overview.data.years.map(y => (
              <option key={y.year} value={y.year}>
                {y.year}
              </option>
            ))}
        </NativeSelect>
        <ToggleGroup
          label="Order"
          param="sort"
          options={[
            { value: 'recent', label: 'Newest' },
            { value: 'longest', label: 'Longest' },
          ]}
        />
      </div>
      <InfiniteList
        state={trips}
        label="Journeys"
        moreLabel="Show more journeys"
        skeleton={<Skeleton className="h-64 w-full" />}
        empty={<EmptyState title="No journeys match">Choose another way of travelling or year.</EmptyState>}
        estimateSize={40}
      >
        {t => <Row t={t} />}
      </InfiniteList>
    </>
  )
}
