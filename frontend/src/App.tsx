import { useEffect, useState } from 'react'
import { API_BASE } from './config'
import type { HealthResponse, ServiceState } from './contracts'

/**
 * Developer placeholder (BUILD_GUIDE step 1.1). The simulated phone replaces this in step U1.
 * Shows GET /api/health as one dot per service.
 */

const POLL_MS = 5000
/** Preferred order; any extra keys the backend sends are shown after these. */
const SERVICE_ORDER = ['groq', 'sarvam', 'whisper', 'hindsight', 'telegram']

const DOT_CLASS: Record<ServiceState, string> = {
  ok: 'bg-emerald-500',
  fallback: 'bg-amber-400',
  fake: 'bg-amber-400',
  down: 'bg-red-600',
  off: 'bg-slate-400',
}

type HealthState =
  | { kind: 'loading' }
  | { kind: 'ok'; health: HealthResponse }
  | { kind: 'unreachable'; detail: string }

function sortServices(keys: string[]): string[] {
  const known = SERVICE_ORDER.filter((k) => keys.includes(k))
  const extra = keys.filter((k) => !SERVICE_ORDER.includes(k)).sort()
  return [...known, ...extra]
}

function Dot({ colour, label, title }: { colour: string; label: string; title: string }) {
  return (
    <div className="flex w-20 flex-col items-center gap-2" title={title}>
      <span className={`block h-6 w-6 rounded-full ${colour}`} aria-hidden="true" />
      <span className="font-mono text-sm text-slate-600">{label}</span>
    </div>
  )
}

export default function App() {
  const [state, setState] = useState<HealthState>({ kind: 'loading' })

  useEffect(() => {
    let cancelled = false

    async function load() {
      try {
        const res = await fetch(`${API_BASE}/health`, { headers: { Accept: 'application/json' } })
        if (!res.ok) throw new Error(`HTTP ${res.status}`)
        const health = (await res.json()) as HealthResponse
        if (!cancelled) setState({ kind: 'ok', health })
      } catch (err) {
        if (!cancelled) {
          setState({ kind: 'unreachable', detail: err instanceof Error ? err.message : String(err) })
        }
      }
    }

    void load()
    const timer = window.setInterval(() => void load(), POLL_MS)
    return () => {
      cancelled = true
      window.clearInterval(timer)
    }
  }, [])

  return (
    <main className="mx-auto flex min-h-screen max-w-2xl flex-col gap-8 p-8">
      <header>
        <h1 className="text-2xl font-semibold text-slate-800">Sahay: developer status</h1>
        <p className="text-sm text-slate-500">
          Placeholder page. The simulated phone arrives in step U1. Polling {API_BASE}/health every{' '}
          {POLL_MS / 1000} s.
        </p>
      </header>

      <section className="rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
        {state.kind === 'loading' && <p className="text-slate-500">Checking backend...</p>}

        {state.kind === 'unreachable' && (
          <div className="flex items-center gap-6">
            <Dot colour={DOT_CLASS.down} label="backend" title={`backend unreachable: ${state.detail}`} />
            <p className="text-sm text-slate-600">
              Backend unreachable ({state.detail}). Start it on :8000.
            </p>
          </div>
        )}

        {state.kind === 'ok' && (
          <div className="flex flex-col gap-6">
            <div className="flex flex-wrap gap-4">
              {sortServices(Object.keys(state.health.services)).map((key) => {
                const svc = state.health.services[key]
                const colour = DOT_CLASS[svc.state] ?? DOT_CLASS.off
                const title = [svc.state, svc.rung, svc.detail, svc.latency_ms != null ? `${svc.latency_ms} ms` : null]
                  .filter(Boolean)
                  .join(' | ')
                return <Dot key={key} colour={colour} label={key} title={title} />
              })}
            </div>
            <dl className="grid grid-cols-[max-content_1fr] gap-x-6 gap-y-1 text-sm">
              <dt className="text-slate-500">status</dt>
              <dd className="font-mono">{state.health.status}</dd>
              <dt className="text-slate-500">sim_now</dt>
              <dd className="font-mono">{state.health.sim_now}</dd>
              <dt className="text-slate-500">fake_all</dt>
              <dd className="font-mono">{state.health.fake_all ? 'true' : 'false'}</dd>
              <dt className="text-slate-500">version</dt>
              <dd className="font-mono">{state.health.version}</dd>
            </dl>
          </div>
        )}
      </section>

      <footer className="flex flex-wrap gap-4 text-xs text-slate-500">
        <span>
          <span className="mr-1 inline-block h-2 w-2 rounded-full bg-emerald-500" />ok
        </span>
        <span>
          <span className="mr-1 inline-block h-2 w-2 rounded-full bg-amber-400" />fallback / fake
        </span>
        <span>
          <span className="mr-1 inline-block h-2 w-2 rounded-full bg-red-600" />down
        </span>
        <span>
          <span className="mr-1 inline-block h-2 w-2 rounded-full bg-slate-400" />off
        </span>
      </footer>
    </main>
  )
}
