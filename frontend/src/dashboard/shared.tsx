/**
 * Shared building blocks for the family dashboard and judge tools: a fetch hook, cards,
 * loading / error / empty states, simulated-date formatting and a photo with a fallback.
 *
 * Why here: every tab fetches one route through `api` and must look the same while loading,
 * failing or empty (projected on a big screen, a blank panel reads as "broken").
 */
import { useCallback, useEffect, useRef, useState, type DependencyList, type ReactNode } from 'react'
import { ApiError } from '../api'
import { Icon, type IconName } from './icons'

// ---------------------------------------------------------------------------
// Data fetching
// ---------------------------------------------------------------------------

export interface ApiData<T> {
  data: T | null
  error: string | null
  loading: boolean
  /** fetch again (e.g. after a "Forget this" or a consent change) */
  reload: () => void
}

/**
 * Run `load` on mount and whenever `deps` change; drop answers from superseded requests.
 * Why not a global store: these pages are self-contained (no zustand imports) so a later phase
 * can mount them anywhere.
 */
export function useApiData<T>(load: () => Promise<T>, deps: DependencyList): ApiData<T> {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [tick, setTick] = useState(0)
  const latest = useRef(0)
  const loadRef = useRef(load)
  loadRef.current = load

  useEffect(() => {
    const id = ++latest.current
    setLoading(true)
    setError(null)
    loadRef
      .current()
      .then((value) => {
        if (id !== latest.current) return
        setData(value)
        setLoading(false)
      })
      .catch((err: unknown) => {
        if (id !== latest.current) return
        setError(errorMessage(err))
        setLoading(false)
      })
    // `deps` is the caller's dependency list by design (same contract as useEffect).
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick])

  const reload = useCallback(() => setTick((t) => t + 1), [])
  return { data, error, loading, reload }
}

/** A short, human message for a failed call (FastAPI's `detail` when there is one). */
export function errorMessage(err: unknown): string {
  if (err instanceof ApiError) {
    if (typeof err.detail === 'string') return `${err.message}: ${err.detail}`
    if (err.status === 404) return `${err.message}: not built yet on the backend`
    return err.message
  }
  if (err instanceof Error) return err.message
  return String(err)
}

// ---------------------------------------------------------------------------
// Simulated dates (CONTRACTS section 12: SimClock, 18:00 IST)
// ---------------------------------------------------------------------------

