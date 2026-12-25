// The mock server: MSW handlers for every endpoint the app calls. One set serves the jsdom tests, Storybook and
// the visual suite.
import { HttpResponse, http } from 'msw'
import { day, detail, lines, overview, place, placeDetail, review, trip } from './fixtures'

export const mock = { name: place.name as string | null }

export function resetMock() {
  mock.name = place.name
}

const at = (path: string) => `*${path}`
const named = () => ({ ...placeDetail, place: { ...place, name: mock.name } })

export const handlers = [
  http.get(at('/api/config'), () =>
    // a data tile, so no test or screenshot asks a real tile server
    HttpResponse.json({ tiles: 'data:image/gif;base64,R0lGODlhAQABAAAAACw=', timezone: 'UTC', modes: ['cycling', 'walking'] }),
  ),
  http.get(at('/api/overview'), () => HttpResponse.json(overview)),
  http.get(at('/api/calendar'), () => HttpResponse.json([{ date: '2025-03-01', journeys: 2, km: 6.8 }])),
  http.get(at('/api/lines'), () => HttpResponse.json(lines)),
  http.get(at('/api/days/:date'), ({ params }) => HttpResponse.json({ ...day, date: params.date })),
  http.get(at('/api/journeys'), () => HttpResponse.json({ items: [trip], next: null })),
  http.get(at('/api/journeys/:key'), () => HttpResponse.json(detail)),
  http.get(at('/api/review'), () => HttpResponse.json(review)),
  http.put(at('/api/journeys/:key/verdict'), () => HttpResponse.json({ ...detail, verdict: 'hidden' })),
  http.get(at('/api/places'), () => HttpResponse.json([{ ...place, name: mock.name }])),
  http.get(at('/api/places/:key'), () => HttpResponse.json(named())),
  http.put(at('/api/places/:key/position'), () => HttpResponse.json(named())),
  http.post(at('/api/places/:key/merge'), () => HttpResponse.json(named())),
  http.delete(at('/api/places/:key/merge/:id'), () => HttpResponse.json(named())),
  http.put(at('/api/places/:key/name'), async ({ request }) => {
    mock.name = ((await request.json()) as { name: string }).name || null
    return HttpResponse.json(named())
  }),
]
