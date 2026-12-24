import { useLoad } from 'strata-react'
import type { TileSource } from 'strata-react/map'
import { api, type Config } from './api'

const attribution = '&copy; OpenStreetMap contributors'

/** The server's tiles and zone; the defaults stand until it answers, so a screen never waits for them. */
export function useConfig(): { tiles: { light: TileSource }; zone: string; modes: string[] } {
  const load = useLoad({ queryKey: ['config'], queryFn: ({ signal }) => api.get('/api/config', { signal }), staleTime: Infinity })
  const config: Config | undefined = load.status === 'ready' ? load.data : undefined
  return {
    tiles: { light: { url: config?.tiles ?? 'https://tile.openstreetmap.org/{z}/{x}/{y}.png', attribution } },
    zone: config?.timezone ?? 'UTC',
    modes: config?.modes ?? [],
  }
}
