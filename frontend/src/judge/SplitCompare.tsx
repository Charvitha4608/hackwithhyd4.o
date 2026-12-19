/**
 * Beat 6: Amma vs Nanna, the same request with two different memories, side by side.
 *
 * Why real sessions: the plans must come from the real engine + scoreboards, not a mock-up. We
 * start one session per elder, show the plan (level per step) and the first guidance items with
 * their chips, then immediately end both with outcome "abandoned" so nothing is retained and the
 * live scoreboards stay clean for the rest of the demo.
 *
 * Nothing runs on mount: every run spends recall quota and opens two sessions, so the presenter
 * presses "Run compare" (Beat 6 defaults: Day 12, memory ON, video call chinna).
 */
import { Fragment, useCallback, useEffect, useRef, useState } from 'react'
import { api } from '../api'
import type { Guidance, MemoryMode, SessionStartResponse, Slug, TaskId } from '../contracts'
import { ChipRow } from '../dashboard/ChipRow'
import { Icon } from '../dashboard/icons'
import { kcLabel, levelMeta, taskLabel } from '../dashboard/labels'
import { BUTTON_PRIMARY, Badge, ErrorState, FOCUS_RING, Photo, errorMessage } from '../dashboard/shared'
import { DEFAULT_ELDERS, type ElderChoice } from './Toggles'

export interface SplitCompareProps {
  day?: number
  memory?: MemoryMode
  taskId?: TaskId
  contactId?: Slug
  /** exactly two elders, left and right */
  elders?: readonly [ElderChoice, ElderChoice] | readonly ElderChoice[]
  /** start the comparison on mount (default false: the presenter presses "Run compare") */
  autoRun?: boolean
}

/** Per-elder progress of one run: start the session, then end it (abandoned). */
type Stage = 'waiting' | 'starting' | 'ending' | 'done' | 'failed'

const STAGE_TEXT: Record<Stage, string> = {
  waiting: 'waiting',
  starting: 'planning the session…',
  ending: 'closing it (nothing is stored)…',
  done: 'ready',
  failed: 'failed',
}

/** 0..1 for the progress bar: each elder has two requests (start, end). */
export function compareProgress(stages: readonly Stage[]): number {
  if (stages.length === 0) return 0
  const score = (s: Stage) => (s === 'done' || s === 'failed' ? 2 : s === 'ending' ? 1 : 0)
  return stages.reduce((n, s) => n + score(s), 0) / (2 * stages.length)
}

type Side = { kind: 'ok'; res: SessionStartResponse } | { kind: 'error'; message: string }

/** Step ids whose hint level differs between the two plans (highlighted). */
export function differingSteps(a: SessionStartResponse, b: SessionStartResponse): Set<string> {
  const levels = new Map(a.plan.map((p) => [p.step_id, p.hint_level]))
  const out = new Set<string>()
  for (const p of b.plan) if (levels.get(p.step_id) !== p.hint_level) out.add(p.step_id)
  for (const p of a.plan) if (!b.plan.some((q) => q.step_id === p.step_id)) out.add(p.step_id)
  return out
}

