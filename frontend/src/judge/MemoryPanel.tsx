/**
 * Judge Memory panel: what Hindsight recalled at task start and what will be retained.
 *
 * Contract (CONTRACTS section 6): `recalled` is filled only on session/start and /safety/check,
 * so the caller passes `lastRecalled` (the last non-empty list); `retained` is the whole queue so
 * far, so this panel REPLACES its list with `trace.retained` every time. `source: cache` means
 * Hindsight was unreachable and the cached scoreboard was used ("memory offline" badge).
 *
 * Memory OFF (the trace says so, or the demo toggle is OFF): the panel says plainly that nothing
 * is read from or written to Hindsight, and shows no recalled lines at all (never the previous
 * run's list).
 */
import type { MemoryMode, MemoryTrace, RecalledItem } from '../contracts'
import { Icon } from '../dashboard/icons'
import { Badge, formatSimDate } from '../dashboard/shared'

export type VoiceSource = 'clip' | 'sahay' | null

export interface MemoryPanelProps {
  trace: MemoryTrace | null
  /** last non-empty recalled list (kept by the caller across events) */
  lastRecalled: RecalledItem[]
  /** the demo's memory switch (DemoState.memory); "off" empties the panel even before a session */
  memory?: MemoryMode | null
  /** whose voice is playing now: the grandchild's clip or Sahay's pre-rendered line */
  voice?: VoiceSource
  /** grandchild's name for the voice indicator (default "Arjun") */
  clipVoiceName?: string
}

/** Short bank label: "sahay-amma-day12" -> "amma · day12". */
export function bankLabel(bankId: string): string {
  return bankId.replace(/^sahay-/, '').replace(/-/g, ' · ')
}

function SourceBadge({ trace, off }: { trace: MemoryTrace | null; off: boolean }) {
  if (off) {
    return (
      <Badge tone="slate" title="Memory OFF: no Hindsight calls at all">
        <Icon name="eye-off" size={16} /> memory OFF
      </Badge>
    )
  }
  if (!trace) return <Badge>no session yet</Badge>
  if (trace.source === 'cache') {
    return (
      <Badge tone="amber" title="Hindsight was not reached in time, so her saved snapshot (the cached skill scoreboard behind the Notebook) answered. Guidance still uses her memory.">
        <Icon name="clock" size={16} /> memory from saved snapshot
      </Badge>
    )
  }
  return (
    <Badge tone="green" title="Live Hindsight memory">
      <Icon name="check" size={16} /> Hindsight
    </Badge>
  )
}

/** Is memory OFF for the panel? The trace wins; before any trace, the demo switch. */
export function memoryIsOff(trace: Pick<MemoryTrace, 'mode' | 'source'> | null | undefined, memory?: MemoryMode | null): boolean {
  if (trace) return trace.mode === 'off' || trace.source === 'off'
  return memory === 'off'
}

function MemoryOffNotice() {
  return (
    <div role="status" className="flex items-start gap-3 rounded-xl bg-slate-100 p-4 ring-1 ring-slate-300">
      <Icon name="eye-off" size={32} className="mt-0.5 shrink-0 text-slate-600" />
      <p className="text-lg text-slate-800">
        <span className="font-bold">Memory is OFF.</span> Sahay reads nothing from Hindsight and writes nothing to it: no
        recall, no retain, 0 calls. Every step gets full generic guidance, and only safety-rule chips can appear.
      </p>
    </div>
  )
}

export function MemoryPanel({ trace, lastRecalled, memory = null, voice = null, clipVoiceName = 'Arjun' }: MemoryPanelProps) {
  // Either says OFF: the switch is OFF now (a stale ON trace must not show), or the trace was OFF.
  const off = memoryIsOff(trace, memory) || memory === 'off'
  // With memory OFF nothing was read: never fall back to an earlier run's recalled list.
  const recalled = off ? [] : trace?.recalled && trace.recalled.length > 0 ? trace.recalled : lastRecalled
  const retained = off ? [] : (trace?.retained ?? [])

  return (
    <aside aria-label="Memory panel" className="flex flex-col gap-4 rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
      <header className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="flex items-center gap-2 text-2xl font-bold text-slate-900">
          <Icon name="book" size={26} className="text-sky-700" /> Memory
        </h2>
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone={off ? 'slate' : 'sky'}>mode {off ? 'OFF' : trace ? trace.mode.toUpperCase() : (memory?.toUpperCase() ?? '–')}</Badge>
          <SourceBadge trace={trace} off={off} />
        </div>
      </header>

      <div className="flex flex-wrap items-center gap-4">
        <div className="rounded-xl bg-slate-50 px-4 py-2 ring-1 ring-slate-200" aria-live="polite">
          <span className="block text-sm font-bold uppercase tracking-wide text-slate-500">Hindsight calls</span>
          <span className="text-3xl font-extrabold tabular-nums text-slate-900">{off ? 0 : (trace?.hindsight_calls ?? 0)}</span>
        </div>
        <div className="rounded-xl bg-slate-50 px-4 py-2 ring-1 ring-slate-200">
          <span className="block text-sm font-bold uppercase tracking-wide text-slate-500">Voice now</span>
          {voice === 'clip' ? (
            <span className="flex items-center gap-2 text-xl font-bold text-violet-800">
              <Icon name="user" size={22} /> {clipVoiceName}'s voice
            </span>
          ) : voice === 'sahay' ? (
            <span className="flex items-center gap-2 text-xl font-bold text-sky-800">
              <Icon name="speech" size={22} /> Sahay's voice
            </span>
          ) : (
            <span className="text-xl text-slate-400">silent</span>
          )}
        </div>
      </div>

      {off ? <MemoryOffNotice /> : null}

      <section aria-label="Recalled">
        <h3 className="mb-2 text-lg font-bold text-slate-700">Recalled at task start ({recalled.length})</h3>
        {recalled.length === 0 ? (
          <p className="text-base text-slate-500">{off ? 'Nothing: memory is OFF.' : 'Nothing recalled yet.'}</p>
        ) : (
          <ul className="flex max-h-72 flex-col gap-2 overflow-y-auto pr-1">
            {recalled.map((r) => (
              <li key={`${r.bank_id}-${r.id}`} className="rounded-xl bg-sky-50 p-3 ring-1 ring-sky-200">
                <p className="text-base text-slate-900">{r.text}</p>
                <p className="mt-1 flex flex-wrap gap-x-3 text-sm text-slate-600">
                  <span className="font-mono">{bankLabel(r.bank_id)}</span>
                  <span>{r.type}</span>
                  {r.proof_count != null ? <span className="font-bold">seen {r.proof_count}×</span> : null}
                  {r.occurred_at ? <span>{formatSimDate(r.occurred_at)}</span> : null}
                </p>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section aria-label="Will be retained">
        <h3 className="mb-2 text-lg font-bold text-slate-700">Will retain at session end ({retained.length})</h3>
        {retained.length === 0 ? (
          <p className="text-base text-slate-500">{off ? 'Nothing: memory is OFF.' : 'Nothing yet.'}</p>
        ) : (
          <ol className="flex max-h-72 list-decimal flex-col gap-2 overflow-y-auto pl-6 pr-1" aria-live="polite">
            {retained.map((line, i) => (
              <li key={`${i}-${line}`} className="text-base text-slate-800">
                {line}
              </li>
            ))}
          </ol>
        )}
      </section>
    </aside>
  )
}

export default MemoryPanel
