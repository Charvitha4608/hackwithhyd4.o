/**
 * Judge toggles: Memory ON/OFF, the Day switch, Amma/Nanna, subtitles, small names under icons
 * and "blur all text".
 *
 * Why one request per change: POST /demo/state switches bank ids, SimClock and scoreboard
 * together on the backend (CONTRACTS section 7), so the frontend never holds half a state. The
 * caller owns the request; this component only reports what the judge chose.
 */
import { useEffect, useState, type FormEvent } from 'react'
import type { DemoState, DemoStateRequest, Language, MemoryMode, Slug } from '../contracts'
import { Icon } from '../dashboard/icons'
import { FOCUS_RING, Photo, formatSimDateTime } from '../dashboard/shared'

export const DAY_PRESETS = [1, 12, 21] as const
export const MIN_DAY = 1
export const MAX_DAY = 60

export interface ElderChoice {
  id: Slug
  name: string
}

export const DEFAULT_ELDERS: readonly ElderChoice[] = [
  { id: 'amma', name: 'Amma' },
  { id: 'nanna', name: 'Nanna' },
]

export interface LanguageChoice {
  id: Language
  name: string
  /** false = offered so judges can see the roadmap, but there is no speech pack behind it yet */
  ready: boolean
}

/**
 * The language she speaks into the microphone. Telugu and English are wired end to end; the
 * other three are shown disabled on purpose, so the picker does not promise what it cannot do.
 * English names (not native script) because this is the judge panel, which she never sees.
 */
export const LANGUAGE_CHOICES: readonly LanguageChoice[] = [
  { id: 'te', name: 'Telugu', ready: true },
  { id: 'en', name: 'English', ready: true },
  { id: 'hi', name: 'Hindi', ready: false },
  { id: 'ta', name: 'Tamil', ready: false },
  { id: 'kn', name: 'Kannada', ready: false },
]

export interface TogglesProps {
  value: DemoState | null
  onChange: (req: DemoStateRequest) => void
  subtitles: boolean
  blur: boolean
  onToggleSubtitles: () => void
  onToggleBlur: () => void
  /** the language she speaks; frontend-only, so it never waits on /demo/state */
  language: Language
  onLanguage: (language: Language) => void
  /** small names under the phone's icons and the dock, in her language (src/i18n.tsx) */
  smallNames?: boolean
  onToggleSmallNames?: () => void
  /** disable the controls while a /demo/state request is in flight */
  busy?: boolean
  elders?: readonly ElderChoice[]
}

/** Clamp a typed day into the supported range; null when it is not a number. */
export function parseDay(raw: string): number | null {
  const n = Number.parseInt(raw, 10)
  if (!Number.isFinite(n)) return null
  return Math.max(MIN_DAY, Math.min(MAX_DAY, n))
}

const segment = (active: boolean) =>
  `inline-flex min-h-12 min-w-12 items-center justify-center gap-2 px-4 text-lg font-bold transition-colors disabled:opacity-50 ${FOCUS_RING} ${
    active ? 'bg-sky-700 text-white' : 'bg-white text-slate-700 hover:bg-slate-100'
  }`

