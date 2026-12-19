/**
 * Teach Sahay: a family member adds a fact ("Dr. Rao is her doctor").
 *
 * The backend scrubs it (PINs, OTPs, phone/account numbers, UPI ids removed by privacy.scrub())
 * and retains it to the elder's live bank with source:family. We show the exact stored line so the
 * family can see the scrubbing happened, or why nothing was written (e.g. memory OFF).
 */
import { useState, type FormEvent } from 'react'
import { api, FAMILY_ID } from '../api'
import type { FamilyFactResponse, Slug } from '../contracts'
import { Icon } from './icons'
import { BUTTON_PRIMARY, BUTTON_SECONDARY, Card, FOCUS_RING, errorMessage } from './shared'

const MAX_LEN = 500
const EXAMPLES = ['Dr. Rao is her doctor.', 'Ravi is her son; she calls him every Sunday.', 'Lakshmi is her daughter.']

export interface TeachSahayProps {
  elderId: Slug
  elderName?: string
}

export function TeachSahay({ elderId, elderName }: TeachSahayProps) {
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState<FamilyFactResponse | null>(null)
  const [error, setError] = useState<string | null>(null)
  const name = elderName ?? elderId

  async function submit(e: FormEvent) {
    e.preventDefault()
    const trimmed = text.trim()
    if (!trimmed || busy) return
    setBusy(true)
    setError(null)
    setResult(null)
    try {
      const res = await api.familyFact(FAMILY_ID, { elder_id: elderId, text: trimmed })
      setResult(res)
      if (res.retained) setText('')
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="grid gap-6 lg:grid-cols-[3fr_2fr]">
      <Card title={`Add something Sahay should know about ${name}`} icon="pen">
        <form onSubmit={submit} className="flex flex-col gap-4">
          {/* Telugu is welcome: the field and the privacy filter both keep it as typed, and
              "write it in English" shut out half of the family. */}
          <label htmlFor="teach-text" className="text-lg text-slate-700">
            People, nicknames, routines. Write it in simple words, in Telugu or English.
          </label>
          <textarea
            id="teach-text"
            value={text}
            onChange={(e) => setText(e.target.value.slice(0, MAX_LEN))}
            rows={4}
            maxLength={MAX_LEN}
            placeholder="e.g. Dr. Rao is her doctor."
            lang="te"
            className={`w-full rounded-xl border-2 border-slate-300 p-4 text-xl ${FOCUS_RING}`}
          />
          <div className="flex flex-wrap items-center gap-3">
            <button type="submit" className={BUTTON_PRIMARY} disabled={busy || !text.trim()} aria-label="Save this fact to Sahay's memory">
              <Icon name="check" /> {busy ? 'Saving…' : 'Teach Sahay'}
            </button>
            <span className="text-base text-slate-500">
              {text.length}/{MAX_LEN}
            </span>
          </div>
          <div className="flex flex-wrap gap-2">
            <span className="w-full text-sm font-bold uppercase tracking-wide text-slate-500">Examples</span>
            {EXAMPLES.map((ex) => (
              <button key={ex} type="button" className={BUTTON_SECONDARY} onClick={() => setText(ex)} aria-label={`Use example: ${ex}`}>
                {ex}
              </button>
            ))}
          </div>
        </form>

        <div aria-live="polite" className="mt-6">
          {error ? (
            <p role="alert" className="rounded-xl bg-amber-50 p-4 text-lg text-amber-900 ring-1 ring-amber-300">
              Could not save: {error}
            </p>
          ) : null}
          {result ? (
            result.retained ? (
              <div className="rounded-xl bg-emerald-50 p-4 ring-1 ring-emerald-300">
                <p className="flex items-center gap-2 text-lg font-bold text-emerald-900">
                  <Icon name="check" /> Stored in {result.bank_id ?? 'the live memory bank'}
                </p>
                <p className="mt-2 text-sm font-bold uppercase tracking-wide text-emerald-800">Exactly what Sahay keeps</p>
                <blockquote className="mt-1 rounded-lg bg-white p-3 text-xl text-slate-900 ring-1 ring-emerald-200">{result.line}</blockquote>
              </div>
            ) : (
              <div className="rounded-xl bg-slate-50 p-4 ring-1 ring-slate-300">
                <p className="text-lg font-bold text-slate-800">Not stored</p>
                <p className="mt-1 text-lg text-slate-700">{result.reason_not_written ?? 'The backend did not write this fact.'}</p>
                {result.line ? (
                  <p className="mt-2 text-base text-slate-600">
                    After scrubbing it would read: <q>{result.line}</q>
                  </p>
                ) : null}
              </div>
            )
          ) : null}
        </div>
      </Card>

      <Card title="Privacy" icon="lock">
        <ul className="flex flex-col gap-3 text-lg text-slate-700">
          <li>Numbers that could unlock money (PINs, OTPs, account, card, Aadhaar and phone numbers, UPI ids) are removed automatically before anything is stored.</li>
          <li>Facts go to {name}'s own memory, tagged "from family". "Reset demo" or "Forget" removes them.</li>
          <li>With memory switched OFF nothing is stored.</li>
        </ul>
      </Card>
    </div>
  )
}

export default TeachSahay
