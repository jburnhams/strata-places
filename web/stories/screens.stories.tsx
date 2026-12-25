import type { Meta, StoryObj } from '@storybook/react-vite'
import { AppAt } from './app-at'

const meta = { title: 'Screens', component: AppAt, parameters: { layout: 'fullscreen' } } satisfies Meta<typeof AppAt>
export default meta
type Story = StoryObj<typeof meta>

export const Years: Story = { args: { route: '/' } }
export const Day: Story = { args: { route: '/day?d=2025-03-01' } }
export const Journeys: Story = { args: { route: '/journeys' } }
export const Journey: Story = { args: { route: '/journeys/1740819600-1740820800' } }
export const Review: Story = { args: { route: '/review' } }
export const Places: Story = { args: { route: '/places' } }
export const Place: Story = { args: { route: '/places/51.00000,-1.00000' } }
