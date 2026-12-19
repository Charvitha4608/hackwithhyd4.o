/**
 * Sahay app shell (first version; the integration phase extends it).
 *
 * Hash routes: "#/" who is using? (face picker; the tap unlocks audio) · "#/phone" the simulated
 * phone with Sahay's overlay, dock and the judge column · "#/dashboard[/<tab>]" the family
 * dashboard · "#/compare" Amma vs Nanna. The Demo Director (?director=1 or D) floats on top.
 * Everything the phone does goes through the session controller (src/session).
 */
import { useCallback, useEffect, useState } from 'react'
import { api } from './api'
import { unlockAudio } from './audio/audio'
import type { HealthResponse, Slug } from './contracts'
import { DashboardApp, type DashboardTabId } from './dashboard'
import { Icon } from './dashboard/icons'
import { Badge, FOCUS_RING, errorMessage } from './dashboard/shared'
import { DemoDirector, MemoryPanel, ScreenAsSahayReadsIt, SplitCompare, StatusBar, Toggles, type DirectorBeat, type DirectorBusy } from './judge'
import { LearnedToday, SahayDock, SessionOverlay } from './overlay'
import { PhoneShell } from './phone/PhoneShell'
import { PHONE_PAGE_SCALE } from './phone/sizes'
import { PersonPhoto } from './phone/Tap'
import { beatPlan, hashFor, parseHash, type Route, type RouteState } from './session/director'
import { useAttachedController, useSahay } from './session/hooks'
import { memoryOffline } from './session/match'
import { phoneStore, usePhoneStore } from './store'
import { FEATURE_PRACTICE } from './config'

// ---------------------------------------------------------------------------
// routing
// ---------------------------------------------------------------------------

/** Current hash route; `seq` bumps on every hash change so a Director jump can remount a page. */
function useHashRoute(): RouteState & { seq: number } {
  const [state, setState] = useState(() => ({ ...parseHash(window.location.hash), seq: 0 }))
  useEffect(() => {
    const on = () => setState((s) => ({ ...parseHash(window.location.hash), seq: s.seq + 1 }))
    window.addEventListener('hashchange', on)
    return () => window.removeEventListener('hashchange', on)
  }, [])
  return state
}

function go(route: Route, tab?: string | null): void {
  const next = hashFor(route, tab)
  if (window.location.hash !== next) window.location.hash = next
}

const ELDERS: readonly { id: Slug; name: string }[] = [
  { id: 'amma', name: 'Amma' },
  { id: 'nanna', name: 'Nanna' },
]

/** The grandchild whose recorded clips play for each elder (MemoryPanel voice indicator). */
const CLIP_VOICE: Record<string, string> = { amma: 'Arjun', nanna: 'Ravi' }

// ---------------------------------------------------------------------------
// top nav (for judges)
// ---------------------------------------------------------------------------

function TopNav({ route }: { route: Route }) {
  const link = (r: Route, label: string, icon: Parameters<typeof Icon>[0]['name']) => (
    <a
      href={hashFor(r)}
      aria-current={route === r ? 'page' : undefined}
      className={`inline-flex min-h-12 items-center gap-2 rounded-xl px-4 text-lg font-semibold ${FOCUS_RING} ${
        route === r ? 'bg-sky-700 text-white' : 'text-slate-700 hover:bg-slate-100'
      }`}
    >
      <Icon name={icon} size={20} />
      {label}
    </a>
  )
  return (
    <nav className="flex flex-wrap items-center gap-2" aria-label="Sahay pages">
      <span className="mr-3 text-2xl font-black tracking-tight text-sky-800">Sahay</span>
      {link('phone', 'Phone', 'speech')}
      {link('dashboard', 'Dashboard', 'chart')}
      {link('compare', 'Compare', 'users')}
      {link('picker', 'Who is using?', 'user')}
    </nav>
  )
}

// ---------------------------------------------------------------------------
// "#/" who is using?
// ---------------------------------------------------------------------------

