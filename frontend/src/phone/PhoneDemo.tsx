/**
 * Developer page: click through the phone without the backend and watch readScreen() update.
 *
 * Not wired into App.tsx (the session phase decides the real layout). Render <PhoneDemo /> from
 * anywhere during development. It installs its own tap/screen handlers on the global phone and
 * removes them on unmount, so do not mount it next to the real session controller.
 */
import { useEffect, useMemo, useState } from 'react'
import { api } from '../api'
import type { InboxMessage, ScreenSnapshot } from '../contracts'
import { phoneStore, usePhoneStore } from '../store'
import { ELDER_IDS, SCREEN_IDS } from './catalogue'
import { PhoneShell } from './PhoneShell'
import { readScreenAfterRender, validateSnapshot } from './readScreen'
import { SCREEN_COMPONENTS } from './screens'
import { checkCatalogue } from './transitions.check'

interface LogLine {
  n: number
  text: string
}

/** Offline stand-in when the backend is not running. The real scam text only ever comes from
 *  data/scam_messages.json through POST /api/demo/scam_sms; this placeholder is neutral. */
const OFFLINE_SAMPLE: InboxMessage = {
  thread_id: 'cbi',
  text: '(offline sample: start the backend to load the demo message)',
  paylink: { amount: 30000, payee_masked: 'xxxxxx7741' },
}

async function loadMessage(threadId: 'cbi' | 'bank_otp'): Promise<InboxMessage> {
  try {
    return (await api.scamSms({ thread_id: threadId })).message
  } catch {
    return threadId === 'cbi' ? OFFLINE_SAMPLE : { thread_id: 'bank_otp', text: '(offline sample OTP message)', paylink: null }
  }
}

export function PhoneDemo() {
  const [snap, setSnap] = useState<ScreenSnapshot | null>(null)
  const [log, setLog] = useState<LogLine[]>([])
  const [softLock, setSoftLock] = useState(false)
  const s = usePhoneStore((st) => st)
  const catalogueProblems = useMemo(() => checkCatalogue(Object.keys(SCREEN_COMPONENTS)), [])
  const snapProblems = snap ? validateSnapshot(snap) : []

  useEffect(() => {
    let n = 0
    const push = (text: string) => setLog((l) => [{ n: ++n, text }, ...l].slice(0, 30))
    const refresh = () => void readScreenAfterRender().then(setSnap)
    const st = phoneStore.getState()
    st.setTapHandler((id, after, info) => {
      push(`${info.ignored ? 'IGNORED ' : ''}tap ${id}: ${info.beforeScreenId} -> ${after}`)
      refresh()
    })
    st.setScreenHandler((screen, cause) => {
      push(`screen ${screen} (${cause})`)
      refresh()
    })
    refresh()
    return () => {
      const cur = phoneStore.getState()
      cur.setTapHandler(null)
      cur.setScreenHandler(null)
      cur.setTapGuard(null)
    }
  }, [])

  useEffect(() => {
    // Soft-lock demo: only the star, the system bar and anything ending in .cancel get through.
    phoneStore
      .getState()
      .setTapGuard(softLock ? (id) => id === 'phone.tab.favourites' || id.startsWith('nav.') || id.endsWith('.cancel') : null)
  }, [softLock])

  const toggle = (label: string, value: boolean, onChange: (v: boolean) => void) => (
    <label className="flex items-center gap-2">
      <input type="checkbox" checked={value} onChange={(e) => onChange(e.target.checked)} />
      {label}
    </label>
  )

  return (
    <div className="flex min-h-screen gap-6 bg-slate-100 p-4">
      <div className="h-[calc(100vh-2rem)] w-[440px] shrink-0">
        <PhoneShell />
      </div>
      <aside className="flex min-w-0 flex-1 flex-col gap-4 text-sm">
        <section className="rounded-xl bg-white p-4 shadow-sm">
          <h2 className="mb-2 font-semibold">Phone dev page</h2>
          <div className="flex flex-wrap items-center gap-4">
            <span>
              screen: <code>{s.screen}</code>
            </span>
            <select
              className="rounded border px-2 py-1"
              value=""
              onChange={(e) => e.target.value && s.navigate(e.target.value, { contact_id: 'chinna', amount: '500', thread_id: 'cbi' })}
            >
              <option value="">jump to screen...</option>
              {SCREEN_IDS.map((id) => (
                <option key={id} value={id}>
                  {id}
                </option>
              ))}
            </select>
            <select className="rounded border px-2 py-1" value={s.elderId ?? ''} onChange={(e) => s.setElder(e.target.value || null)}>
              <option value="">no elder</option>
              {ELDER_IDS.map((id) => (
                <option key={id} value={id}>
                  {id}
                </option>
              ))}
            </select>
            <button className="rounded bg-slate-200 px-3 py-1" onClick={() => s.resetAll()}>
              reset all
            </button>
          </div>
          <div className="mt-3 flex flex-wrap gap-4">
            {toggle('practice', s.practice, s.setPractice)}
            {toggle('pay inert', s.payDisabled, s.setPayDisabled)}
            {toggle('stop switch on', s.stopSwitchOn, s.setStopSwitch)}
            {toggle('blur all text', s.blurText, s.setBlurText)}
            {toggle('soft lock (star only)', softLock, setSoftLock)}
          </div>
          <div className="mt-3 flex flex-wrap gap-2">
            <button className="rounded bg-amber-200 px-3 py-1" onClick={() => void loadMessage('cbi').then(s.addInboxMessage)}>
              add scam SMS (cbi)
            </button>
            <button className="rounded bg-amber-100 px-3 py-1" onClick={() => void loadMessage('bank_otp').then(s.addInboxMessage)}>
              add OTP SMS (bank_otp)
            </button>
            <button className="rounded bg-slate-200 px-3 py-1" onClick={() => s.clearInbox()}>
              clear inbox
            </button>
          </div>
        </section>

        <section className="rounded-xl bg-white p-4 shadow-sm">
          <h3 className="mb-1 font-semibold">Catalogue self-check</h3>
          {catalogueProblems.length === 0 ? (
            <p className="text-emerald-700">OK: every catalogue id has a transition and every task walk lands where expected.</p>
          ) : (
            <ul className="list-disc pl-5 text-red-700">
              {catalogueProblems.map((p) => (
                <li key={p}>{p}</li>
              ))}
            </ul>
          )}
        </section>

        <section className="grid min-h-0 flex-1 grid-cols-2 gap-4">
          <div className="flex min-h-0 flex-col rounded-xl bg-white p-4 shadow-sm">
            <h3 className="mb-1 font-semibold">readScreen()</h3>
            {snapProblems.length > 0 && (
              <ul className="mb-2 list-disc pl-5 text-red-700">
                {snapProblems.map((p) => (
                  <li key={p}>{p}</li>
                ))}
              </ul>
            )}
            <pre className="min-h-0 flex-1 overflow-auto rounded bg-slate-50 p-2 text-xs">{snap ? JSON.stringify(snap, null, 1) : ''}</pre>
          </div>
          <div className="flex min-h-0 flex-col rounded-xl bg-white p-4 shadow-sm">
            <h3 className="mb-1 font-semibold">Events (what the controller would hear)</h3>
            <ol className="min-h-0 flex-1 overflow-auto font-mono text-xs">
              {log.map((l) => (
                <li key={l.n}>{l.text}</li>
              ))}
            </ol>
          </div>
        </section>
      </aside>
    </div>
  )
}

export default PhoneDemo
