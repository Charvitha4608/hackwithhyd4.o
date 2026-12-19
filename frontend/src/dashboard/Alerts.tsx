/**
 * Alerts feed: STOPs, family approvals and "lost" moments, each with its Why? chips.
 *
 * Why chips here: an alert without its reasons reads like an accusation; with them the family
 * sees which memory or rule triggered it (judging: "every decision cites its evidence").
 * Red is used only for STOP alerts.
 */
import { useState } from 'react'
import { api } from '../api'
import type { Alert, Slug } from '../contracts'
import { ChipRow } from './ChipRow'
import { Icon, type IconName } from './icons'
import { ApiView, Card, EmptyState, formatSimDateTime, useApiData } from './shared'

const KIND_META: Record<Alert['kind'], { icon: IconName; label: string; ring: string; iconClass: string }> = {
  stop: { icon: 'stop', label: 'Scam stopped', ring: 'ring-red-300', iconClass: 'bg-red-600 text-white' },
  approval: { icon: 'home', label: 'Family approval', ring: 'ring-amber-300', iconClass: 'bg-amber-100 text-amber-900' },
  lost: { icon: 'compass', label: 'Got lost, helped back', ring: 'ring-slate-300', iconClass: 'bg-slate-100 text-slate-700' },
}

/** Newest first. Pure helper, also used by Overview. */
export function sortAlerts(alerts: Alert[]): Alert[] {
  return [...alerts].sort((a, b) => new Date(b.at).getTime() - new Date(a.at).getTime())
}

/** What the Alerts tab can be narrowed to. "all" keeps every kind. */
export type AlertFilter = 'all' | Alert['kind']

export const ALERT_FILTERS: readonly { id: AlertFilter; label: string }[] = [
  { id: 'all', label: 'All' },
  { id: 'stop', label: 'Scams stopped' },
  { id: 'approval', label: 'Approvals' },
  { id: 'lost', label: 'Got lost' },
]

/** Pure: the alerts of one kind, or all of them. */
export function filterAlerts(alerts: Alert[], filter: AlertFilter): Alert[] {
  return filter === 'all' ? alerts : alerts.filter((a) => a.kind === filter)
}

export function AlertItem({ alert }: { alert: Alert }) {
  const meta = KIND_META[alert.kind] ?? KIND_META.lost
  return (
    <li className={`flex gap-4 rounded-2xl bg-white p-5 ring-2 ${meta.ring}`}>
      <span className={`flex h-14 w-14 shrink-0 items-center justify-center rounded-full ${meta.iconClass}`}>
        <Icon name={meta.icon} size={30} title={meta.label} />
      </span>
      <div className="flex min-w-0 flex-1 flex-col gap-2">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <span className="text-sm font-bold uppercase tracking-wide text-slate-500">{meta.label}</span>
          <time dateTime={alert.at} className="text-base text-slate-600">
            {formatSimDateTime(alert.at)} <span className="text-sm">(simulated)</span>
          </time>
        </div>
        <p className="text-xl font-semibold text-slate-900">{alert.summary_en}</p>
        <ChipRow chips={alert.chips} label="Why?" />
      </div>
    </li>
  )
}

export function AlertList({ alerts, limit }: { alerts: Alert[]; limit?: number }) {
  const list = sortAlerts(alerts).slice(0, limit ?? alerts.length)
  if (list.length === 0) {
    return <EmptyState title="No alerts">Nothing worrying has happened. STOPs and approvals show up here.</EmptyState>
  }
  return (
    <ul className="flex flex-col gap-4" aria-live="polite">
      {list.map((a) => (
        <AlertItem key={a.id} alert={a} />
      ))}
    </ul>
  )
}

export interface AlertsProps {
  elderId: Slug
  day?: number
  memory?: string
}

export function Alerts({ elderId, day, memory }: AlertsProps) {
  const state = useApiData(() => api.dashboard(elderId), [elderId, day, memory])
  return (
    <ApiView state={state} loadingLabel="Loading alerts…">
      {(d) => (
        <Card
          title="Alerts"
          icon="bell"
          actions={
            <button
              type="button"
              onClick={state.reload}
              className="inline-flex min-h-12 items-center gap-2 rounded-xl px-4 text-lg font-semibold text-sky-800 ring-2 ring-sky-200 hover:bg-sky-50 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-sky-400"
              aria-label="Refresh alerts"
            >
              <Icon name="refresh" /> Refresh
            </button>
          }
        >
          <AlertFilterBar alerts={d.alerts} />
        </Card>
      )}
    </ApiView>
  )
}

/**
 * The filter a family member asked for: most visits are "has anything worrying happened?", which
 * is one kind of alert, not all three. Counts are on the buttons so an empty filter is obvious
 * before it is chosen.
 */
function AlertFilterBar({ alerts }: { alerts: Alert[] }) {
  const [filter, setFilter] = useState<AlertFilter>('all')
  const shown = filterAlerts(alerts, filter)
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap gap-2" role="group" aria-label="Show which alerts">
        {ALERT_FILTERS.map((f) => {
          const n = filterAlerts(alerts, f.id).length
          const active = filter === f.id
          return (
            <button
              key={f.id}
              type="button"
              aria-pressed={active}
              onClick={() => setFilter(f.id)}
              className={`inline-flex min-h-12 items-center gap-2 rounded-xl px-4 text-lg font-semibold ring-2 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-sky-400 ${
                active ? 'bg-sky-800 text-white ring-sky-800' : 'bg-white text-slate-700 ring-slate-300 hover:bg-slate-50'
              }`}
            >
              {f.label}
              <span className={`rounded-full px-2 text-base ${active ? 'bg-sky-700' : 'bg-slate-100 text-slate-600'}`}>{n}</span>
            </button>
          )
        })}
      </div>
      <AlertList alerts={shown} />
    </div>
  )
}

export default Alerts