function FacePicker() {
  const c = useAttachedController()
  const [busy, setBusy] = useState<Slug | null>(null)
  const pick = async (elderId: Slug) => {
    setBusy(elderId)
    // This first tap unlocks browser audio for every later line (AGENTS UX rules).
    const unlocked = unlockAudio()
    await c.setDemo({ elder_id: elderId })
    await unlocked
    setBusy(null)
    go('phone')
  }
  return (
    <main className="flex min-h-[calc(100vh-140px)] flex-col items-center justify-center gap-10 p-8">
      <h1 className="text-xl font-semibold text-slate-500">Who is using Sahay?</h1>
      <div className="flex flex-wrap justify-center gap-12">
        {ELDERS.map((e) => (
          <button
            key={e.id}
            type="button"
            onClick={() => void pick(e.id)}
            disabled={busy !== null}
            aria-label={e.name}
            className={`flex flex-col items-center gap-3 rounded-[48px] bg-white p-6 shadow-md ring-2 ring-slate-200 transition-transform hover:scale-[1.02] disabled:opacity-60 ${FOCUS_RING}`}
          >
            <PersonPhoto id={e.id} size={240} className="ring-8 ring-sky-50" />
            <span className="text-lg font-semibold text-slate-500" aria-hidden="true">
              {e.name}
            </span>
          </button>
        ))}
      </div>
    </main>
  )
}

// ---------------------------------------------------------------------------
// "#/phone": phone + dock + judge column
// ---------------------------------------------------------------------------

function SessionStrip() {
  const c = useAttachedController()
  const sessionId = useSahay((s) => s.sessionId)
  const taskId = useSahay((s) => s.taskId)
  const contactId = useSahay((s) => s.contactId)
  const practice = useSahay((s) => s.practice)
  const progress = useSahay((s) => s.progress)
  const busy = useSahay((s) => s.busy)
  const trace = useSahay((s) => s.trace)
  const flags = useSahay((s) => s.flags)
  const lastIntent = useSahay((s) => s.lastIntent)
  const error = useSahay((s) => s.error)
  const practiceOn = flags?.FEATURE_PRACTICE ?? FEATURE_PRACTICE

  return (
    <section className="flex flex-col gap-3 rounded-2xl bg-white p-4 shadow-sm ring-1 ring-slate-200" aria-label="Session">
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="text-lg font-bold text-slate-800">Session</h2>
        {sessionId ? (
          <Badge tone="sky">
            {taskId}
            {contactId ? ` · ${contactId}` : ''}
            {progress ? ` · step ${Math.min(progress.step_index + 1, progress.total_steps)}/${progress.total_steps}` : ''}
          </Badge>
        ) : (
          <Badge>{busy ? 'starting…' : 'no session'}</Badge>
        )}
        {practice ? <Badge tone="amber">practice (pretend money)</Badge> : null}
        {/* "memory offline" lives in the StatusBar only (one badge, one source of truth). */}
        {trace?.mode === 'off' ? <Badge>memory OFF</Badge> : null}
      </div>
      <div className="flex flex-wrap gap-2">
        {practiceOn ? (
          <button
            type="button"
            role="switch"
            aria-checked={practice}
            disabled={busy}
            onClick={() => void (practice ? c.end('abandoned') : c.startPractice())}
            className={`inline-flex min-h-12 items-center gap-2 rounded-xl px-4 text-base font-semibold ring-2 disabled:opacity-50 ${FOCUS_RING} ${
              practice ? 'bg-amber-500 text-white ring-amber-500' : 'bg-white text-slate-700 ring-slate-300 hover:bg-slate-100'
            }`}
          >
            <Icon name="coin" size={18} /> Practice send money
          </button>
        ) : null}
        {sessionId ? (
          <button
            type="button"
            onClick={() => void c.end('abandoned')}
            className={`inline-flex min-h-12 items-center gap-2 rounded-xl bg-white px-4 text-base font-semibold text-slate-700 ring-2 ring-slate-300 hover:bg-slate-100 ${FOCUS_RING}`}
          >
            <Icon name="cross" size={18} /> End session
          </button>
        ) : null}
      </div>
      {lastIntent ? (
        <p className="text-sm text-slate-600">
          Heard (judges only, never read back to her):{' '}
          <span className="font-semibold">{lastIntent.transcript ?? '—'}</span> → {lastIntent.intent}
          {lastIntent.contact_id ? ` · ${lastIntent.contact_id}` : ''}
          {lastIntent.amount != null ? ` · ₹${lastIntent.amount}` : ''}{' '}
          <span className="text-slate-400">({lastIntent.path_used.join(' → ')})</span>
        </p>
      ) : null}
      {error ? (
        <p className="text-sm text-slate-500" role="status">
          Last problem: {error}
        </p>
      ) : null}
    </section>
  )
}

