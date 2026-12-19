/**
 * The family dashboard: one tabbed page per elder (APP_CONTENTS A2), in two audiences:
 * - family:   what a son, daughter or grandchild needs (is she safe, is she getting better, what
 *             can I do): Overview, Alerts, Practice, People and permissions, Teach Sahay, Record
 *             voice, Promises. No model language (L0, p_known), no file paths.
 * - insights: the memory evidence judges and presenters look at: Notebook, Skills detail, Chart.
 *
 * Self-contained on purpose: plain props in, every tab fetches its own route through `api`, no
 * global store. Day 3 tabs hide themselves when their feature flag is off (a broken feature is
 * switched off, not hot-fixed on stage). Flags come from /api/health when the caller passes them,
 * otherwise from the build-time fallback in config.ts.
 */
import { Suspense, lazy, useId, useRef, useState, type KeyboardEvent, type ReactNode } from 'react'
import { FEATURES } from '../config'
import type { MemoryMode, Slug } from '../contracts'
import { Alerts } from './Alerts'
import { Icon, type IconName } from './icons'
import { Notebook } from './Notebook'
import { Overview } from './Overview'
import { Practice } from './Practice'
import { Promises } from './Promises'
import { RecordVoice } from './RecordVoice'
import { Remembers } from './Remembers'
import { Skills } from './Skills'
import { TeachSahay } from './TeachSahay'
import { FOCUS_RING, LoadingState } from './shared'
import { humanise } from './labels'

/** recharts is large: load the Chart tab on demand so the phone's bundle stays small. */
const Chart = lazy(() => import('./Chart'))

/** The learning chart, code-split and wrapped in its own Suspense boundary (safe to mount anywhere). */
export function ChartTab() {
  return (
    <Suspense fallback={<LoadingState label="Loading the chart…" />}>
      <Chart />
    </Suspense>
  )
}

export type DashboardTabId =
  | 'overview'
  | 'notebook'
  | 'skills'
  | 'alerts'
  | 'practice'
  | 'teach'
  | 'voice'
  | 'promises'
  | 'remembers'
  | 'chart'

export interface DashboardAppProps {
  elderId: Slug
  /** simulated day of the demo state (tabs refetch when it changes) */
  day: number
  memory: MemoryMode
  /** display name; defaults to the elder id, capitalised */
  elderName?: string
  /** FEATURE_* flags from GET /api/health; falls back to config.ts */
  flags?: Record<string, boolean>
  initialTab?: DashboardTabId
  onTabChange?: (tab: DashboardTabId) => void
  /** which set of tabs to show (default family) */
  audience?: DashboardAudience
}

export type DashboardAudience = 'family' | 'insights'

interface TabDef {
  id: DashboardTabId
  label: string
  icon: IconName
  /** env flag that must be on for the tab to show */
  flag?: string
  audience: DashboardAudience
}

export const DASHBOARD_TABS: readonly TabDef[] = [
  // family
  { id: 'overview', label: 'Overview', icon: 'home', audience: 'family' },
  { id: 'alerts', label: 'Alerts', icon: 'bell', audience: 'family' },
  { id: 'practice', label: 'Practice', icon: 'coin', flag: 'FEATURE_PRACTICE', audience: 'family' },
  { id: 'remembers', label: 'People and permissions', icon: 'users', audience: 'family' },
  { id: 'teach', label: 'Teach Sahay', icon: 'pen', audience: 'family' },
  { id: 'voice', label: 'Record voice', icon: 'mic', flag: 'FEATURE_CLIPS', audience: 'family' },
  { id: 'promises', label: 'Promises', icon: 'shield', flag: 'FEATURE_PROMISES', audience: 'family' },
  // insights (demo side)
  { id: 'notebook', label: 'Notebook', icon: 'book', flag: 'FEATURE_NOTEBOOK', audience: 'insights' },
  { id: 'skills', label: 'Skills detail', icon: 'steps', audience: 'insights' },
  { id: 'chart', label: 'Memory ON vs OFF', icon: 'chart', audience: 'insights' },
]

/** Tabs of one audience whose feature flag is on (runtime flags win over the build-time fallback). */
export function visibleTabs(flags?: Record<string, boolean>, audience: DashboardAudience = 'family'): TabDef[] {
  const fallback = FEATURES as Record<string, boolean>
  return DASHBOARD_TABS.filter((t) => t.audience === audience && (!t.flag || (flags?.[t.flag] ?? fallback[t.flag] ?? true)))
}

/** Which audience a tab belongs to (routes use it to send an old link to the right page). */
export function audienceOf(tab: string | null | undefined): DashboardAudience | null {
  return DASHBOARD_TABS.find((t) => t.id === tab)?.audience ?? null
}