const IST = 'Asia/Kolkata'
const SHORT_PARTS = new Intl.DateTimeFormat('en-GB', { timeZone: IST, weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' })
const LONG_PARTS = new Intl.DateTimeFormat('en-GB', { timeZone: IST, weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })
const TIME_FMT = new Intl.DateTimeFormat('en-GB', { timeZone: IST, hour: '2-digit', minute: '2-digit', hour12: false })

/** "Sun, 6 Dec 2026": assembled from parts so every browser/locale gives the same punctuation. */
function formatParts(fmt: Intl.DateTimeFormat, d: Date): string {
  const part = (type: Intl.DateTimeFormatPartTypes) => fmt.formatToParts(d).find((p) => p.type === type)?.value ?? ''
  return `${part('weekday')}, ${part('day')} ${part('month')} ${part('year')}`
}

/** Parse an ISO date ("2026-12-06") or date-time; a bare date is read as noon IST so it never shifts a day. */
function parseSim(iso: string): Date | null {
  const d = /^\d{4}-\d{2}-\d{2}$/.test(iso) ? new Date(`${iso}T12:00:00+05:30`) : new Date(iso)
  return Number.isNaN(d.getTime()) ? null : d
}

/** "Sun, 6 Dec 2026" (simulated, IST). Falls back to the raw string if unparsable. */
export function formatSimDate(iso: string | null | undefined): string {
  if (!iso) return '-'
  const d = parseSim(iso)
  return d ? formatParts(SHORT_PARTS, d) : iso
}

/** "Sunday, 6 December 2026" (simulated, IST). */
export function formatSimDateLong(iso: string | null | undefined): string {
  if (!iso) return '-'
  const d = parseSim(iso)
  return d ? formatParts(LONG_PARTS, d) : iso
}

/** "Sun, 6 Dec 2026, 18:00" (simulated, IST). */
export function formatSimDateTime(iso: string | null | undefined): string {
  if (!iso) return '-'
  const d = parseSim(iso)
  return d ? `${formatParts(SHORT_PARTS, d)}, ${TIME_FMT.format(d)}` : iso
}

// ---------------------------------------------------------------------------
// Layout + states
// ---------------------------------------------------------------------------

/** Focus ring + minimum 48 px target used by every dashboard button (AGENTS.md UX rules). */
export const FOCUS_RING =
  'focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-sky-400 focus-visible:ring-offset-2'

export const BUTTON_BASE = `inline-flex min-h-12 min-w-12 items-center justify-center gap-2 rounded-xl px-4 text-lg font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${FOCUS_RING}`

export const BUTTON_PRIMARY = `${BUTTON_BASE} bg-sky-700 text-white hover:bg-sky-800`
export const BUTTON_SECONDARY = `${BUTTON_BASE} bg-white text-slate-800 ring-2 ring-slate-300 hover:bg-slate-100`

export function Card({
  title,
  icon,
  actions,
  children,
  className = '',
}: {
  title?: ReactNode
  icon?: IconName
  actions?: ReactNode
  children: ReactNode
  className?: string
}) {
  return (
    <section className={`rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200 ${className}`}>
      {(title || actions) && (
        <header className="mb-4 flex flex-wrap items-center justify-between gap-3">
          {title ? (
            <h3 className="flex items-center gap-3 text-2xl font-bold text-slate-900">
              {icon ? <Icon name={icon} size={28} className="text-sky-700" /> : null}
              {title}
            </h3>
          ) : (
            <span />
          )}
          {actions}
        </header>
      )}
      {children}
    </section>
  )
}

export function LoadingState({ label = 'Loading…' }: { label?: string }) {
  return (
    <p role="status" aria-live="polite" className="animate-pulse py-6 text-xl text-slate-500">
      {label}
    </p>
  )
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex flex-wrap items-center gap-4 rounded-xl bg-amber-50 p-4 text-lg text-amber-900 ring-1 ring-amber-300">
      <span>Could not load this: {message}</span>
      {onRetry ? (
        <button type="button" className={BUTTON_SECONDARY} onClick={onRetry} aria-label="Try loading again">
          <Icon name="refresh" /> Try again
        </button>
      ) : null}
    </div>
  )
}

export function EmptyState({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="rounded-xl border-2 border-dashed border-slate-300 p-8 text-center">
      <p className="text-2xl font-semibold text-slate-700">{title}</p>
      {children ? <div className="mt-2 text-lg text-slate-500">{children}</div> : null}
    </div>
  )
}

/** Render the standard loading / error wrapper around an `ApiData` result. */
export function ApiView<T>({
  state,
  loadingLabel,
  children,
}: {
  state: ApiData<T>
  loadingLabel?: string
  children: (data: T) => ReactNode
}) {
  if (state.error) return <ErrorState message={state.error} onRetry={state.reload} />
  if (state.data === null) return <LoadingState label={loadingLabel} />
  return <>{children(state.data)}</>
}

/**
 * A person's round photo with an initial as fallback.
 * Why the fallback: `/photos/*.svg` are added by humans (consenting team members or personas);
 * until then the page must still read well.
 */
export function Photo({ src, name, size = 64 }: { src?: string | null; name: string; size?: number }) {
  const [failed, setFailed] = useState(false)
  const initial = name.trim().charAt(0).toUpperCase() || '?'
  const style = { width: size, height: size }
  if (!src || failed) {
    return (
      <span
        style={{ ...style, fontSize: size * 0.45 }}
        className="inline-flex shrink-0 items-center justify-center rounded-full bg-sky-100 font-bold text-sky-800 ring-2 ring-white"
        aria-hidden="true"
      >
        {initial}
      </span>
    )
  }
  return (
    <img
      src={src}
      alt=""
      style={style}
      className="shrink-0 rounded-full bg-slate-100 object-cover ring-2 ring-white"
      onError={() => setFailed(true)}
    />
  )
}

/** Small pill used for badges ("simulated", "memory offline", "has clip"). */
export function Badge({
  tone = 'slate',
  children,
  title,
}: {
  tone?: 'slate' | 'sky' | 'green' | 'amber' | 'red' | 'violet'
  children: ReactNode
  title?: string
}) {
  const tones: Record<string, string> = {
    slate: 'bg-slate-100 text-slate-700 ring-slate-300',
    sky: 'bg-sky-50 text-sky-800 ring-sky-300',
    green: 'bg-emerald-50 text-emerald-800 ring-emerald-300',
    amber: 'bg-amber-50 text-amber-900 ring-amber-300',
    red: 'bg-red-50 text-red-800 ring-red-300',
    violet: 'bg-violet-50 text-violet-800 ring-violet-300',
  }
  return (
    <span title={title} className={`inline-flex items-center gap-1 rounded-full px-3 py-1 text-sm font-semibold ring-1 ${tones[tone]}`}>
      {children}
    </span>
  )
}