export function SplitCompare({
  day = 12,
  memory = 'on',
  taskId = 'video_call',
  contactId = 'chinna',
  elders = DEFAULT_ELDERS,
  autoRun = false,
}: SplitCompareProps) {
  const pair = elders.slice(0, 2)
  const [sides, setSides] = useState<Side[] | null>(null)
  const [running, setRunning] = useState(false)
  const [stages, setStages] = useState<Stage[]>([])
  const runId = useRef(0)
  const pairKey = pair.map((e) => e.id).join(',')

  const run = useCallback(async () => {
    const id = ++runId.current
    const stage = (i: number, st: Stage) => {
      if (id === runId.current) setStages((prev) => prev.map((p, j) => (j === i ? st : p)))
    }
    setRunning(true)
    setSides(null)
    setStages(pair.map(() => 'starting'))
    // Each side: start, then end at once (abandoned), even if this run was superseded, so
    // nothing is retained.
    const results = await Promise.allSettled(
      pair.map(async (e, i) => {
        try {
          const res = await api.sessionStart({ elder_id: e.id, task_id: taskId, contact_id: contactId, memory, day, practice: false })
          stage(i, 'ending')
          await api.sessionEnd({ session_id: res.session_id, outcome: 'abandoned' }).catch(() => null)
          stage(i, 'done')
          return res
        } catch (err) {
          stage(i, 'failed')
          throw err
        }
      }),
    )
    if (id !== runId.current) return
    setSides(
      results.map((r): Side => (r.status === 'fulfilled' ? { kind: 'ok', res: r.value } : { kind: 'error', message: errorMessage(r.reason) })),
    )
    setRunning(false)
    // pairKey stands in for `pair` (a new array each render).
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pairKey, taskId, contactId, memory, day])

  useEffect(() => {
    if (autoRun) void run()
    return () => {
      runId.current++
    }
  }, [autoRun, run])

  const okRes = sides?.flatMap((s) => (s.kind === 'ok' ? [s.res] : [])) ?? []
  const progress = compareProgress(stages)
  const diff = okRes.length === 2 ? differingSteps(okRes[0], okRes[1]) : new Set<string>()

  return (
    <section aria-label="Two elders compared" className="flex flex-col gap-4">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-3xl font-extrabold text-slate-900">
          Same request, different memories
          <span className="ml-3 text-xl font-semibold text-slate-500">
            {taskLabel(taskId)} {contactId} · Day {day} · memory {memory.toUpperCase()}
          </span>
        </h2>
        <button
          type="button"
          className={`${BUTTON_PRIMARY} min-h-16 px-8 text-2xl ${FOCUS_RING}`}
          onClick={() => void run()}
          disabled={running}
          aria-label={sides ? 'Run the comparison again' : 'Run compare'}
        >
          <Icon name={sides ? 'refresh' : 'users'} size={28} /> {running ? 'Comparing…' : sides ? 'Run again' : 'Run compare'}
        </button>
      </header>
      {!running && !sides ? (
        <p className="rounded-2xl bg-sky-50 p-5 text-lg text-slate-700 ring-1 ring-sky-200">
          Press <span className="font-bold">Run compare</span> to plan the same request for {pair.map((e) => e.name).join(' and ')}: two
          real sessions with their own memories, closed at once so nothing is stored.
        </p>
      ) : null}
      {running ? (
        <div role="status" aria-live="polite" className="flex flex-col gap-3 rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
          <div
            className="h-4 w-full overflow-hidden rounded-full bg-slate-200"
            role="progressbar"
            aria-label="Comparison progress"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={Math.round(progress * 100)}
          >
            <div className="h-full rounded-full bg-sky-600 transition-[width] duration-300" style={{ width: `${Math.max(5, progress * 100)}%` }} />
          </div>
          <ul className="flex flex-wrap gap-x-8 gap-y-2 text-lg text-slate-700">
            {pair.map((e, i) => (
              <li key={e.id} className="flex items-center gap-2">
                <Photo src={`/photos/${e.id}.svg`} name={e.name} size={36} />
                <span className="font-semibold">{e.name}:</span> {STAGE_TEXT[stages[i] ?? 'waiting']}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
      {sides ? (
        <div className="grid gap-6 lg:grid-cols-2">
          {pair.map((elder, i) => {
            const side = sides[i]
            return (
              <article key={elder.id} className="flex flex-col gap-4 rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
                <h3 className="flex items-center gap-3 text-2xl font-bold text-slate-900">
                  <Photo src={`/photos/${elder.id}.svg`} name={elder.name} size={56} />
                  {elder.name}
                </h3>
                {!side ? null : side.kind === 'error' ? (
                  <ErrorState message={side.message} />
                ) : (
                  <PlanView res={side.res} differing={diff} />
                )}
              </article>
            )
          })}
        </div>
      ) : null}
      <p className="text-base text-slate-500">Both sessions are ended as "abandoned" right away, so this comparison is never stored in memory.</p>
    </section>
  )
}

function PlanView({ res, differing }: { res: SessionStartResponse; differing: Set<string> }) {
  const items = res.items ?? []
  const trace = res.memory_trace
  return (
    <>
      <div className="flex flex-wrap gap-2">
        <Badge
          tone={trace.source === 'hindsight' ? 'green' : trace.source === 'cache' ? 'amber' : 'slate'}
          title={
            trace.source === 'cache'
              ? 'Hindsight was not reached in time, so her saved snapshot answered. The plan below is still built from her memory.'
              : undefined
          }
        >
          {trace.source === 'cache' ? 'memory from saved snapshot' : `memory: ${trace.source}`}
        </Badge>
        <Badge>Hindsight calls: {trace.hindsight_calls ?? 0}</Badge>
        <Badge>recalled: {trace.recalled?.length ?? 0}</Badge>
      </div>
      <table className="w-full text-left text-lg">
        <caption className="sr-only">Plan: help level per step</caption>
        <thead>
          <tr className="border-b-2 border-slate-200 text-sm uppercase tracking-wide text-slate-500">
            <th scope="col" className="py-1">Step</th>
            <th scope="col" className="py-1">Help</th>
            <th scope="col" className="py-1 text-right">Mastery</th>
          </tr>
        </thead>
        <tbody>
          {res.plan.map((p) => {
            const meta = levelMeta(p.hint_level)
            const changed = differing.has(p.step_id)
            return (
              <Fragment key={p.step_id}>
                <tr className={`${changed ? 'bg-sky-50' : 'border-b border-slate-100'}`}>
                  <th scope="row" className={`py-2 pr-2 ${changed ? 'font-bold' : 'font-normal'}`}>
                    {kcLabel(p.kc)}
                  </th>
                  <td className="py-2 pr-2">
                    <span className={`mr-2 inline-block h-3 w-8 rounded ${meta.fill}`} aria-hidden="true" />
                    <span className="font-bold">{meta.short}</span>
                  </td>
                  <td className="py-2 text-right tabular-nums">{p.effective != null ? `${Math.round(p.effective * 100)}%` : '–'}</td>
                </tr>
                {/* The before/after the judging criteria ask for: on a row where the two elders
                    differ, the record that produced this level, straight from the scoreboard. */}
                {changed ? (
                  <tr className="border-b border-slate-100 bg-sky-50">
                    <td colSpan={3} className="pb-2 pl-1 text-base text-sky-900">
                      {p.why ? `because: ${p.why}` : 'because: no record of this step yet'}
                    </td>
                  </tr>
                ) : null}
              </Fragment>
            )
          })}
        </tbody>
      </table>
      <div>
        <h4 className="mb-2 text-lg font-bold text-slate-700">First guidance</h4>
        {items.length === 0 ? (
          <p className="text-base text-slate-500">No items.</p>
        ) : (
          <ol className="flex flex-col gap-3">
            {items.map((g, i) => (
              <GuidanceRow key={i} g={g} />
            ))}
          </ol>
        )}
      </div>
    </>
  )
}

/** One guidance item in judge words: action, line (or "silent"), level, wait, chips. */
export function GuidanceRow({ g }: { g: Guidance }) {
  const silent = !g.line_id
  return (
    <li className={`flex flex-col gap-2 rounded-xl p-3 ring-1 ${g.action === 'warn' ? 'bg-amber-50 ring-amber-300' : 'bg-slate-50 ring-slate-200'}`}>
      <p className="flex flex-wrap items-center gap-2 text-lg">
        <span className="rounded-lg bg-white px-2 font-bold uppercase text-slate-900 ring-1 ring-slate-300">{g.action}</span>
        <span className="font-mono text-sm text-slate-600">{silent ? 'silent' : g.line_id}</span>
        <span className="text-sm text-slate-600">L{g.hint_level}</span>
        <span className="text-sm text-slate-600">wait {g.wait_ms_before_hint == null ? 'none (help only if asked)' : `${g.wait_ms_before_hint / 1000} s`}</span>
      </p>
      {g.subtitle_en ? <p className="text-lg text-slate-800">“{g.subtitle_en}”</p> : null}
      <ChipRow chips={g.chips} label="Why?" />
    </li>
  )
}

export default SplitCompare