function PhonePage() {
  const c = useAttachedController()
  const demo = useSahay((s) => s.demo)
  const trace = useSahay((s) => s.trace)
  const lastRecalled = useSahay((s) => s.lastRecalled)
  const voice = useSahay((s) => s.voice)
  const snapshot = useSahay((s) => s.snapshot)
  const target = useSahay((s) => s.currentTarget)
  const subtitles = usePhoneStore((s) => s.subtitles)
  const blur = usePhoneStore((s) => s.blurText)
  const language = usePhoneStore((s) => s.language)
  const [busy, setBusy] = useState(false)

  return (
    <main className="flex flex-wrap items-start gap-6 p-4 xl:flex-nowrap">
      <div className="flex shrink-0 items-start gap-4">
        {/* Real size (scale 1): a scaled-down phone would shrink the 72 / 48 px targets on screen.
            On a short window the page scrolls instead. */}
        <div className="w-[440px]">
          <PhoneShell overlay={<SessionOverlay />} scale={PHONE_PAGE_SCALE} />
        </div>
        <SahayDock />
      </div>
      <aside className="flex min-w-[340px] flex-1 flex-col gap-4" aria-label="Judge tools">
        <SessionStrip />
        <Toggles
          value={demo}
          busy={busy}
          onChange={async (req) => {
            setBusy(true)
            await c.setDemo(req)
            setBusy(false)
          }}
          language={language}
          onLanguage={(l) => phoneStore.getState().setLanguage(l)}
          subtitles={subtitles}
          blur={blur}
          onToggleSubtitles={() => phoneStore.getState().setSubtitles(!subtitles)}
          onToggleBlur={() => phoneStore.getState().setBlurText(!blur)}
        />
        <LearnedToday />
        <MemoryPanel
          trace={trace}
          lastRecalled={lastRecalled}
          memory={demo?.memory ?? null}
          voice={voice}
          clipVoiceName={CLIP_VOICE[demo?.elder_id ?? 'amma'] ?? 'Arjun'}
        />
        <ScreenAsSahayReadsIt snapshot={snapshot} targetId={target} />
      </aside>
    </main>
  )
}

// ---------------------------------------------------------------------------
// app
// ---------------------------------------------------------------------------

