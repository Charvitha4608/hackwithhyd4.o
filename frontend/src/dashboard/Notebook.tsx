/**
 * Sahay's Notebook (feature #1, Beat 4): the four Hindsight mental models with a Day slider.
 *
 * Why it matters: moving the slider from Day 1 to Day 12 shows the agent's beliefs rewriting
 * themselves. New beliefs are highlighted green, dropped beliefs are struck through in grey
 * (never red: red is reserved for STOP). Snapshots come from data/notebook/<elder>/day_<n>.json
 * because Hindsight's own history carries wall-clock dates, not simulated days.
 */
import { useEffect, useMemo, useRef, useState } from 'react'
import { api } from '../api'
import type { NotebookDay, NotebookResponse, Slug } from '../contracts'
import { Icon } from './icons'
import {
  diffBeliefs,
  findServerDiff,
  isTemplateSnapshot,
  sortNotebook,
  splitBeliefs,
  type BeliefLine,
} from './notebookDiff'
import { ApiView, BUTTON_SECONDARY, EmptyState, FOCUS_RING, formatSimDate, useApiData } from './shared'

const PLAY_STEP_MS = 1600

export interface NotebookProps {
  elderId: Slug
  /** start the slider on this day (nearest available day <= it); default: the first day */
  initialDay?: number
}

export function Notebook({ elderId, initialDay }: NotebookProps) {
  const state = useApiData(() => api.notebook(elderId), [elderId])
  return (
    <ApiView state={state} loadingLabel="Opening Sahay's Notebook…">
      {(nb) => <NotebookView notebook={nb} initialDay={initialDay} />}
    </ApiView>
  )
}

function startIndex(days: NotebookDay[], initialDay?: number): number {
  if (initialDay == null) return 0
  let idx = 0
  days.forEach((d, i) => {
    if (d.day <= initialDay) idx = i
  })
  return idx
}

/** Pure view over a NotebookResponse (also usable with fixture data). */
export function NotebookView({ notebook, initialDay }: { notebook: NotebookResponse; initialDay?: number }) {
  const days = useMemo(() => sortNotebook(notebook), [notebook])
  const [index, setIndex] = useState(() => startIndex(days, initialDay))
  const [playing, setPlaying] = useState(false)
  const timer = useRef<number | null>(null)

  // Keep the index valid if the data changes underneath us.
  useEffect(() => {
    setIndex((i) => Math.min(i, Math.max(0, days.length - 1)))
  }, [days.length])

  // "Play" walks the slider day by day so the presenter does not have to drag on stage.
  useEffect(() => {
    if (!playing) return
    timer.current = window.setInterval(() => {
      setIndex((i) => {
        if (i >= days.length - 1) {
          setPlaying(false)
          return i
        }
        return i + 1
      })
    }, PLAY_STEP_MS)
    return () => {
      if (timer.current !== null) window.clearInterval(timer.current)
    }
  }, [playing, days.length])

  if (days.length === 0) {
    return (
      <EmptyState title="The Notebook is empty">
        No snapshots yet. Run <code className="font-mono">replay_simulator.py --dry-run</code> (template snapshots) or{' '}
        <code className="font-mono">--build-banks</code> (real Hindsight mental models).
      </EmptyState>
    )
  }

  const current = days[index]
  const previous = index > 0 ? days[index - 1] : null
  const template = current.models.some((m) => isTemplateSnapshot(m.based_on))
  const first = days[0]
  const last = days[days.length - 1]

  return (
    <div className="flex flex-col gap-6">
      <div className="rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="text-sm font-bold uppercase tracking-wide text-slate-500">Simulated day</p>
            <p className="text-4xl font-extrabold text-slate-900" aria-live="polite">
              Day {current.day}
              <span className="ml-3 text-2xl font-semibold text-slate-500">{formatSimDate(current.sim_date)}</span>
            </p>
            <p className="mt-1 text-lg text-slate-600">
              {previous ? `Changes since Day ${previous.day}` : 'The first snapshot: nothing to compare with yet'}
            </p>
          </div>
          <button
            type="button"
            className={BUTTON_SECONDARY}
            onClick={() => {
              if (!playing && index >= days.length - 1) setIndex(0)
              setPlaying((p) => !p)
            }}
            disabled={days.length < 2}
            aria-label={playing ? 'Pause the day-by-day playback' : `Play the Notebook from Day ${first.day} to Day ${last.day}`}
          >
            <Icon name={playing ? 'pause' : 'play'} />
            {playing ? 'Pause' : `Play Day ${first.day} → Day ${last.day}`}
          </button>
        </div>

        <label htmlFor="notebook-day" className="sr-only">
          Choose the simulated day
        </label>
        <input
          id="notebook-day"
          type="range"
          min={0}
          max={days.length - 1}
          step={1}
          value={index}
          onChange={(e) => {
            setPlaying(false)
            setIndex(Number(e.target.value))
          }}
          aria-valuetext={`Day ${current.day}`}
          className={`mt-6 h-12 w-full cursor-pointer accent-sky-700 ${FOCUS_RING}`}
          disabled={days.length < 2}
        />
        <div className="mt-1 flex justify-between text-base font-semibold text-slate-600" aria-hidden="true">
          {days.map((d, i) => (
            <button
              key={d.day}
              type="button"
              tabIndex={-1}
              onClick={() => {
                setPlaying(false)
                setIndex(i)
              }}
              className={`min-h-12 min-w-8 rounded px-1 ${i === index ? 'text-sky-800 underline decoration-4 underline-offset-4' : ''}`}
            >
              {days.length <= 8 ? `Day ${d.day}` : d.day}
            </button>
          ))}
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-4 text-base text-slate-700">
          <span className="inline-flex items-center gap-2">
            <span className="inline-block h-4 w-8 rounded bg-emerald-100 ring-1 ring-emerald-400" aria-hidden="true" /> new belief
          </span>
          <span className="inline-flex items-center gap-2">
            <span className="text-slate-400 line-through">dropped belief</span>
          </span>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        {current.models.map((model) => {
          const prevModel = previous?.models.find((m) => m.name === model.name) ?? null
          const server = previous ? findServerDiff(notebook.diffs, model.name, previous.day, current.day) : null
          const lines = diffBeliefs(
            previous ? splitBeliefs(prevModel?.content) : null,
            splitBeliefs(model.content),
            server,
          )
          return (
            <ModelCard
              key={model.name}
              title={model.title_en}
              lines={lines}
              basedOn={model.based_on ?? []}
            />
          )
        })}
      </div>

      <p className="text-center text-lg text-slate-600">
        {template
          ? 'Template snapshot (Hindsight banks not built yet)'
          : 'Written by Hindsight mental models · snapshot per simulated day'}
      </p>
    </div>
  )
}

