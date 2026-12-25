// The other states of each screen: empty, sparse and unnamed data, and the controls.
import { fireEvent } from '@testing-library/react'
import { HttpResponse, http } from 'msw'
import { describe, expect, it } from 'vite-plus/test'
import { day, detail, overview, place, placeDetail, trip } from '../../src/mocks/fixtures'
import { openApp, screen, waitFor } from '../utils/render'
import { server } from '../utils/server'

const get = (path: string, body: object) => server.use(http.get(`*${path}`, () => HttpResponse.json(body)))
const gap = { ...trip, key: '1', kind: 'gap', from_name: null, to_name: null }

describe('years', () => {
  it('says when there is no history', async () => {
    get('/api/overview', { ...overview, years: [] })
    openApp('/')
    expect(await screen.findByText('No history yet')).toBeInTheDocument()
  })

  it('changes year, and falls back from one it does not have', async () => {
    get('/api/calendar', [])
    const { user } = openApp('/?year=1999')
    expect(await screen.findByText('No journeys that year')).toBeInTheDocument()
    await user.selectOptions(screen.getByRole('combobox', { name: 'Year' }), '2024')
    expect(await screen.findByText(/1 days out/)).toBeInTheDocument()
  })

  it('opens a day from the calendar', async () => {
    const { user, router } = openApp('/')
    await user.click(await screen.findByRole('option', { name: /^1 Mar 2025/ }))
    await waitFor(() => expect(router.state.location.search).toContain('d=2025-03-01'))
  })
})

describe('the year map', () => {
  it('opens a journey from its line', async () => {
    const { router, container } = openApp('/')
    const line = await waitFor(() => {
      const found = container.querySelector('path.leaflet-interactive')
      expect(found).not.toBeNull()
      return found!
    })
    fireEvent.click(line)
    await waitFor(() => expect(router.state.location.pathname).toContain('/journeys/'))
  })
})