export default function App() {
  const c = useAttachedController()
  const route = useHashRoute()
  const demo = useSahay((s) => s.demo)
  const flags = useSahay((s) => s.flags)
  const trace = useSahay((s) => s.trace)
  const [busy, setBusy] = useState<DirectorBusy>({})
  const [status, setStatus] = useState<string | null>(null)
  const [beat, setBeat] = useState<DirectorBeat | null>(null)
  /** bumps on every Director reset: remounts the dashboard and the compare page (local state) */
  const [resetSeq, setResetSeq] = useState(0)

  useEffect(() => {
    void c.loadDemo()
  }, [c])

  const onHealth = useCallback((h: HealthResponse) => c.ui.getState().patch({ flags: h.flags }), [c])

  /**
   * Director Reset: POST /demo/reset, then every frontend store back to its start: the session
   * controller (session, overlay views, approval polling, held offers, hesitation), the phone
   * (screen, inbox, Pay lock, Stop Switch) and the pages with local state (remounted). The judge's
   * subtitle / blur choices are kept.
   */
  const resetEverything = useCallback(async (): Promise<string> => {
    c.resetLocal()
    let msg: string
    try {
      const r = await api.demoReset()
      msg = `reset: cleared ${r.cleared.length} things`
    } catch (err) {
      msg = `reset: ${errorMessage(err)}`
    }
    const phone = phoneStore.getState()
    const keep = { subtitles: phone.subtitles, blur: phone.blurText, language: phone.language }
    phone.resetAll()
    phoneStore.getState().setSubtitles(keep.subtitles)
    phoneStore.getState().setBlurText(keep.blur)
    phoneStore.getState().setLanguage(keep.language)
    await c.loadDemo()
    setResetSeq((n) => n + 1)
    return msg
  }, [c])

  const reset = useCallback(async () => {
    setBusy({ reset: true })
    setStatus(await resetEverything())
    setBeat(null)
    setBusy({})
  }, [resetEverything])

  const jumpBeat = useCallback(
    async (b: DirectorBeat) => {
      const plan = beatPlan(b)
      setBeat(b)
      setBusy({ beat: true })
      try {
        if (plan.reset) await resetEverything()
        else if (plan.endSession && c.activeSessionId) await c.end('abandoned')
        await c.setDemo(plan.demo)
        const phone = phoneStore.getState()
        if (plan.newPayeeMasked) phone.setNewPayeeMasked(plan.newPayeeMasked)
        if (plan.sms) phone.addInboxMessage((await api.scamSms({ thread_id: plan.sms })).message)
        go(plan.route, plan.tab)
        if (plan.open) {
          c.ui.getState().clearViews()
          phone.resetPhone()
          if (plan.open !== 'home.main') phone.navigate(plan.open)
        }
        if (plan.start) await c.start(plan.start)
        setStatus(`beat ${b} ready`)
      } catch (err) {
        setStatus(`beat ${b}: ${errorMessage(err)}`)
      } finally {
        setBusy({})
      }
    },
    [c, resetEverything],
  )

  const scamSms = useCallback(async (threadId: 'cbi' | 'bank_otp') => {
    setBusy({ sms: true })
    try {
      phoneStore.getState().addInboxMessage((await api.scamSms({ thread_id: threadId })).message)
      setStatus(`SMS ${threadId} delivered`)
    } catch (err) {
      setStatus(`SMS: ${errorMessage(err)}`)
    } finally {
      setBusy({})
    }
  }, [])

  const pretend = useCallback(
    async (text: string) => {
      setBusy({ pretend: true })
      go('phone')
      await c.pretend(text)
      setBusy({})
    },
    [c],
  )

  return (
    <div className="min-h-screen">
      <header className="flex flex-col gap-3 border-b border-slate-200 bg-white/80 px-4 py-3">
        <TopNav route={route.route} />
        <StatusBar onHealth={onHealth} memoryOffline={memoryOffline(trace, demo)} />
      </header>

      {route.route === 'picker' ? <FacePicker /> : null}
      {route.route === 'phone' ? <PhonePage /> : null}
      {route.route === 'dashboard' ? (
        <main className="p-4">
          <DashboardApp
            key={`${demo?.elder_id ?? 'amma'}-${route.seq}-${resetSeq}`}
            elderId={demo?.elder_id ?? 'amma'}
            day={demo?.day ?? 1}
            memory={demo?.memory ?? 'on'}
            flags={flags ?? undefined}
            initialTab={(route.tab as DashboardTabId | null) ?? undefined}
            onTabChange={(t) => window.history.replaceState(null, '', hashFor('dashboard', t))}
          />
        </main>
      ) : null}
      {route.route === 'compare' ? (
        <main className="p-4">
          <SplitCompare key={resetSeq} />
        </main>
      ) : null}

      <DemoDirector
        onJumpBeat={(b) => void jumpBeat(b)}
        onScamSms={(t) => void scamSms(t)}
        onReset={() => void reset()}
        onPretend={(t) => void pretend(t)}
        busy={busy}
        status={status}
        currentBeat={beat}
      />
    </div>
  )
}
