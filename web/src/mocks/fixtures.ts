// A small made-up history: two places and the way between them.
import type { Day, Line, Overview, Place, PlaceDetail, Review, Trip, TripDetail } from '../api'

const route: [number, number][] = [
  [51.0, -1.0],
  [51.01, -1.004],
  [51.02, -1.0],
  [51.03, -1.0],
]

export const trip: Trip = {
  key: '1740819600-1740820800',
  kind: 'journey',
  start: '2025-03-01T09:00:00Z',
  end: '2025-03-01T09:20:00Z',
  minutes: 20,
  km: 3.4,
  mode: 'cycling',
  mode_from: 'activity',
  sources: ['garmin'],
  from_name: 'Home',
  to_name: 'Office',
}

export const detail: TripDetail = {
  ...trip,
  reasons: [],
  verdict: null,
  route,
  speeds: [0, 14, 18, 12],
  heights: [10, 14, 20, 16],
  date: '2025-03-01',
}

export const place: Place = {
  key: '51.00000,-1.00000',
  lat: 51,
  lon: -1,
  name: 'Home',
  visits: 2,
  hours: 30.5,
  first: '2025-03-01',
  last: '2025-03-02',
}

export const placeDetail: PlaceDetail = {
  place,
  moved: false,
  nearby: [],
  merged: [],
  years: [{ year: 2025, hours: 30.5 }],
  visits: [{ start: '2025-03-01T00:00:00Z', end: '2025-03-01T09:00:00Z', minutes: 540, date: '2025-03-01' }],
}

export const day: Day = {
  date: '2025-03-01',
  previous: '2025-02-28',
  next: '2025-03-02',
  km: 3.4,
  entries: [
    {
      stop: { start: '2025-03-01T00:00:00Z', end: '2025-03-01T09:00:00Z', minutes: 540, lat: 51, lon: -1, place: place.key, name: 'Home' },
      trip: null,
      route: [],
    },
    { stop: null, trip, route },
  ],
}

export const overview: Overview = {
  first: '2024-05-01',
  last: '2025-03-02',
  journeys: 3,
  km: 120.4,
  places: 2,
  years: [
    { year: 2025, days: 2, journeys: 2, km: 20.4, modes: [{ mode: 'cycling', journeys: 2, km: 20.4 }] },
    { year: 2024, days: 1, journeys: 1, km: 100, modes: [{ mode: 'train', journeys: 1, km: 100 }] },
  ],
}

export const review: Review = {
  items: [{ trip: { ...trip, km: 900 }, reasons: ['Very far for cycling: 900 km'], verdict: null }],
  total: 2,
  hidden: 0,
  kept: 0,
}

export const lines: Line[] = [{ key: trip.key, date: '2025-03-01', mode: 'cycling', km: 3.4, route }]
