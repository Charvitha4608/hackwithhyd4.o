/**
 * "What Sahay remembers about me": people, slips, skills, consent and live sessions.
 *
 * Why it exists: memory you cannot see or undo is creepy. This page shows what is kept, lets the
 * family (with her) switch family alerts on/off (consent), and lets them forget one live session.
 * Forget only ever touches the live/scratch bank; demo banks are read-only (invariant 7), so the
 * button is shown only for sessions the backend marks `forgettable`.
 */
import { useState } from 'react'
import { api } from '../api'
import type { MemorySummaryResponse, RememberedSession, Slug } from '../contracts'
import { Icon } from './icons'
import { taskLabel } from './labels'
import { SkillBars, SlipList } from './Skills'
import {
  ApiView,
  BUTTON_BASE,
  BUTTON_SECONDARY,
  Card,
  EmptyState,
  Photo,
  errorMessage,
  formatSimDateTime,
  useApiData,
} from './shared'

export interface RemembersProps {
  elderId: Slug
  elderName?: string
  day?: number
  memory?: string
}

export function Remembers({ elderId, elderName, day, memory }: RemembersProps) {
  const state = useApiData(() => api.memorySummary(elderId), [elderId, day, memory])
  const name = elderName ?? elderId
  return (
    <ApiView state={state} loadingLabel="Loading what Sahay remembers…">
      {(summary) => <RemembersView summary={summary} elderName={name} onChanged={state.reload} />}
    </ApiView>
  )
}

function RemembersView({
  summary,
  elderName,
  onChanged,
}: {
  summary: MemorySummaryResponse
  elderName: string
  onChanged: () => void
}) {
  return (
    <div className="flex flex-col gap-6">
      <h2 className="text-3xl font-extrabold text-slate-900">What Sahay remembers about {elderName}</h2>
      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="People" icon="users">
          {summary.people.length === 0 ? (
            <p className="text-lg text-slate-500">No people yet.</p>
          ) : (
            <ul className="grid gap-4 sm:grid-cols-2">
              {summary.people.map((p) => (
                <li key={p.contact_id} className="flex items-center gap-4">
                  <Photo src={p.photo} name={p.contact_id} size={72} />
                  <div>
                    <p className="text-xl font-semibold capitalize text-slate-900">{p.contact_id.replace(/_/g, ' ')}</p>
                    <p className="text-base text-slate-600">{p.relation_en}</p>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>
        <ConsentCard elderId={summary.elder_id} elderName={elderName} consent={summary.consent} onChanged={onChanged} />
        <Card title="Usual slips" icon="compass">
          <SlipList slips={summary.slips} />
        </Card>
        <Card title="Skills" icon="chart">
          <SkillBars skills={summary.skills} compact />
        </Card>
      </div>
      <SessionsCard elderId={summary.elder_id} sessions={summary.sessions ?? []} onChanged={onChanged} />
    </div>
  )
}

function ConsentCard({
  elderId,
  elderName,
  consent,
  onChanged,
}: {
  elderId: Slug
  elderName: string
  consent: MemorySummaryResponse['consent']
  onChanged: () => void
}) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const value = consent.tell_family ?? null

  async function set(tellFamily: boolean) {
    if (busy || value === tellFamily) return
    setBusy(true)
    setError(null)
    try {
      await api.consent(elderId, { tell_family: tellFamily, source: 'family dashboard' })
      onChanged()
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Card title="Tell family when something looks risky?" icon="bell">
      <div className="flex gap-4" role="radiogroup" aria-label={`May Sahay tell family about risky moments for ${elderName}?`}>
        <button
          type="button"
          role="radio"
          aria-checked={value === true}
          aria-label="Yes, tell family"
          disabled={busy}
          onClick={() => set(true)}
          className={`${BUTTON_BASE} h-20 flex-1 text-2xl ${
            value === true ? 'bg-emerald-600 text-white' : 'bg-white text-slate-700 ring-2 ring-slate-300 hover:bg-slate-50'
          }`}
        >
          <Icon name="check" size={36} /> Yes
        </button>
        <button
          type="button"
          role="radio"
          aria-checked={value === false}
          aria-label="No, do not tell family"
          disabled={busy}
          onClick={() => set(false)}
          className={`${BUTTON_BASE} h-20 flex-1 text-2xl ${
            value === false ? 'bg-slate-700 text-white' : 'bg-white text-slate-700 ring-2 ring-slate-300 hover:bg-slate-50'
          }`}
        >
          <Icon name="cross" size={36} /> No
        </button>
      </div>
      <p className="mt-4 text-base text-slate-600">
        {value === null ? 'Not asked yet.' : `Given ${consent.at ? formatSimDateTime(consent.at) : ''}${consent.source ? ` (${consent.source})` : ''}.`}{' '}
        Without consent the STOP screen still protects {elderName}; only the family message is skipped.
      </p>
      {error ? (
        <p role="alert" className="mt-2 text-base text-amber-900">
          Could not change consent: {error}
        </p>
      ) : null}
    </Card>
  )
}

function SessionsCard({
  elderId,
  sessions,
  onChanged,
}: {
  elderId: Slug
  sessions: RememberedSession[]
  onChanged: () => void
}) {
  const [busyId, setBusyId] = useState<string | null>(null)
  const [message, setMessage] = useState<string | null>(null)

  async function forget(sessionId: string) {
    if (busyId) return
    setBusyId(sessionId)
    setMessage(null)
    try {
      const res = await api.forget(elderId, { session_id: sessionId })
      setMessage(res.deleted ? 'Forgotten.' : `Not forgotten: ${res.reason ?? 'the backend refused'}`)
      onChanged()
    } catch (err) {
      setMessage(`Could not forget: ${errorMessage(err)}`)
    } finally {
      setBusyId(null)
    }
  }

  return (
    <Card title="Sessions Sahay kept from today's practice" icon="book">
      {sessions.length === 0 ? (
        <EmptyState title="No live sessions">Sessions from this demo run appear here, each with a "Forget this" button.</EmptyState>
      ) : (
        <ul className="flex flex-col gap-4">
          {sessions.map((s) => (
            <li key={s.session_id} className="flex flex-col gap-3 rounded-xl bg-slate-50 p-4 ring-1 ring-slate-200">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <p className="text-xl font-semibold text-slate-900">
                  {taskLabel(s.task_id)} · Day {s.day}
                  <span className="ml-2 font-mono text-sm text-slate-500">{s.session_id}</span>
                </p>
                {s.forgettable ? (
                  <button
                    type="button"
                    className={BUTTON_SECONDARY}
                    disabled={busyId !== null}
                    onClick={() => forget(s.session_id)}
                    aria-label={`Forget the ${taskLabel(s.task_id)} session of day ${s.day}`}
                  >
                    <Icon name="trash" /> {busyId === s.session_id ? 'Forgetting…' : 'Forget this'}
                  </button>
                ) : (
                  <span className="text-base text-slate-500">Part of the story (read-only)</span>
                )}
              </div>
              {s.lines && s.lines.length > 0 ? (
                <ul className="list-disc pl-6 text-lg text-slate-700">
                  {s.lines.map((line, i) => (
                    <li key={i}>{line}</li>
                  ))}
                </ul>
              ) : null}
            </li>
          ))}
        </ul>
      )}
      {message ? (
        <p aria-live="polite" className="mt-4 text-lg text-slate-700">
          {message}
        </p>
      ) : null}
    </Card>
  )
}

export default Remembers
