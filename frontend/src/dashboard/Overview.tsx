/**
 * Overview: today at a glance for the family (Beat 8 opens here).
 *
 * Shows the simulated "today", every step's level, the latest alerts with their Why? chips, and
 * the practice stage per money task. One GET /dashboard/{elder} call feeds it all.
 */
import { api } from '../api'
import type { DashboardResponse, Slug } from '../contracts'
import { AlertList } from './Alerts'
import { PracticeStages } from './Practice'
import { SkillBars, SlipList } from './Skills'
import { ApiView, Card, formatSimDateLong, useApiData } from './shared'

const LATEST_ALERTS = 3

export interface OverviewProps {
  elderId: Slug
  /** display name, e.g. "Amma" */
  elderName?: string
  day?: number
  memory?: string
}

/** Count of steps she does alone (L3) vs needs help with; drives the one-line headline. */
export function summarise(d: DashboardResponse): { alone: number; total: number; stops: number } {
  return {
    alone: d.skills.filter((s) => s.level >= 3).length,
    total: d.skills.length,
    stops: d.alerts.filter((a) => a.kind === 'stop').length,
  }
}

/** Days between two ISO instants, or null if either is missing. */
function daysBetween(from: string | null | undefined, to: string | null | undefined): number | null {
  if (!from || !to) return null
  const a = Date.parse(from)
  const b = Date.parse(to)
  if (Number.isNaN(a) || Number.isNaN(b)) return null
  return Math.floor((b - a) / 86_400_000)
}

/**
 * The one line a family member opens this page for: is she safe?
 * Scams stopped in the last week, and when the last alert of any kind was.
 */
export function safetyLine(d: DashboardResponse): string {
  const recentStops = d.alerts.filter((a) => {
    if (a.kind !== 'stop') return false
    const days = daysBetween(a.at, d.sim_now)
    return days != null && days <= 7
  }).length
  const last = d.alerts.reduce<string | null>((acc, a) => (acc && acc >= a.at ? acc : a.at), null)
  const lastDays = daysBetween(last, d.sim_now)
  const lastText =
    lastDays == null
      ? 'no alerts yet'
      : lastDays <= 0
        ? 'last alert: today'
        : lastDays === 1
          ? 'last alert: yesterday'
          : `last alert: ${lastDays} days ago`
  return `${recentStops === 0 ? 'No scams' : `${recentStops} scam${recentStops === 1 ? '' : 's'} stopped`} this week · ${lastText}`
}

export function Overview({ elderId, elderName, day, memory }: OverviewProps) {
  const state = useApiData(() => api.dashboard(elderId), [elderId, day, memory])
  const name = elderName ?? elderId
  return (
    <ApiView state={state} loadingLabel="Loading today…">
      {(d) => {
        const s = summarise(d)
        return (
          <div className="flex flex-col gap-6">
            {/* Safety first: a family member opens this page to ask "is she safe?", then "is she
                getting better?". The page header already carries the demo badge, so the date line
                no longer repeats "simulated". */}
            <section className="rounded-2xl bg-sky-900 p-6 text-white shadow-sm">
              <p className="text-base font-semibold uppercase tracking-wide text-sky-200">Safety</p>
              <p className="text-3xl font-extrabold">{safetyLine(d)}</p>
              <p className="mt-2 text-xl text-sky-100">
                {name} does {s.alone} of {s.total} steps alone
                {s.stops > 0 ? ` · ${s.stops} scam${s.stops === 1 ? '' : 's'} stopped in all` : ''}.
              </p>
              <p className="mt-1 text-base text-sky-300">
                {formatSimDateLong(d.sim_now)}
                {day != null ? ` · day ${day}` : ''}
              </p>
            </section>
            <div className="grid gap-6 lg:grid-cols-2">
              <Card title="Skills at a glance" icon="chart">
                <SkillBars skills={d.skills} compact />
              </Card>
              <Card title="Latest alerts" icon="bell">
                <AlertList alerts={d.alerts} limit={LATEST_ALERTS} />
              </Card>
              <Card title="Usual slips" icon="compass">
                <SlipList slips={d.slips} />
              </Card>
              <Card title="Money practice" icon="coin">
                <PracticeStages practice={d.practice} />
              </Card>
            </div>
          </div>
        )
      }}
    </ApiView>
  )
}

export default Overview