export function DashboardApp({
  elderId,
  day,
  memory,
  elderName,
  flags,
  initialTab,
  onTabChange,
  audience = 'family',
}: DashboardAppProps) {
  const tabs = visibleTabs(flags, audience)
  const [selected, setSelected] = useState<DashboardTabId>(initialTab ?? tabs[0]?.id ?? 'overview')
  const active = tabs.find((t) => t.id === selected) ?? tabs[0]
  const name = elderName ?? humanise(elderId)
  const baseId = useId()
  const tabRefs = useRef<Record<string, HTMLButtonElement | null>>({})

  function choose(id: DashboardTabId) {
    setSelected(id)
    onTabChange?.(id)
  }

  // WAI-ARIA tabs pattern: arrows move between tabs, Home/End jump to the ends.
  function onKeyDown(e: KeyboardEvent<HTMLDivElement>) {
    const i = tabs.findIndex((t) => t.id === active.id)
    let next = -1
    if (e.key === 'ArrowRight') next = (i + 1) % tabs.length
    else if (e.key === 'ArrowLeft') next = (i - 1 + tabs.length) % tabs.length
    else if (e.key === 'Home') next = 0
    else if (e.key === 'End') next = tabs.length - 1
    if (next === -1) return
    e.preventDefault()
    choose(tabs[next].id)
    tabRefs.current[tabs[next].id]?.focus()
  }

  let panel: ReactNode
  switch (active.id) {
    case 'overview':
      panel = <Overview elderId={elderId} elderName={name} day={day} memory={memory} />
      break
    case 'notebook':
      panel = <Notebook elderId={elderId} />
      break
    case 'skills':
      panel = <Skills elderId={elderId} day={day} memory={memory} />
      break
    case 'alerts':
      panel = <Alerts elderId={elderId} day={day} memory={memory} />
      break
    case 'practice':
      panel = <Practice elderId={elderId} day={day} memory={memory} />
      break
    case 'teach':
      panel = <TeachSahay elderId={elderId} elderName={name} />
      break
    case 'voice':
      panel = <RecordVoice elderName={name} />
      break
    case 'promises':
      panel = <Promises elderId={elderId} />
      break
    case 'remembers':
      panel = <Remembers elderId={elderId} elderName={name} day={day} memory={memory} />
      break
    case 'chart':
      panel = <ChartTab />
      break
  }

  return (
    <div className="flex min-h-full flex-col gap-6 bg-slate-50 p-6 text-slate-900">
      <header className="flex flex-wrap items-baseline justify-between gap-3">
        <h1 className="text-4xl font-extrabold">{audience === 'family' ? `${name}'s family page` : `What memory has learned about ${name}`}</h1>
        {audience === 'family' ? (
          <p className="rounded-full bg-amber-50 px-3 py-1 text-base text-amber-900 ring-1 ring-amber-200">Demo data (simulated people)</p>
        ) : (
          <p className="text-lg text-slate-600" title="The Day switch on the Demo page. The Notebook's own slider browses saved days and moves independently of this.">
            Day switch: day {day} · memory {memory === 'on' ? 'ON' : 'OFF'}
          </p>
        )}
      </header>
      <div
        role="tablist"
        aria-label={audience === 'family' ? `${name}'s family page` : `What memory has learned about ${name}`}
        className="flex flex-wrap gap-2 border-b-2 border-slate-200 pb-3"
        onKeyDown={onKeyDown}
      >
        {tabs.map((t) => {
          const isActive = t.id === active.id
          return (
            <button
              key={t.id}
              ref={(el) => {
                tabRefs.current[t.id] = el
              }}
              id={`${baseId}-tab-${t.id}`}
              type="button"
              role="tab"
              aria-selected={isActive}
              aria-controls={`${baseId}-panel`}
              tabIndex={isActive ? 0 : -1}
              onClick={() => choose(t.id)}
              className={`inline-flex min-h-12 items-center gap-2 rounded-xl px-4 text-lg font-semibold transition-colors ${FOCUS_RING} ${
                isActive ? 'bg-sky-700 text-white' : 'bg-white text-slate-700 ring-1 ring-slate-300 hover:bg-slate-100'
              }`}
            >
              <Icon name={t.icon} size={22} />
              {t.label}
            </button>
          )
        })}
      </div>
      <div id={`${baseId}-panel`} role="tabpanel" aria-labelledby={`${baseId}-tab-${active.id}`} tabIndex={0} className="focus-visible:outline-none">
        {panel}
      </div>
    </div>
  )
}

export default DashboardApp
