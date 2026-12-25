// The server's endpoints, typed from the server itself (`places openapi`, then `npm run api-types`). Reads go
// through useLoad / useInfiniteLoad and writes through useAsyncAction; all of them call `api`.
import { createTypedApi, format } from 'strata-react'
import type { paths, Schema } from './api.generated'

export type Config = Schema<'Config'>
export type Day = Schema<'Day'>
export type Entry = Schema<'Entry'>
export type Trip = Schema<'Trip'>
export type TripDetail = Schema<'TripDetail'>
export type Stop = Schema<'Stop'>
export type Place = Schema<'Place'>
export type PlaceDetail = Schema<'PlaceDetail'>
export type Overview = Schema<'Overview'>
export type Line = Schema<'Line'>
export type Suspect = Schema<'Suspect'>
export type Review = Schema<'Review'>
export type Verdict = 'hidden' | 'kept' | null

export const api = createTypedApi<paths>()

export const km = (v: number) => `${v < 10 ? format.decimal(v) : format.integer(v)} km`

export function duration(minutes: number): string {
  if (minutes < 60) return `${minutes} min`
  const hours = Math.floor(minutes / 60)
  if (hours < 48) return `${hours} h ${minutes % 60} min`
  return `${Math.round(hours / 24)} days`
}

export const title = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)

/** One colour per way of travelling, from the chart roles, so a map and its list agree. */
export function modeColour(mode: string): string {
  if (/walk|hik/.test(mode)) return 'var(--chart-2)'
  if (/run/.test(mode)) return 'var(--chart-4)'
  if (/cycl/.test(mode)) return 'var(--chart-1)'
  if (/fly|train|subway|tram|ferry|sail/.test(mode)) return 'var(--chart-5)'
  return 'var(--chart-3)'
}

/** "1 Mar 2025" in the server's zone, so a date agrees with the day it links to. */
export const shortDate = (iso: string, zone: string) =>
  new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: zone }).format(new Date(iso))

/** Today as YYYY-MM-DD in a zone. */
export const today = (zone: string) => new Intl.DateTimeFormat('en-CA', { timeZone: zone }).format(new Date())

export const clock = (iso: string, zone: string) =>
  new Intl.DateTimeFormat(undefined, { hour: '2-digit', minute: '2-digit', timeZone: zone }).format(new Date(iso))

export const dayName = (date: string) =>
  new Intl.DateTimeFormat(undefined, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' }).format(
    new Date(`${date}T12:00:00Z`),
  )