export function Toggles({
  value,
  onChange,
  subtitles,
  blur,
  onToggleSubtitles,
  onToggleBlur,
  language,
  onLanguage,
  smallNames,
  onToggleSmallNames,
  busy = false,
  elders = DEFAULT_ELDERS,
}: TogglesProps) {
  const [dayText, setDayText] = useState(value ? String(value.day) : '')
  useEffect(() => {
    if (value) setDayText(String(value.day))
  }, [value?.day]) // eslint-disable-line react-hooks/exhaustive-deps

  const disabled = busy || value === null

  function submitDay(e: FormEvent) {
    e.preventDefault()
    const day = parseDay(dayText)
    if (day !== null && day !== value?.day) onChange({ day })
  }

  function setMemory(memory: MemoryMode) {
    if (memory !== value?.memory) onChange({ memory })
  }

  return (
    <div className="flex flex-wrap items-center gap-4 rounded-2xl bg-white p-4 shadow-sm ring-1 ring-slate-200" aria-label="Judge controls" role="group">
      {/* Elder */}
      <div className="flex gap-2" role="radiogroup" aria-label="Elder">
        {elders.map((e) => {
          const active = value?.elder_id === e.id
          return (
            <button
              key={e.id}
              type="button"
              role="radio"
              aria-checked={active}
              aria-label={`Show ${e.name}`}
              disabled={disabled}
              onClick={() => !active && onChange({ elder_id: e.id })}
              className={`inline-flex min-h-14 items-center gap-2 rounded-full py-1 pl-1 pr-4 text-lg font-bold transition-colors disabled:opacity-50 ${FOCUS_RING} ${
                active ? 'bg-sky-700 text-white' : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
              }`}
            >
              <Photo src={`/photos/${e.id}.svg`} name={e.name} size={48} />
              {e.name}
            </button>
          )
        })}
      </div>

      {/* Memory */}
      <div className="flex overflow-hidden rounded-xl ring-2 ring-slate-300" role="radiogroup" aria-label="Memory">
        <button type="button" role="radio" aria-checked={value?.memory === 'on'} disabled={disabled} onClick={() => setMemory('on')} className={segment(value?.memory === 'on')}>
          <Icon name="book" size={20} /> Memory ON
        </button>
        <button type="button" role="radio" aria-checked={value?.memory === 'off'} disabled={disabled} onClick={() => setMemory('off')} className={segment(value?.memory === 'off')}>
          <Icon name="eye-off" size={20} /> OFF
        </button>
      </div>

      {/* Day */}
      <div className="flex items-center gap-2">
        <div className="flex overflow-hidden rounded-xl ring-2 ring-slate-300" role="radiogroup" aria-label="Simulated day">
          {DAY_PRESETS.map((d) => (
            <button
              key={d}
              type="button"
              role="radio"
              aria-checked={value?.day === d}
              disabled={disabled}
              onClick={() => value?.day !== d && onChange({ day: d })}
              className={segment(value?.day === d)}
            >
              Day {d}
            </button>
          ))}
        </div>
        <form onSubmit={submitDay} className="flex items-center gap-1">
          <label htmlFor="judge-day" className="sr-only">
            Any day from {MIN_DAY} to {MAX_DAY}
          </label>
          <input
            id="judge-day"
            type="number"
            inputMode="numeric"
            min={MIN_DAY}
            max={MAX_DAY}
            value={dayText}
            disabled={disabled}
            onChange={(e) => setDayText(e.target.value)}
            className={`h-12 w-20 rounded-xl border-2 border-slate-300 px-2 text-center text-lg font-bold ${FOCUS_RING}`}
          />
          <button type="submit" disabled={disabled} aria-label="Go to this day" className={`${segment(false)} rounded-xl ring-2 ring-slate-300`}>
            Go
          </button>
        </form>
      </div>

      {/* The language she speaks (Telugu and English only; the rest show the roadmap) */}
      <div className="flex overflow-hidden rounded-xl ring-2 ring-slate-300" role="radiogroup" aria-label="Language she speaks">
        {LANGUAGE_CHOICES.map((l) => {
          const active = language === l.id
          return (
            <button
              key={l.id}
              type="button"
              role="radio"
              aria-checked={active}
              disabled={!l.ready}
              title={l.ready ? `She speaks ${l.name}` : `${l.name}: no speech pack yet`}
              onClick={() => !active && onLanguage(l.id)}
              className={segment(active)}
            >
              {l.name}
            </button>
          )
        })}
      </div>

      {/* Display toggles */}
      <div className="flex flex-wrap gap-2">
        {onToggleSmallNames ? (
          <button type="button" aria-pressed={!!smallNames} onClick={onToggleSmallNames} className={`${segment(!!smallNames)} rounded-xl ring-2 ring-slate-300`}>
            <Icon name="tag" size={20} /> Small names
          </button>
        ) : null}
        <button type="button" aria-pressed={subtitles} onClick={onToggleSubtitles} className={`${segment(subtitles)} rounded-xl ring-2 ring-slate-300`}>
          <Icon name="speech" size={20} /> Subtitles
        </button>
        <button type="button" aria-pressed={blur} onClick={onToggleBlur} className={`${segment(blur)} rounded-xl ring-2 ring-slate-300`}>
          <Icon name="eye-off" size={20} /> Blur all text
        </button>
      </div>

      {value ? (
        <p className="ml-auto text-base text-slate-600">
          {formatSimDateTime(value.sim_now)}
          {value.demo_bank_id ? <span className="ml-2 font-mono text-sm">{value.demo_bank_id}</span> : null}
        </p>
      ) : (
        <p className="ml-auto text-base text-slate-500">Loading demo state…</p>
      )}
    </div>
  )
}

export default Toggles
