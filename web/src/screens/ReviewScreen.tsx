// The one question: "Which of these did not happen?"
import { DataView, EmptyState, format, PageHeader, Skeleton, TextLink, ToggleGroup, useLoad, useSearchParam } from 'strata-react'
import { api, duration, km, shortDate, title, type Review } from '../api'
import { useConfig } from '../useConfig'
import { VerdictButtons } from '../VerdictButtons'

type Show = 'flagged' | 'hidden' | 'kept'

function List({ review }: { review: Review }) {
  const { zone } = useConfig()
  const all = review.total > review.items.length && review.items.some(i => i.verdict === null)
  return (
    <>
      {all && (
        <p className="type-caption text-muted-foreground">
          The longest {review.items.length} of {format.integer(review.total)}.
        </p>
      )}
      <ol aria-label="Journeys to review" className="divide-y divide-border">
        {review.items.map(({ trip, reasons, verdict }) => (
          <li key={trip.key} className="flex flex-wrap items-center justify-between gap-3 py-3">
            <div className="grid gap-0.5 type-body-sm">
              <span>
                <TextLink to={`/journeys/${trip.key}`}>{title(trip.mode)}</TextLink>, {shortDate(trip.start, zone)}, {km(trip.km)} in{' '}
                {duration(trip.minutes)}
              </span>
              <span className="type-caption text-muted-foreground">{reasons.join('. ') || 'Hidden by you'}</span>
            </div>
            <VerdictButtons journey={trip.key} verdict={verdict} flagged={reasons.length > 0} />
          </li>
        ))}
      </ol>
    </>
  )
}

export function ReviewScreen() {
  const [show] = useSearchParam<Show>('show', { default: 'flagged' })
  const review = useLoad({
    queryKey: ['review', show],
    queryFn: ({ signal }) => api.get('/api/review', { query: { show }, signal }),
  })
  const data = review.status === 'ready' ? review.data : undefined
  return (
    <>
      <PageHeader
        title="Review"
        scope={
          data
            ? `${format.integer(data.total)} look wrong, ${format.integer(data.hidden)} hidden, ${format.integer(data.kept)} kept`
            : 'Journeys that cannot be right'
        }
      />
      <ToggleGroup
        label="Which journeys"
        param="show"
        options={[
          { value: 'flagged', label: 'To review' },
          { value: 'hidden', label: 'Hidden' },
          { value: 'kept', label: 'Kept' },
        ]}
      />
      <DataView
        state={review}
        isEmpty={r => r.items.length === 0}
        skeleton={<Skeleton className="h-96 w-full" />}
        empty={<EmptyState title="Nothing here" />}
      >
        {r => <List review={r} />}
      </DataView>
    </>
  )
}
