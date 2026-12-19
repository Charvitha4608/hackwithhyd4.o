/**
 * Sahay app shell. Three audiences, three kinds of page:
 *
 * Grandparent: "#/" who is using? (face picker; the tap unlocks audio) · "#/phone" ONLY the
 *   simulated phone and Sahay's dock, sized to the window. No nav bar, no status bar, no judge
 *   tools. A press-and-hold "family" button in the corner leads to the family page.
 * Family: "#/family[/<tab>]" the family tabs (safety, progress, people, teach, voice, promises).
 * Demo (judges, presenters): "#/demo" phone + dock + judge column · "#/dashboard[/<tab>]" what
 *   memory has learned (Notebook, Skills detail, Chart) · "#/compare" Amma vs Nanna. These get
 *   the top nav and the service status bar.
 *
 * The Demo Director (?director=1 or D) floats on top of every page. Everything the phone does
 * goes through the session controller (src/session).
 */
import { useCallback, useEffect, useState } from 'react'
import { api } from './api'
import { unlockAudio } from './audio/audio'
import type { HealthResponse, Slug } from './contracts'
import { ChipRow, DashboardApp, audienceOf, type DashboardTabId } from './dashboard'
import { Icon } from './dashboard/icons'
import { Badge, FOCUS_RING, errorMessage } from './dashboard/shared'
import { DemoDirector, MemoryPanel, ScreenAsSahayReadsIt, SplitCompare, StatusBar, Toggles, type DirectorBeat, type DirectorBusy } from './judge'
import { serviceName } from './judge/StatusBar'
import { LearnedToday, SahayDock, SessionOverlay } from './overlay'
import { PhoneShell } from './phone/PhoneShell'
import { PHONE_PAGE_SCALE } from './phone/sizes'
import { useNarrow } from './phone/useNarrow'
import { PersonPhoto } from './phone/Tap'
import { DEMO_ROUTES, beatPlan, hashFor, parseHash, type Route, type RouteState } from './session/director'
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
// top nav (demo pages only: judges and presenters)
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
      {link('demo', 'Demo', 'compass')}
      {link('dashboard', 'Memory', 'book')}
      {link('compare', 'Compare', 'users')}
      {link('phone', 'Grandparent view', 'user')}
      {link('family', 'Family page', 'home')}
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
// "#/demo": phone + dock + judge column (judges and presenters)
// ---------------------------------------------------------------------------

/**
 * One step of how her words were understood, without vendor or model names:
 * "stt:sarvam" -> "speech", "intent:<model id>:429" -> "model (429)", "intent:keyword" ->
 * "keyword match". Service keys map to what the service does (judge/StatusBar.tsx).
 */
function publicPathStep(step: string): string {
  const [kind, ...rest] = step.split(':')
  const code = rest.length > 1 ? rest[rest.length - 1] : null
  const what = rest.length > 1 ? rest.slice(0, -1).join(':') : rest[0] ?? ''
  const isModel = what.includes('/') || /gpt|llama|qwen|whisper|saaras/i.test(what)
  let name: string
  if (kind === 'stt') {
    name = what === 'sarvam' ? serviceName('sarvam') : what === 'whisper' ? serviceName('whisper') : what === 'text' ? 'typed' : what === 'fake' ? 'stand-in' : isModel ? 'speech model' : what
  } else if (kind === 'intent') {
    name = isModel ? 'understanding model' : what === 'keyword' ? 'keyword match' : what === 'fake' ? 'stand-in' : what
  } else {
    name = isModel ? 'model' : step
  }
  return code ? `${name} (${code})` : name
}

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
          <span className="text-slate-400">({lastIntent.path_used.map(publicPathStep).join(' → ')})</span>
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

/** The STOP's "Why?" chips with their English text (they are no longer drawn on the phone). */
function StopWhy() {
  const stop = useSahay((s) => s.stop)
  if (!stop || !stop.chips.length) return null
  return (
    <section className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-red-200" aria-label="Why Sahay stopped this">
      <h2 className="mb-2 text-lg font-bold text-slate-800">Why Sahay said STOP</h2>
      <ChipRow chips={stop.chips} />
    </section>
  )
}

