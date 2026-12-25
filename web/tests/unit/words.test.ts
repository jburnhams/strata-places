import { describe, expect, it } from 'vite-plus/test'
import { duration, km, modeColour } from '../../src/api'

describe('words', () => {
  it('writes distances, times and colours', () => {
    expect([km(3.44), km(1200)]).toEqual(['3.4 km', '1,200 km'])
    expect([duration(5), duration(95), duration(6000)]).toEqual(['5 min', '1 h 35 min', '4 days'])
    expect(['walking', 'running', 'cycling', 'train', 'car'].map(modeColour)).toEqual([2, 4, 1, 5, 3].map(n => `var(--chart-${n})`))
  })
})
