// The visual suite, run by strata-react's own runner (`strata-visual`, from strata-react/visual):
// Playwright Chromium screenshots, light and dark, compared with committed baselines in
// tests/visual/baselines/ by pixelmatch. Two targets:
//
// - storybook: every story of the built Storybook (each screen in each server state);
// - app: the production build served as the Python server would (history fallback), each route at
//   a wide and a phone viewport, with every request answered in Node by the same MSW handlers the
//   jsdom tests use. Route states here are the ones a story cannot reach without a click: a removal
//   with its Undo bar, the bulk bar, a field's error. None of them writes to the mock server (the
//   removal is still inside its undo window when the shot is taken), so shots cannot affect each other.
//
// `npm run test:visual` builds both and compares; `npm run test:visual:update` writes new
// baselines. Look at a diff in tests/visual/output/ before accepting it.
import { defineVisualConfig } from 'strata-react/visual'
import { handlers } from './src/mocks/handlers'

// The clock is frozen, so nothing that counts from now moves between runs.
export default defineVisualConfig({
  time: '2026-11-09T12:00:00Z',
  storybook: 'storybook-static',
  app: {
    dir: 'dist-visual',
    handlers,
    viewports: ['wide', 'phone'],
    routes: [
      { name: 'years', path: '/' },
      { name: 'day', path: '/day?d=2025-03-01' },
      { name: 'journeys', path: '/journeys' },
      { name: 'journey', path: '/journeys/1740819600-1740820800' },
      { name: 'review', path: '/review' },
      { name: 'places', path: '/places' },
      { name: 'place', path: '/places/51.00000,-1.00000' },
    ],
  },
})