/** "#/demo": the phone at real size, Sahay's dock and the judge column. */
function DemoPage() {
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
  const smallNames = usePhoneStore((s) => s.smallNames)
  const narrow = useNarrow()
  const [busy, setBusy] = useState(false)

  // The phone frame only exists once this page is mounted, so re-read the screen here. Without
  // this, "Screen as Sahay reads it" stays empty on home.main: the startup read ran on the face
  // picker (no phone on the page) and no screen *change* happens on the way here.
  useEffect(() => {
    c.syncScreen()
  }, [c])

  return (
    <main className="flex flex-wrap items-start gap-6 p-4 xl:flex-nowrap">
      <div className={`flex gap-4 ${narrow ? 'w-full flex-col items-center' : 'shrink-0 items-start'}`}>
        {/* Real size (scale 1) on a normal window: a scaled-down phone would shrink the 72 / 48 px
            targets on screen, and the page scrolls instead. On a judge's own phone the frame would
            overflow the viewport, so there it fits the width and the dock moves underneath. */}
        <div className={narrow ? 'w-full max-w-[440px]' : 'w-[440px]'}>
          <PhoneShell overlay={<SessionOverlay />} scale={narrow ? undefined : PHONE_PAGE_SCALE} />
        </div>
        <SahayDock direction={narrow ? 'row' : 'column'} />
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
          smallNames={smallNames}
          onToggleSmallNames={() => phoneStore.getState().setSmallNames(!smallNames)}
        />
        <StopWhy />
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
// "#/phone": the grandparent's page (only the phone and the dock)
// ---------------------------------------------------------------------------

/** Hold time for the family button, so a stray tap never leaves her phone. */
const FAMILY_HOLD_MS = 1500

/**
 * A small grey "family" button in the corner. A family member presses and HOLDS it to reach the
 * family page; a tap does nothing, so she can't wander off the phone by accident.
 */
function FamilyCorner() {
  const [holding, setHolding] = useState(false)
  useEffect(() => {
    if (!holding) return
    const t = window.setTimeout(() => go('family'), FAMILY_HOLD_MS)
    return () => window.clearTimeout(t)
  }, [holding])
  const stop = () => setHolding(false)
  return (
    <button
      type="button"
      aria-label="Family page (press and hold)"
      title="Family: press and hold"
      onPointerDown={() => setHolding(true)}
      onPointerUp={stop}
      onPointerLeave={stop}
      onPointerCancel={stop}
      onKeyDown={(e) => {
        if (e.key === 'Enter' || e.key === ' ') setHolding(true)
      }}
      onKeyUp={stop}
      className={`fixed right-3 top-3 z-40 flex h-12 w-12 items-center justify-center rounded-full bg-white/70 text-slate-400 ring-1 ring-slate-200 transition-colors ${
        holding ? 'bg-slate-200 text-slate-700' : ''
      } ${FOCUS_RING}`}
    >
      <Icon name="lock" size={20} />
    </button>
  )
}

function GrandparentPage() {
  const narrow = useNarrow()
  return (
    <main
      className={`flex h-screen items-center justify-center overflow-hidden p-3 ${
        narrow ? 'flex-col gap-3' : 'gap-5'
      }`}
    >
      {/* The phone fits the window height (never below 70% size) so every button is on screen
          without scrolling; the dock beside it stays at full size. On a narrow window the dock
          moves underneath, so neither is cut off. */}
      <div className={`min-h-0 min-w-0 max-w-[440px] flex-1 ${narrow ? 'w-full' : 'h-full'}`}>
        <PhoneShell overlay={<SessionOverlay />} minScale={narrow ? 0.4 : 0.7} />
      </div>
      <SahayDock direction={narrow ? 'row' : 'column'} />
      <FamilyCorner />
    </main>
  )
}

/** The family page's own small header: no judge tools, a way back to her phone. */
function FamilyHeader() {
  return (
    <header className="flex flex-wrap items-center gap-3 border-b border-slate-200 bg-white/80 px-4 py-3">
      <span className="mr-3 text-2xl font-black tracking-tight text-sky-800">Sahay</span>
      <a
        href={hashFor('phone')}
        className={`inline-flex min-h-12 items-center gap-2 rounded-xl px-4 text-lg font-semibold text-slate-700 hover:bg-slate-100 ${FOCUS_RING}`}
      >
        <Icon name="user" size={20} /> Back to her phone
      </a>
      <a href={hashFor('demo')} className={`ml-auto rounded-lg px-2 py-1 text-sm text-slate-400 hover:text-slate-600 ${FOCUS_RING}`}>
        Demo view
      </a>
    </header>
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

  const isDemoRoute = DEMO_ROUTES.includes(route.route)
  /** "#/dashboard" shows the memory insight tabs, "#/family" the family tabs. An old link such as
   * "#/dashboard/alerts" opens the family page on that tab. */
  const dashAudience = route.route === 'family' || audienceOf(route.tab) === 'family' ? 'family' : 'insights'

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
    const keep = {
      subtitles: phone.subtitles,
      blur: phone.blurText,
      language: phone.language,
      smallNames: phone.smallNames,
    }
    phone.resetAll()
    phoneStore.getState().setSubtitles(keep.subtitles)
    phoneStore.getState().setBlurText(keep.blur)
    phoneStore.getState().setLanguage(keep.language)
    phoneStore.getState().setSmallNames(keep.smallNames)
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

  /**
   * Ping the backend and report each service in one line. On Render's free tier the first call
   * after an idle spell wakes the instance and can take about a minute, so the narrator presses
   * this before the slot instead of meeting a cold start on stage.
   */
  const warmUp = useCallback(async () => {
    setBusy({ warmup: true })
    const t0 = Date.now()
    try {
      const h = await api.health()
      c.ui.getState().patch({ flags: h.flags })
      const services = Object.entries(h.services)
      const ok = services.filter(([, v]) => v.state === 'ok').length
      const notOk = services
        .filter(([, v]) => v.state !== 'ok')
        .map(([k, v]) => `${serviceName(k)} ${v.state}`)
      const secs = ((Date.now() - t0) / 1000).toFixed(1)
      setStatus(
        `warm up (${secs}s): ${ok}/${services.length} ready` + (notOk.length ? ` · ${notOk.join(', ')}` : ' · all green'),
      )
    } catch (err) {
      setStatus(`warm up: ${errorMessage(err)}`)
    }
    setBusy({})
  }, [c])

  const pretend = useCallback(
    async (text: string) => {
      setBusy({ pretend: true })
      go('demo')
      await c.pretend(text)
      setBusy({})
    },
    [c],
  )

  return (
    <div className="min-h-screen">
      {isDemoRoute ? (
        <header className="flex flex-col gap-3 border-b border-slate-200 bg-white/80 px-4 py-3">
          <TopNav route={route.route} />
          <StatusBar onHealth={onHealth} memoryOffline={memoryOffline(trace, demo)} />
        </header>
      ) : null}
      {route.route === 'family' ? <FamilyHeader /> : null}
      {/* Grandparent and family pages show no status bar, but the app still needs the feature
          flags it reports, so it keeps polling out of sight. */}
      {isDemoRoute ? null : (
        <div hidden>
          <StatusBar onHealth={onHealth} memoryOffline={false} />
        </div>
      )}

      {route.route === 'picker' ? <FacePicker /> : null}
      {route.route === 'phone' ? <GrandparentPage /> : null}
      {route.route === 'demo' ? <DemoPage /> : null}
      {route.route === 'dashboard' || route.route === 'family' ? (
        <main className="p-4">
          <DashboardApp
            key={`${route.route}-${demo?.elder_id ?? 'amma'}-${route.seq}-${resetSeq}`}
            audience={dashAudience}
            elderId={demo?.elder_id ?? 'amma'}
            day={demo?.day ?? 1}
            memory={demo?.memory ?? 'on'}
            flags={flags ?? undefined}
            initialTab={audienceOf(route.tab) === dashAudience ? (route.tab as DashboardTabId) : undefined}
            onTabChange={(t) => window.history.replaceState(null, '', hashFor(route.route, t))}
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
        onWarmUp={() => void warmUp()}
        busy={busy}
        status={status}
        currentBeat={beat}
      />
    </div>
  )
}