describe('day', () => {
  it('shows today when no date is asked for, and nothing recorded', async () => {
    get('/api/days/:date', { ...day, previous: null, next: null, km: 0, entries: [] })
    openApp('/day')
    expect(await screen.findByText('Nothing recorded this day')).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Earlier' })).not.toBeInTheDocument()
  })

  it('draws a gap, an unnamed stop and a picked date', async () => {
    const stop = { ...day.entries[0].stop!, name: null }
    get('/api/days/:date', {
      ...day,
      entries: [
        { stop, trip: null, route: [] },
        { stop: null, trip: gap, route: detail.route },
      ],
    })
    const { router } = openApp('/day?d=2025-03-01')
    expect(await screen.findByRole('link', { name: 'Unnamed place' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Not recorded' })).toBeInTheDocument()
    const date = screen.getByLabelText('Date')
    fireEvent.change(date, { target: { value: '' } })
    fireEvent.change(date, { target: { value: '2025-02-01' } })
    await waitFor(() => expect(router.state.location.search).toContain('d=2025-02-01'))
  })

  it('centres a day spent in one place', async () => {
    get('/api/days/:date', { ...day, entries: [day.entries[0]] })
    openApp('/day?d=2025-03-01')
    expect(await screen.findByRole('link', { name: 'Home' })).toBeInTheDocument()
  })
})

describe('journeys', () => {
  it('filters by way, year and order, with unnamed ends', async () => {
    get('/api/journeys', {
      items: [
        { ...trip, key: '2', from_name: null },
        { ...trip, key: '3', to_name: null },
        { ...trip, key: '4', from_name: null, to_name: null, km: 300, minutes: 4000 },
      ],
      next: null,
    })
    const { user, router } = openApp('/journeys')
    expect(await screen.findByText(/somewhere to Office/)).toBeInTheDocument()
    expect(screen.getByText(/Home to somewhere/)).toBeInTheDocument()
    await user.selectOptions(screen.getByRole('combobox', { name: 'Way of travelling' }), 'walking')
    await user.selectOptions(await screen.findByRole('combobox', { name: 'Year' }), '2024')
    await waitFor(() => expect(router.state.location.search).toContain('year=2024'))
    await user.selectOptions(screen.getByRole('combobox', { name: 'Way of travelling' }), '')
    await user.selectOptions(screen.getByRole('combobox', { name: 'Year' }), '')
    await waitFor(() => expect(router.state.location.search).toBe(''))
  })

  it('asks for the next page', async () => {
    server.use(
      http.get('*/api/journeys', ({ request }) =>
        HttpResponse.json(
          new URL(request.url).searchParams.get('after')
            ? { items: [{ ...trip, key: '5', mode: 'walking' }], next: null }
            : { items: [trip], next: 'more' },
        ),
      ),
    )
    const { user } = openApp('/journeys')
    await user.click(await screen.findByRole('button', { name: 'Show more journeys' }))
    expect(await screen.findByRole('link', { name: 'Walking' })).toBeInTheDocument()
  })

  it.each([
    [{ ...detail, kind: 'gap', mode_from: 'speed', route: [], speeds: [], heights: [], from_name: null, to_name: null }, 'Not recorded'],
    [{ ...detail, mode_from: 'google', heights: [null, null, null, null] }, 'Cycling'],
  ])('opens a journey with what it has', async (body, heading) => {
    get('/api/journeys/:key', body)
    openApp('/journeys/1')
    expect(await screen.findByRole('heading', { name: heading })).toBeInTheDocument()
  })
})

describe('places', () => {
  it('finds none by name', async () => {
    get('/api/places', [])
    const { user } = openApp('/places')
    await user.type(screen.getByRole('searchbox'), 'x')
    expect(await screen.findByText('No places match')).toBeInTheDocument()
  })

  it('lists unnamed places and opens one', async () => {
    get('/api/places', [{ ...place, name: null }])
    get('/api/places/:key', { ...placeDetail, place: { ...place, name: null } })
    const { user } = openApp('/places')
    await user.click(await screen.findByRole('link', { name: 'Unnamed place at 51.000, -1.000' }))
    expect(await screen.findByRole('heading', { name: 'Place' })).toBeInTheDocument()
  })

  it('opens a place from the map and counts hours by year', async () => {
    const visit = placeDetail.visits[0]
    get('/api/places/:key', {
      ...placeDetail,
      place: { ...place, visits: 300 },
      years: [{ year: 2025, hours: 18 }],
      visits: [visit, { ...visit, start: '2025-02-01T00:00:00Z' }, { ...visit, start: '2024-01-01T00:00:00Z', date: '2024-01-01' }],
    })
    const { user, router } = openApp('/places')
    await user.click(await screen.findByRole('button', { name: /Home/ }))
    await waitFor(() => expect(router.state.location.pathname).toContain('/places/'))
    expect(await screen.findByRole('list', { name: 'Visits, newest first' })).toBeInTheDocument()
    expect(screen.getByText('The newest 100 of 300 visits.')).toBeInTheDocument()
  })
})

describe('correcting a place', () => {
  const at = `/places/${place.key}`
  const map = (container: HTMLElement) => container.querySelector<HTMLElement>('.leaflet-container')!

  function record() {
    const said: { method: string; path: string; body: string }[] = []
    server.events.on('request:start', ({ request }) => {
      if (request.method === 'GET') return
      void request
        .clone()
        .text()
        .then(body => said.push({ method: request.method, path: new URL(request.url).pathname, body }))
    })
    return said
  }

  it('puts it where the map is clicked', async () => {
    const said = record()
    const { user, container } = openApp(at)
    await user.click(await screen.findByRole('button', { name: 'Set its true position' }))
    await waitFor(() => expect(map(container)).toHaveClass('strata-map-picking'))
    fireEvent.keyDown(map(container), { key: 'Enter' })
    await user.click(await screen.findByRole('button', { name: 'Save position' }))
    await waitFor(() => expect(said).toHaveLength(1))
    expect(said[0].method).toBe('PUT')
    expect(JSON.parse(said[0].body).at.lat).toBeCloseTo(place.lat, 3)
    expect(await screen.findByRole('button', { name: 'Set its true position' })).toBeInTheDocument()
  })

  it('gives up with Cancel or Escape, and goes back to the recorded position', async () => {
    const said = record()
    get('/api/places/:key', { ...placeDetail, moved: true })
    const { user, container } = openApp(at)
    await user.click(await screen.findByRole('button', { name: 'Set its true position' }))
    await user.click(screen.getByRole('button', { name: 'Cancel' }))
    await user.click(screen.getByRole('button', { name: 'Set its true position' }))
    await waitFor(() => expect(map(container)).toHaveClass('strata-map-picking'))
    fireEvent.keyDown(map(container), { key: 'Escape' })
    await user.click(await screen.findByRole('button', { name: 'Use the recorded position' }))
    await waitFor(() => expect(said.map(s => JSON.parse(s.body))).toEqual([{ at: null }]))
  })

  it('lists what is nearby, merges it, and separates it again', async () => {
    const said = record()
    const other = { key: '51.00300,-1.00000', lat: 51.003, lon: -1, name: null, visits: 2, metres: 334 }
    get('/api/places/:key', { ...placeDetail, nearby: [other], merged: [{ id: 7, name: null, visits: 1 }] })
    const { user } = openApp(at)
    expect(await screen.findByText(/334 m away/)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Merge into this place' }))
    await user.click(screen.getByRole('button', { name: 'Separate again' }))
    await waitFor(() => expect(said.map(s => s.method)).toEqual(['POST', 'DELETE']))
    expect(JSON.parse(said[0].body)).toEqual({ other: other.key })
    expect(said[1].path.endsWith('/merge/7')).toBe(true)
  })

  it('opens a nearby place from its marker', async () => {
    const other = { key: '51.00100,-1.00000', lat: 51.001, lon: -1, name: 'Shed', visits: 2, metres: 111 }
    get('/api/places/:key', { ...placeDetail, nearby: [other] })
    const { user, router } = openApp(at)
    expect(await screen.findByRole('button', { name: /^Home/ })).toHaveAttribute('aria-pressed', 'true')
    await user.click(await screen.findByRole('button', { name: /^Shed/ }))
    await waitFor(() => expect(router.state.location.pathname).toContain('51.00100'))
  })
})

describe('review', () => {
  it('lists what looks wrong and hides one', async () => {
    let said: unknown
    server.use(
      http.put('*/api/journeys/:key/verdict', async ({ request }) => {
        said = await request.json()
        return HttpResponse.json(detail)
      }),
    )
    const { user } = openApp('/review')
    expect(await screen.findByText('Very far for cycling: 900 km')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Hide' }))
    await waitFor(() => expect(said).toEqual({ verdict: 'hidden' }))
  })

  it('shows what was judged, and takes it back', async () => {
    get('/api/review', { items: [{ trip, reasons: [], verdict: 'hidden' }], total: 0, hidden: 1, kept: 0 })
    openApp('/review?show=hidden')
    expect(await screen.findByRole('button', { name: 'Show again' })).toBeInTheDocument()
    expect(screen.getByText('Hidden by you')).toBeInTheDocument()
  })

  it('says when there is nothing', async () => {
    get('/api/review', { items: [], total: 0, hidden: 0, kept: 0 })
    openApp('/review')
    expect(await screen.findByText('Nothing here')).toBeInTheDocument()
  })

  it.each([
    [{ ...detail, verdict: 'hidden', reasons: [] }, 'Show again'],
    [{ ...detail, verdict: null, reasons: ['Too fast'] }, 'It is right'],
    [{ ...detail, verdict: 'kept', reasons: ['Too fast'] }, 'Flag again'],
  ])('says so on the journey itself', async (body, button) => {
    get('/api/journeys/:key', body)
    openApp('/journeys/1')
    expect(await screen.findByRole('button', { name: button })).toBeInTheDocument()
  })
})
