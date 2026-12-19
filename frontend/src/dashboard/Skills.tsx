/**
 * Skills: per-step (per kc) help level L0-L3, plus her usual slips.
 *
 * Why per kc and not per task: "finds star ✓ · taps photo ✓ · finds camera ⚠" is what a family
 * can act on (APP_CONTENTS A2 #3). Numbers come from the deterministic skill scoreboard, not from
 * an LLM; `effective` already includes forgetting since the last practice.
 */
import { api } from '../api'
import type { SkillRow, SlipRow, Slug } from '../contracts'
import { Icon } from './icons'
import { LEVELS, kcLabel, levelMeta } from './labels'
import { ApiView, Card, EmptyState, formatSimDate, useApiData } from './shared'

/** The four-rung level legend (L0 full guidance … L3 alone). */
export function LevelLegend() {
  return (
    <ul className="grid gap-2 sm:grid-cols-2" aria-label="What the levels mean">
      {LEVELS.map((l) => (
        <li key={l.level} className="flex items-center gap-3 text-base text-slate-700">
          <span className={`inline-block h-5 w-10 rounded ${l.fill}`} aria-hidden="true" />
          <span className="font-bold">{l.short}</span>
          <span>{l.long}</span>
        </li>
      ))}
    </ul>
  )
}

/** One kc: label, four segments filled up to the level, effective mastery in words + %. */
export function SkillBar({ row, compact = false }: { row: SkillRow; compact?: boolean }) {
  const meta = levelMeta(row.level)
  const pct = Math.round(Math.max(0, Math.min(1, row.effective)) * 100)
  return (
    <li className="flex flex-col gap-2">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <span className={`${compact ? 'text-lg' : 'text-xl'} font-semibold text-slate-900`}>{kcLabel(row.kc)}</span>
        <span className="text-base text-slate-600">
          {/* compact = the family pages: plain words, no L-codes */}
          {compact ? (
            <span className="font-semibold text-slate-800">{meta.plain}</span>
          ) : (
            <>
              <span className="font-bold text-slate-900">{meta.short}</span> · {meta.long}
            </>
          )}
        </span>
      </div>
      <div
        className="flex gap-1.5"
        role="img"
        aria-label={`${kcLabel(row.kc)}: level ${meta.short}, ${meta.long}; effective mastery ${pct} percent`}
      >
        {LEVELS.map((l) => (
          <span
            key={l.level}
            className={`h-4 flex-1 rounded-full ${l.level <= row.level ? levelMeta(row.level).fill : 'bg-slate-200'}`}
          />
        ))}
      </div>
      {compact ? null : (
        <span className="text-sm text-slate-500">
          effective {pct}% (p_known {Math.round(row.p_known * 100)}%, after forgetting)
        </span>
      )}
    </li>
  )
}

export function SkillBars({ skills, compact = false }: { skills: SkillRow[]; compact?: boolean }) {
  if (skills.length === 0) {
    return <EmptyState title="No skills yet">Skills appear after her first guided session.</EmptyState>
  }
  return (
    <ul className="flex flex-col gap-5">
      {skills.map((row) => (
        <SkillBar key={row.kc} row={row} compact={compact} />
      ))}
    </ul>
  )
}

/** Her usual slips with how often they were seen and when (simulated date). */
export function SlipList({ slips }: { slips: SlipRow[] }) {
  if (slips.length === 0) {
    return <p className="text-lg text-slate-500">No usual slips recorded.</p>
  }
  const sorted = [...slips].sort((a, b) => b.proof_count - a.proof_count)
  return (
    <ul className="flex flex-col gap-3">
      {sorted.map((s) => (
        <li key={`${s.kc}-${s.label_en}`} className="flex flex-wrap items-center gap-3 rounded-xl bg-slate-50 p-4 ring-1 ring-slate-200">
          <Icon name="compass" size={26} className="text-sky-700" />
          <div className="flex min-w-0 flex-1 flex-col">
            <span className="text-xl font-semibold text-slate-900">Taps {s.label_en}</span>
            <span className="text-base text-slate-600">while: {kcLabel(s.kc)}</span>
          </div>
          <span className="rounded-full bg-sky-50 px-3 py-1 text-base font-bold text-sky-900 ring-1 ring-sky-300">
            seen {s.proof_count} {s.proof_count === 1 ? 'time' : 'times'}
          </span>
          {s.last_seen ? <span className="text-base text-slate-600">last {formatSimDate(s.last_seen)}</span> : null}
        </li>
      ))}
    </ul>
  )
}

export interface SkillsProps {
  elderId: Slug
  /** refetch when the demo day or memory mode changes */
  day?: number
  memory?: string
}

export function Skills({ elderId, day, memory }: SkillsProps) {
  const state = useApiData(() => api.dashboard(elderId), [elderId, day, memory])
  return (
    <ApiView state={state} loadingLabel="Loading skills…">
      {(d) => (
        <div className="grid gap-6 lg:grid-cols-[3fr_2fr]">
          <Card title="Each step, on its own" icon="chart">
            <SkillBars skills={d.skills} />
          </Card>
          <div className="flex flex-col gap-6">
            <Card title="What the levels mean">
              <LevelLegend />
            </Card>
            <Card title="Usual slips" icon="compass">
              <SlipList slips={d.slips} />
            </Card>
          </div>
        </div>
      )}
    </ApiView>
  )
}

export default Skills
