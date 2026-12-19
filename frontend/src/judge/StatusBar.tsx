/**
 * Status bar: one dot per external service, polled from GET /api/health every 5 s.
 *
 * Why it is on stage: every fallback ladder is visible here, so when the understanding model
 * rate-limits or memory is slow the presenter can point at an amber dot instead of apologising.
 * Services are shown by what they do (Understanding, Speech, ...), never by vendor or model name.
 * Colours: green ok · amber fallback/fake · dark slate with a cross = down / unreachable · light
 * grey off (no key). No red: red is reserved for the scam STOP (AGENTS 7 UX).
 *
 * The "memory offline" badge is NOT derived from /health (fake mode is not offline): the caller
 * passes `memoryOffline`, computed from the last guidance's memory_trace.source === "cache" (or
 * DemoState.source before any guidance), see session/match.ts memoryOffline().
 */
import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import type { HealthResponse, ServiceState, ServiceStatus } from '../contracts'
import { Badge, errorMessage, formatSimDateTime } from '../dashboard/shared'
import { CrossIcon } from '../icons'

export const HEALTH_POLL_MS = 5000
export const SERVICE_ORDER = ['groq', 'sarvam', 'whisper', 'hindsight', 'telegram'] as const

const DOT: Record<ServiceState, string> = {
  ok: 'bg-emerald-500',
  fallback: 'bg-amber-400',
  fake: 'bg-amber-400',
  down: 'bg-slate-700',
  off: 'bg-slate-300',
}

/** One service dot; "down" also carries a cross, so it never relies on colour alone. */
function Dot({ state }: { state: ServiceState }) {
  const down = state === 'down'
  return (
    <span className={`flex h-4 w-4 items-center justify-center rounded-full text-white ${DOT[state] ?? DOT.off}`} aria-hidden="true">
      {down ? <CrossIcon size={11} strokeWidth={3.5} /> : null}
    </span>
  )
}

/** What each service does, shown in place of its key. Hindsight keeps its name: it is the
 * hackathon's required memory layer and judges look for it. */
export const SERVICE_NAMES: Record<string, string> = {
  groq: 'Understanding',
  sarvam: 'Speech',
  whisper: 'Backup speech',
  hindsight: 'Memory (Hindsight)',
  telegram: 'Family alerts',
}

/** A service's on-screen name. */
export function serviceName(key: string): string {
  return SERVICE_NAMES[key] ?? key
}

/** Rung text without model ids: "model 1" style names stay, anything with a slash is hidden. */
export function publicRung(rung: string | null | undefined): string | null {
  if (!rung) return null
  if (rung.includes('/') || /gpt|llama|qwen|whisper|saaras|bulbul/i.test(rung)) return 'model'
  return rung
}

/** Known services first, extras alphabetically (the backend may add more). */
export function sortServices(keys: string[]): string[] {
  const known = SERVICE_ORDER.filter((k) => keys.includes(k)) as string[]
  const extra = keys.filter((k) => !(SERVICE_ORDER as readonly string[]).includes(k)).sort()
  return [...known, ...extra]
}

/** Tooltip text: "fallback · rung keyword · 120 ms · detail". */
export function describeService(name: string, s: ServiceStatus): string {
  return [
    serviceName(name),
    s.state,
    publicRung(s.rung) ? `rung: ${publicRung(s.rung)}` : null,
    s.latency_ms != null ? `${s.latency_ms} ms` : null,
    s.detail,
  ]
    .filter(Boolean)
    .join(' · ')
}

export interface StatusBarProps {
  pollMs?: number
  /** receives every fresh /health (e.g. to read runtime feature flags without a second poll) */
  onHealth?: (health: HealthResponse) => void
  /** show the "memory offline" badge: the cached scoreboard answered instead of Hindsight */
  memoryOffline?: boolean
}

export function StatusBar({ pollMs = HEALTH_POLL_MS, onHealth, memoryOffline = false }: StatusBarProps) {
  const [health, setHealth] = useState<HealthResponse | null>(null)
  const [error, setError] = useState<string | null>(null)
  const onHealthRef = useRef(onHealth)
  onHealthRef.current = onHealth

  useEffect(() => {
    let cancelled = false
    async function load() {
      try {
        const h = await api.health()
        if (cancelled) return
        setHealth(h)
        setError(null)
        onHealthRef.current?.(h)
      } catch (err) {
        if (!cancelled) setError(errorMessage(err))
      }
    }
    void load()
    const timer = window.setInterval(() => void load(), pollMs)
    return () => {
      cancelled = true
      window.clearInterval(timer)
    }
  }, [pollMs])

  return (
    <div role="status" aria-label="Service status" className="flex flex-wrap items-center gap-x-5 gap-y-2 rounded-2xl bg-white px-4 py-2 shadow-sm ring-1 ring-slate-200">
      {error ? (
        <span className="flex items-center gap-2 text-base font-semibold text-slate-800" title={error}>
          <Dot state="down" /> backend unreachable
        </span>
      ) : null}
      {health
        ? sortServices(Object.keys(health.services)).map((key) => {
            const s = health.services[key]
            const text = describeService(key, s)
            return (
              <span key={key} className="flex items-center gap-2 text-base text-slate-700" title={text} aria-label={text} tabIndex={0}>
                <Dot state={s.state} />
                <span className="font-semibold">{serviceName(key)}</span>
                {publicRung(s.rung) && s.state !== 'ok' ? <span className="text-sm text-slate-500">{publicRung(s.rung)}</span> : null}
              </span>
            )
          })
        : !error
          ? <span className="text-base text-slate-500">Checking services…</span>
          : null}
      {/* Honest but not alarming: Hindsight really was not reached, and the saved scoreboard that
          answered is the same one the Notebook is built from, so guidance is still memory-driven.
          "memory offline" on its own read as "the memory feature is broken". */}
      {memoryOffline ? (
        <Badge tone="amber" title="Hindsight was not reached in time, so her saved snapshot (the cached skill scoreboard behind the Notebook) answered. Guidance still uses her memory.">
          memory from saved snapshot
        </Badge>
      ) : null}
      {health?.fake_all ? <Badge tone="amber" title="Offline mode: every outside service uses its stand-in">offline mode</Badge> : null}
      {health ? (
        <span className="ml-auto text-base text-slate-600">
          sim: <span className="font-semibold text-slate-800">{formatSimDateTime(health.sim_now)}</span>
        </span>
      ) : null}
    </div>
  )
}

export default StatusBar
