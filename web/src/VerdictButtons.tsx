// Hide a journey that is wrong, say one is right, or take either back.
import { useQueryClient } from '@tanstack/react-query'
import { AsyncButton, useAsyncAction } from 'strata-react'
import { api, type Verdict } from './api'

function Say({ journey, verdict, label }: { journey: string; verdict: Verdict; label: string }) {
  const queries = useQueryClient()
  const say = useAsyncAction(async () => {
    await api.put('/api/journeys/{key}/verdict', { path: { key: journey }, json: { verdict } })
    await queries.invalidateQueries()
  })
  return (
    <AsyncButton
      type="button"
      onClick={() => void say.run()}
      phase={say.phase}
      error={say.error}
      labels={{ idle: label, pending: 'Saving', done: 'Saved' }}
    />
  )
}

export function VerdictButtons({ journey, verdict, flagged }: { journey: string; verdict: Verdict; flagged: boolean }) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      {verdict ? (
        <Say journey={journey} verdict={null} label={verdict === 'hidden' ? 'Show again' : 'Flag again'} />
      ) : (
        <>
          <Say journey={journey} verdict="hidden" label="Hide" />
          {flagged && <Say journey={journey} verdict="kept" label="It is right" />}
        </>
      )}
    </div>
  )
}
