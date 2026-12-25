// The app's route tree, shared by the app, the jsdom tests and the stories. Anything a person would link to
// (the day, filters, sort) lives in the URL.
import type { RouteObject } from 'react-router'
import { DayScreen } from './screens/DayScreen'
import { JourneyScreen } from './screens/JourneyScreen'
import { JourneysScreen } from './screens/JourneysScreen'
import { Layout } from './screens/Layout'
import { NotFoundScreen } from './screens/NotFoundScreen'
import { PlaceScreen } from './screens/PlaceScreen'
import { PlacesScreen } from './screens/PlacesScreen'
import { ReviewScreen } from './screens/ReviewScreen'
import { YearsScreen } from './screens/YearsScreen'

export const routes: RouteObject[] = [
  {
    element: <Layout />,
    children: [
      { index: true, element: <YearsScreen /> },
      { path: 'day', element: <DayScreen /> },
      { path: 'journeys', element: <JourneysScreen /> },
      { path: 'journeys/:key', element: <JourneyScreen /> },
      { path: 'places', element: <PlacesScreen /> },
      { path: 'places/:key', element: <PlaceScreen /> },
      { path: 'review', element: <ReviewScreen /> },
      { path: '*', element: <NotFoundScreen /> },
    ],
  },
]