function ModelCard({ title, lines, basedOn }: { title: string; lines: BeliefLine[]; basedOn: string[] }) {
  const added = lines.filter((l) => l.kind === 'added').length
  const removed = lines.filter((l) => l.kind === 'removed').length
  return (
    <article className="flex flex-col rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
      <header className="mb-4 flex items-start justify-between gap-3">
        <h3 className="flex items-center gap-3 text-2xl font-bold text-slate-900">
          <Icon name="book" size={28} className="text-sky-700" />
          {title}
        </h3>
        {added + removed > 0 ? (
          <span className="shrink-0 rounded-full bg-emerald-50 px-3 py-1 text-sm font-bold text-emerald-800 ring-1 ring-emerald-300">
            {added > 0 ? `+${added}` : ''}
            {added > 0 && removed > 0 ? ' / ' : ''}
            {removed > 0 ? `−${removed}` : ''}
          </span>
        ) : null}
      </header>
      {lines.length === 0 ? (
        <p className="text-xl text-slate-500">Nothing written yet.</p>
      ) : (
        <ul className="flex flex-col gap-2">
          {lines.map((line, i) => (
            <li
              key={`${line.kind}-${i}-${line.text}`}
              className={
                line.kind === 'added'
                  ? 'rounded-lg bg-emerald-100 px-3 py-2 text-xl font-medium text-emerald-950 ring-1 ring-emerald-300 transition-colors'
                  : line.kind === 'removed'
                    ? 'px-3 py-1 text-xl text-slate-400 line-through'
                    : 'px-3 py-1 text-xl text-slate-800'
              }
            >
              {line.kind === 'added' ? <span className="sr-only">New: </span> : null}
              {line.kind === 'removed' ? <span className="sr-only">No longer believed: </span> : null}
              {line.text}
            </li>
          ))}
        </ul>
      )}
      {basedOn.length > 0 ? (
        <p className="mt-auto pt-4 text-sm text-slate-500">Based on: {basedOn.join(' · ')}</p>
      ) : null}
    </article>
  )
}

export default Notebook
