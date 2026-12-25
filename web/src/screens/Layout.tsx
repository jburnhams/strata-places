import { CalendarDays, CalendarRange, Flag, MapPin, Route } from 'lucide-react'
import { Outlet } from 'react-router'
import { AppShell, type NavItem } from 'strata-react'

export const nav: NavItem[] = [
  { to: '/', label: 'Years', icon: CalendarRange, end: true },
  { to: '/day', label: 'Day', icon: CalendarDays },
  { to: '/journeys', label: 'Journeys', icon: Route },
  { to: '/places', label: 'Places', icon: MapPin },
  { to: '/review', label: 'Review', icon: Flag },
]

export function Layout() {
  return (
    <AppShell product="Places" nav={nav}>
      <div className="grid max-w-6xl grid-cols-1 gap-6 pb-16">
        <Outlet />
      </div>
    </AppShell>
  )
}
