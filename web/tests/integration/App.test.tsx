import { describe, expect, it } from 'vite-plus/test'
import { openApp, screen } from '../utils/render'

describe('the screens', () => {
  it('shows a year and its totals', async () => {
    openApp('/')
    expect(await screen.findByText(/3 journeys/)).toBeInTheDocument()
    expect(await screen.findByRole('listbox', { name: 'Distance travelled each day of 2025' })).toBeInTheDocument()
  })

  it('shows a day in order, with links on', async () => {
    openApp('/day?d=2025-03-01')
    expect(await screen.findByRole('link', { name: 'Home' })).toHaveAttribute('href', `/places/51.00000,-1.00000`)
    expect(screen.getByRole('link', { name: 'Cycling' })).toHaveAttribute('href', '/journeys/1740819600-1740820800')
  })

  it('lists journeys and opens one', async () => {
    const { user } = openApp('/journeys')
    await user.click(await screen.findByRole('link', { name: 'Cycling' }))
    expect(await screen.findByText(/from Home to Office/)).toBeInTheDocument()
  })

  it('names a place', async () => {
    const { user } = openApp('/places')
    await user.click(await screen.findByRole('link', { name: 'Home' }))
    const field = await screen.findByRole('textbox', { name: 'Your name for this place' })
    await user.clear(field)
    await user.type(field, 'Nest')
    await user.click(screen.getByRole('button', { name: 'Save name' }))
    expect(await screen.findByRole('heading', { name: 'Nest' })).toBeInTheDocument()
  })

  it('says when there is no page', async () => {
    openApp('/nowhere')
    expect(await screen.findByText('There is no such page')).toBeInTheDocument()
  })
})
