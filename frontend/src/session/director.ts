/**
 * Pure routing and Demo Director beat plans (docs/DEMO_SCRIPT.md).
 *
 * Why pure: App.tsx performs the side effects, but WHAT each beat sets up (elder, day, memory,
 * the SMS to deliver, the task to start) is data the selfcheck can assert without a browser.
 */
import type { MemoryMode, ScreenId, Slug } from '../contracts'
import type { StartIntent } from './match'

/**
 * Pages, by who looks at them:
 * - picker, phone:     the grandparent (face picker, then ONLY the phone and Sahay's dock)
 * - family:            her family (the family tabs of the dashboard)
 * - demo, dashboard,   judges and presenters (phone + judge column, the memory insight tabs,
 *   compare            Amma vs Nanna). "#/dashboard" is kept as the insights address.
 */
export type Route = 'picker' | 'phone' | 'family' | 'demo' | 'dashboard' | 'compare'

/** Routes only judges and presenters see (they get the top nav and the service status bar). */
export const DEMO_ROUTES: readonly Route[] = ['demo', 'dashboard', 'compare']

/** Dashboard tabs a beat may open (a subset of DashboardTabId, kept as strings here). */
export type BeatTab = 'notebook' | 'chart'

export interface RouteState {
  route: Route
  /** dashboard tab from "#/dashboard/<tab>" or "#/family/<tab>" */
  tab: string | null
}

/** "#/" picker · "#/phone" · "#/family[/<tab>]" · "#/demo" · "#/dashboard[/<tab>]" · "#/compare".
 * Unknown -> picker. */
export function parseHash(hash: string): RouteState {
  const path = hash.replace(/^#/, '').replace(/^\/+/, '')
  const [head, tab] = path.split('/')
  if (head === 'phone') return { route: 'phone', tab: null }
  if (head === 'demo') return { route: 'demo', tab: null }
  if (head === 'family') return { route: 'family', tab: tab || null }
  if (head === 'dashboard') return { route: 'dashboard', tab: tab || null }
  if (head === 'compare') return { route: 'compare', tab: null }
  return { route: 'picker', tab: null }
}

export function hashFor(route: Route, tab?: string | null): string {
  if (route === 'picker') return '#/'
  if ((route === 'dashboard' || route === 'family') && tab) return `#/${route}/${tab}`
  return `#/${route}`
}

/** Beat 7b's new payee (DEMO_SCRIPT): masked number, never the full one. */
export const BEAT_7B_PAYEE = 'xxxxxx3210'
export const BEAT_7B_AMOUNT = 15000

export interface BeatPlan {
  route: Route
  tab?: BeatTab
  /** Director Reset first (POST /demo/reset + every frontend store), as Beat 1 asks */
  reset?: boolean
  /** POST /demo/state with this (every beat names elder, day and memory) */
  demo: { elder_id: Slug; day: number; memory: MemoryMode }
  /** deliver this SMS (POST /demo/scam_sms) */
  sms?: 'cbi' | 'bank_otp'
  /** then open this screen (outside a session) */
  open?: ScreenId
  /** set the new-payee mask first (Beat 7b) */
  newPayeeMasked?: string
  /** then start this task */
  start?: StartIntent
  /** end any running session first (abandoned) */
  endSession: boolean
}

/**
 * What the Director's "jump to beat" does (docs/DEMO_SCRIPT.md). Every beat sets elder, day and
 * memory explicitly, so jumping in any order gives the same state.
 */
export function beatPlan(beat: string): BeatPlan {
  const amma = (day: number, memory: 'on' | 'off'): BeatPlan['demo'] => ({ elder_id: 'amma', day, memory })
  switch (beat) {
    case '1':
      // Director -> Reset; the face picker (her first tap unlocks audio). Beat 2 follows: Day 1.
      return { route: 'picker', reset: true, demo: amma(1, 'on'), endSession: true }
    case '2':
      return { route: 'demo', demo: amma(1, 'on'), open: 'home.main', endSession: true }
    case '3':
      return { route: 'demo', demo: amma(12, 'on'), open: 'home.main', endSession: true }
    case '4':
      // The Notebook slider moves Day 1 -> Day 12 itself; the demo stays on Amma, Day 12.
      return { route: 'dashboard', tab: 'notebook', demo: amma(12, 'on'), endSession: false }
    case '5':
      return { route: 'demo', demo: amma(12, 'off'), open: 'home.main', endSession: true }
    case '6':
      // SplitCompare runs its own Amma-vs-Nanna sessions (Day 12, memory ON) on "Run compare".
      // Reset first (DEMO_SCRIPT Beat 6): a finished Beat 3 teaches the Day-12 live state, which
      // would otherwise make Amma's plan all L3 and the split screen show Amma = Nanna.
      return { route: 'compare', reset: true, demo: amma(12, 'on'), endSession: true }
    case '7':
      return { route: 'demo', demo: amma(12, 'on'), sms: 'cbi', open: 'messages.inbox', endSession: true }
    case '7b':
      return {
        route: 'demo',
        demo: amma(12, 'on'),
        newPayeeMasked: BEAT_7B_PAYEE,
        start: { task_id: 'send_money', contact_id: 'new', payee_masked: BEAT_7B_PAYEE, amount: BEAT_7B_AMOUNT },
        endSession: true,
      }
    case '8':
      // Dashboard with the Beat 7 STOP alert (Day 12, memory ON) and the chart.
      return { route: 'dashboard', tab: 'chart', demo: amma(12, 'on'), endSession: false }
    default:
      return { route: 'demo', demo: amma(1, 'on'), endSession: false }
  }
}
