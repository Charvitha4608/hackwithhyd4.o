/**
 * The session controller: turns what happens on the simulated phone into SessionEvents and plays
 * the guidance that comes back (CONTRACTS sections 5, 6, 10.3, 11).
 *
 * One controller per phone store. It never taps for her and never decides anything the engine
 * decides: it only reports taps/screens/hesitations/helpers, shows what the backend sends, keeps
 * Pay inert when told to, and runs the two frontend safety checks outside a send_money session.
 *
 * Ordering: events go through one promise chain, so the backend sees them in tap order; every
 * response is dropped if its session has ended meanwhile, and the newest guidance always wins.
 */
import { api } from '../api'
import { chime } from '../audio/audio'
import { MicRecorder } from '../audio/recorder'
import { HESITATION_MS } from '../config'
import type {
  ApprovalState,
  DemoState,
  DemoStateRequest,
  Guidance,
  GuidanceResponse,
  Helper,
  MemoryTrace,
  ResolvedLine,
  SafetyCheckResponse,
  ScreenId,
  ScreenSnapshot,
  SessionEndResponse,
  SessionOutcome,
  Slug,
  TaskId,
  VoiceIntentResponse,
} from '../contracts'
import { NEW_PAYEE_SLOT } from '../contracts'
import { readScreenAfterRender } from '../phone/readScreen'
import { isSecureScreen } from '../phone/secure'
import { hhmmFromIso, phoneStore, selectOpenThread, type PhoneState, type PhoneStoreApi } from '../store'
import {
  APPROVAL_POLL_MS,
  CELEBRATE_HOLD_MS,
  TILES,
  STOP_SWITCH_OFFER_LINE,
  askFamilyStatus,
  callFamilyTarget,
  disablesPay,
  engineMayEnablePay,
  helperWithFallback,
  hintStateAfter,
  interpretVoice,
  lockAllows,
  micAutoStopPlan,
  micPressPlan,
  nextFingerItem,
  offerAnswerIntent,
  offersStopSwitchAfterStop,
  frontendSafetyChecks,
  paymentCheckFields,
  shouldWatchHesitation,
  splitAnswerOffers,
  tapHintShown,
  tileIntent,
  trustedPersonFor,
  type MicPhase,
  type StartIntent,
} from './match'
import { GuidancePlayer, type PlayOptions } from './player'
import { createSahayUi, hasModal, type SahayUiApi, type Visual } from './uiStore'

interface ApplyOptions {
  /** how to play the items (slower) */
  play?: PlayOptions
  /** the visual that was up before the event (put back if the answer is empty) */
  restore?: Visual
  /** apply side effects only; do not play (repeat already replayed the audio) */
  silent?: boolean
  /** the engine re-sent its last items ("slower"): keep hint_shown / offered, never lift Pay */
  replay?: boolean
}

interface Poll {
  id: string
  /** session = the engine's review_pay approval; local = the frontend's own payment check */
  origin: 'session' | 'local'
  timer: number
}

function errorText(err: unknown): string {
  if (err instanceof Error) return err.message
  return String(err)
}

export class SessionController {
  readonly phone: PhoneStoreApi
  readonly ui: SahayUiApi
  readonly player: GuidancePlayer
  private readonly mic = new MicRecorder()

  // ---- session state (not reactive: the UI store mirrors what components need) ----
  private sessionId: string | null = null
  private taskId: TaskId | null = null
  private t0 = 0
  private ending = false
  private chain: Promise<void> = Promise.resolve()
  /** the guidance item holding the finger (soft lock, hesitation target) */
  private finger: Guidance | null = null
  /** had the current point's finger/line appeared? (hint_shown on the next tap) */
  private hintShown = false
  /** one hesitation offer per point */
  private offered = false
  private hesitationTimer = 0
  private celebrateTimer = 0
  private playSeq = 0
  /** after a STOP or a declined approval: end(stopped) when the phone leaves this screen */
  private leaveScreen: ScreenId | null = null
  /** the intent a confirm_intent item is asking about */
  private pendingIntent: StartIntent | null = null
  /** the finger that was up when "take me back" was pressed (put back on the cross) */
  private visualBeforeConfirm: Visual | null = null
  /** hesitation was due while a line played: start the 8 s once the line has finished */
  private hesitationWanted = false
  /**
   * An answer offer waiting for its moment: the engine's stop_switch_offer item (held until the
   * STOP is closed), or 'stop_switch' = offer the switch after a STOP outside a session.
   */
  private heldOffer: Guidance | 'stop_switch' | null = null

  private poll: Poll | null = null
  /** the microphone was asked for and has not opened yet (a press now cancels it) */
  private micStarting = false
  /** one per frontend payment check: a late answer for an older review never lifts Pay */
  private reviewSeq = 0
  /** SMS threads that produced a STOP: their pay links stay inert */
  private readonly stoppedThreads = new Set<Slug>()
  private readonly lineCache = new Map<string, ResolvedLine>()
  private attachCount = 0
  private unsubscribe: (() => void) | null = null

  constructor(phone: PhoneStoreApi, ui: SahayUiApi = createSahayUi()) {
    this.phone = phone
    this.ui = ui
    this.player = new GuidancePlayer(ui, {
      onHintShown: () => {
        this.hintShown = true
      },
      onPresent: (item) => this.present(item),
      onSpeaking: (speaking) => this.onSpeaking(speaking),
    })
  }

  // =========================================================================
  // lifecycle
  // =========================================================================

  /** Install the phone hooks. Returns the detach function (safe under React StrictMode). */
  attach(): () => void {
    if (this.attachCount++ === 0) this.install()
    let done = false
    return () => {
      if (done) return
      done = true
      if (--this.attachCount === 0) this.uninstall()
    }
  }

  private install(): void {
    const p = this.phone.getState()
    p.setTapHandler((id, after) => this.onTap(id, after))
    p.setTapGuard((id) => this.guard(id))
    p.setScreenHandler((screen) => this.onScreenChange(screen))
    this.unsubscribe = this.phone.subscribe((s, prev) => this.onPhoneChange(s, prev))
    void this.refreshSnapshot()
  }

  private uninstall(): void {
    const p = this.phone.getState()
    p.setTapHandler(null)
    p.setTapGuard(null)
    p.setScreenHandler(null)
    this.unsubscribe?.()
    this.unsubscribe = null
    this.clearHesitation()
    this.stopPolling()
    this.player.cancelPlayback()
    this.micStarting = false
    this.mic.cancel()
  }

  get activeSessionId(): string | null {
    return this.sessionId
  }

  // =========================================================================
  // demo state (judge toggles, face picker, Director)
  // =========================================================================

  private demoValues() {
    const d = this.ui.getState().demo
    const p = this.phone.getState()
    return {
      elder_id: d?.elder_id ?? p.elderId ?? 'amma',
      day: d?.day ?? p.day,
      memory: d?.memory ?? p.memory,
    }
  }

  get elderId(): Slug {
    return this.demoValues().elder_id
  }

  /** The elder's trusted person from DemoState (null = unknown: never guess one). */
  get trustedPerson(): Slug | null {
    return trustedPersonFor(this.ui.getState().demo)
  }

  async loadDemo(): Promise<DemoState | null> {
    try {
      const d = await api.demoState()
      this.applyDemo(d)
      return d
    } catch (err) {
      this.fail(err)
      return null
    }
  }

  /** POST /demo/state. A change of elder, day or memory ends a running session (abandoned). */
  async setDemo(req: DemoStateRequest): Promise<DemoState | null> {
    const cur = this.demoValues()
    const changes =
      (req.elder_id != null && req.elder_id !== cur.elder_id) ||
      (req.day != null && req.day !== cur.day) ||
      (req.memory != null && req.memory !== cur.memory)
    if (changes && this.sessionId) await this.end('abandoned')
    try {
      const d = await api.setDemoState(req)
      if (d.elder_id !== cur.elder_id) this.lineCache.clear()
      this.applyDemo(d)
      return d
    } catch (err) {
      this.fail(err)
      return null
    }
  }

  private applyDemo(d: DemoState): void {
    const p = this.phone.getState()
    const prev = this.ui.getState().demo
    // Another elder, day or memory mode: the judge Memory panel must not keep the previous run's
    // recalled lines (with memory OFF nothing is read, so nothing may be shown as recalled).
    const changed = !prev || prev.elder_id !== d.elder_id || prev.day !== d.day || prev.memory !== d.memory
    if (changed && !this.sessionId) this.ui.getState().patch({ trace: null, lastRecalled: [] })
    this.ui.getState().patch({ demo: d })
    p.setElder(d.elder_id)
    p.setDay(d.day)
    p.setMemory(d.memory)
    const hhmm = hhmmFromIso(d.sim_now)
    if (hhmm) p.setStatusTime(hhmm)
  }

  /** Director reset: forget everything local (the backend reset is the caller's job). */
  resetLocal(): void {
    this.sessionId = null
    this.taskId = null
    this.ending = false
    this.chain = Promise.resolve()
    this.finger = null
    this.leaveScreen = null
    this.pendingIntent = null
    this.heldOffer = null
    this.visualBeforeConfirm = null
    this.clearHesitation()
    window.clearTimeout(this.celebrateTimer)
    this.stopPolling()
    this.player.interrupt()
    this.micStarting = false
    this.mic.cancel()
    this.reviewSeq++
    this.stoppedThreads.clear()
    this.lineCache.clear()
    const ui = this.ui.getState()
    ui.clearViews()
    ui.patch({
      sessionId: null,
      taskId: null,
      contactId: null,
      practice: false,
      plan: [],
      progress: null,
      busy: false,
      learned: null,
      listening: 'idle',
      trace: null,
      lastRecalled: [],
      lastIntent: null,
      error: null,
    })
  }

  // =========================================================================
  // sessions
  // =========================================================================

  /** Start a task: phone back to home.main (no screen event), then POST /session/start. */
  async start(intent: StartIntent): Promise<void> {
    if (this.ui.getState().busy) return
    if (this.sessionId) await this.end('abandoned')
    this.finger = null
    this.hintShown = false
    this.offered = false
    this.leaveScreen = null
    this.pendingIntent = null
    this.heldOffer = null
    this.stopPolling()
    this.player.interrupt()
    const ui = this.ui.getState()
    ui.clearViews()
    // A new session recalls afresh: never show the previous run's recalled lines meanwhile.
    ui.patch({ busy: true, learned: null, error: null, lastRecalled: [] })

    const p = this.phone.getState()
    const demo = this.demoValues()
    const isNew = intent.contact_id === NEW_PAYEE_SLOT
    p.setPractice(!!intent.practice)
    if (isNew && intent.payee_masked) p.setNewPayeeMasked(intent.payee_masked)
    p.setPayDisabled(false)
    p.navigate('home.main', {}, { silent: true })

    try {
      const res = await api.sessionStart({
        elder_id: demo.elder_id,
        task_id: intent.task_id,
        contact_id: intent.contact_id ?? null,
        payee_masked: isNew ? (intent.payee_masked ?? null) : null,
        amount: intent.amount ?? null,
        memory: demo.memory,
        day: demo.day,
        practice: !!intent.practice,
      })
      this.sessionId = res.session_id
      this.taskId = res.task_id
      this.t0 = performance.now()
      this.ending = false
      this.chain = Promise.resolve()
      const hhmm = hhmmFromIso(res.sim_now)
      if (hhmm) p.setStatusTime(hhmm)
      this.ui.getState().patch({
        sessionId: res.session_id,
        taskId: res.task_id,
        contactId: intent.contact_id ?? null,
        practice: !!intent.practice,
        plan: res.plan,
        progress: res.progress,
        busy: false,
      })
      this.applyResponse(res.session_id, res, {})
    } catch (err) {
      p.setPractice(false)
      this.ui.getState().patch({ busy: false })
      this.fail(err)
    }
  }

  /** POST /session/end; shows "What Sahay learned today" and plays `next` (practice offer). */
  async end(outcome: SessionOutcome): Promise<SessionEndResponse | null> {
    const sid = this.sessionId
    if (!sid || this.ending) return null
    this.ending = true
    this.clearHesitation()
    window.clearTimeout(this.celebrateTimer)
    this.stopPolling()
    this.finger = null
    this.leaveScreen = null
    try {
      await this.chain
    } catch {
      /* events already reported their errors */
    }
    let res: SessionEndResponse | null = null
    try {
      res = await api.sessionEnd({ session_id: sid, outcome })
    } catch (err) {
      this.fail(err)
    }
    if (this.sessionId === sid) {
      this.sessionId = null
      this.taskId = null
    }
    this.ending = false
    const ui = this.ui.getState()
    if (ui.practice) this.phone.getState().setPractice(false)
    ui.patch({
      sessionId: null,
      taskId: null,
      contactId: null,
      practice: false,
      progress: null,
      currentTarget: null,
      celebrate: false,
      learned: res ?? ui.learned,
    })
    if (res?.next) {
      // practice_ready asks a question: show the tick / cross card; anything else just plays.
      if (offerAnswerIntent(res.next, this.trustedPerson)) void this.presentOffer(res.next)
      else void this.player.play([res.next])
    }
    return res
  }

  /** Practice switch: send_money to the trusted person with pretend money. */
  startPractice(): Promise<void> {
    const person = this.trustedPerson
    if (!person) {
      this.fail(new Error('practice needs the elder\'s trusted person (DemoState.trusted_person is empty)'))
      return Promise.resolve()
    }
    return this.start({ task_id: 'send_money', contact_id: person, practice: true })
  }

  dismissLearned(): void {
    this.ui.getState().patch({ learned: null })
  }

  /**
   * Re-read the screen for the judge panel. Call it when a page that renders the phone mounts:
   * the startup read in install() happens before any phone is on the page (the face picker has
   * none), so it falls back to "home.main, no elements", and because the screen never *changes*
   * on the way from the picker to the phone, nothing would refresh it until she opened an app.
   */
  syncScreen(): void {
    void this.refreshSnapshot()
  }

  // =========================================================================
  // phone hooks
  // =========================================================================

  private guard(id: string): boolean {
    if (!this.sessionId) return true
    return lockAllows(this.finger, id)
  }

  private elapsed(): number {
    return Math.max(0, Math.round(performance.now() - this.t0))
  }

  /** Every tap on a non-secure screen (soft-locked ones too, with the unchanged screen). */
  private onTap(elementId: string, after: ScreenId): void {
    const sid = this.sessionId
    if (!sid || this.ending) return
    const tMs = this.elapsed()
    const hint = this.hintShown
    this.clearHesitation()
    if (this.leaveScreen && after !== this.leaveScreen) {
      void this.end('stopped')
      return
    }
    const restore = this.player.interrupt()
    const snap = readScreenAfterRender()
    this.enqueue(sid, async () => {
      const screen = await snap
      this.ui.getState().patch({ snapshot: screen })
      const res = await api.sessionEvent({
        session_id: sid,
        type: 'tap',
        element_id: elementId,
        screen,
        hint_shown: tapHintShown(hint),
        t_ms: tMs,
      })
      this.applyResponse(sid, res, { restore })
    })
  }

  /** Screen changes without a reported tap (navigate, leaving the PIN screen). */
  private onScreenChange(screen: ScreenId): void {
    const sid = this.sessionId
    if (!sid || this.ending) return
    this.clearHesitation()
    if (this.leaveScreen && screen !== this.leaveScreen) {
      void this.end('stopped')
      return
    }
    this.postScreen(sid)
  }

  private postScreen(sid: string): void {
    const tMs = this.elapsed()
    const restore = this.player.interrupt()
    const snap = readScreenAfterRender()
    this.enqueue(sid, async () => {
      const screen = await snap
      this.ui.getState().patch({ snapshot: screen })
      const res = await api.sessionEvent({ session_id: sid, type: 'screen', screen, t_ms: tMs })
      this.applyResponse(sid, res, { restore })
    })
  }

  /** Store subscription: snapshot for the judge panel, blind/ask-family views, safety checks. */
  private onPhoneChange(s: PhoneState, prev: PhoneState): void {
    if (s.screen === prev.screen && s.params === prev.params) return
    const ui = this.ui.getState()
    if (s.screen !== prev.screen) {
      if (prev.screen === 'bank.pin' && ui.blind) ui.patch({ blind: false })
      if (prev.screen === 'bank.review') {
        this.stopPolling()
        this.reviewSeq++ // a check still in flight for the review she left never lifts Pay
        if (ui.askFamily) ui.patch({ askFamily: null })
      }
      // Every fresh bank.review starts with Pay inert (the store does it in the same update as the
      // move, see payDisabledAfterMove). Only the engine's point at Pay (send_money session), an
      // `allow` from the frontend check below, or an approved family approval lifts it.
      void this.refreshSnapshot()
    }
    // CONTRACTS section 11: a message thread is checked whenever it opens, in every session too
    // (a scam SMS opened in the middle of a send_money session still gets its STOP and alert).
    const checks = frontendSafetyChecks(
      { screen: prev.screen, thread: prev.params.thread_id },
      { screen: s.screen, thread: s.params.thread_id, paylinkThread: s.params.paylink?.thread_id },
      this.sessionId ? this.taskId : null,
    )
    if (checks.message) void this.checkMessage()
    if (checks.review) void this.checkPayment()
  }

  private async refreshSnapshot(): Promise<ScreenSnapshot> {
    const snap = await readScreenAfterRender()
    this.ui.getState().patch({ snapshot: snap })
    return snap
  }

  // =========================================================================
  // responses and playback
  // =========================================================================

  private enqueue(sid: string, job: () => Promise<void>): void {
    this.chain = this.chain
      .then(async () => {
        if (sid !== this.sessionId) return
        await job()
      })
      .catch((err) => this.fail(err))
  }

  private applyTrace(t: MemoryTrace | null | undefined): void {
    if (!t) return
    const ui = this.ui.getState()
    ui.patch({ trace: t, lastRecalled: t.recalled?.length ? t.recalled : ui.lastRecalled })
  }

  /** Side effects of a response, then play it (unless it is empty or silent). */
  private applyResponse(sid: string, res: GuidanceResponse, opts: ApplyOptions): void {
    if (sid !== this.sessionId || this.ending) return
    // Answer offers (stop_switch_offer after a STOP) are not played inline: they wait for the
    // STOP to close and then ask with a tick / cross card.
    const { play: items, offers } = splitAnswerOffers(res.items ?? [])
    if (offers.length && !opts.silent) this.heldOffer = offers[0]
    this.applyTrace(res.memory_trace)
    this.ui.getState().patch({ progress: res.progress })
    if (opts.silent) {
      // repeat / call_family: the engine's answer is the same items (or none); the audio was
      // already replayed locally, so neither the finger state nor the hint state changes.
      // (The replay re-arms hesitation when it finishes; call_family's screen event does too.)
      return
    }
    this.absorb(items, !!opts.replay)
    if (items.length === 0) {
      if (opts.restore) this.player.restore(opts.restore)
      if (this.heldOffer && !this.ui.getState().stop) {
        void this.releaseOffer()
        return
      }
      this.armHesitation()
      return
    }
    void this.playAndWatch(sid, items, opts.play)
  }

  private absorb(items: readonly Guidance[], replay: boolean): void {
    const hint = hintStateAfter({ hintShown: this.hintShown, offered: this.offered }, items, replay)
    this.hintShown = hint.hintShown
    this.offered = hint.offered
    this.finger = nextFingerItem(this.finger, items)
    const p = this.phone.getState()
    const paylinkReview = p.screen === 'bank.review' && !!p.params.paylink
    for (const g of items) {
      if (engineMayEnablePay(g, { replay, paylinkReview })) p.setPayDisabled(false)
      if (disablesPay(g)) p.setPayDisabled(true)
      if (g.action === 'offer') this.offered = true
      if (g.action === 'stop') this.leaveScreen = p.screen
      if (g.action === 'ask_family') {
        // Every ask_family carries its approval_id, the final "declined" one too: the line decides.
        if (askFamilyStatus(g) === 'pending' && g.approval_id) this.startPolling(g.approval_id, 'session')
        else this.leaveScreen = p.screen // declined: final for this payee and amount
      }
    }
  }

  private async playAndWatch(sid: string, items: readonly Guidance[], opts: PlayOptions = {}): Promise<void> {
    const seq = ++this.playSeq
    const celebrating = items.some((g) => g.action === 'celebrate')
    const out = await this.player.play(items, opts)
    if (celebrating) {
      // The task is done whatever happens to the line (a tap may cut it short): end the session
      // once the confetti has had its moment.
      if (sid !== this.sessionId || this.ending) return
      window.clearTimeout(this.celebrateTimer)
      this.celebrateTimer = window.setTimeout(() => {
        this.ui.getState().patch({ celebrate: false })
        if (this.sessionId === sid) void this.end('completed')
      }, CELEBRATE_HOLD_MS)
      return
    }
    if (out !== 'done' || seq !== this.playSeq) return
    if (this.heldOffer && !this.ui.getState().stop) {
      void this.releaseOffer()
      return
    }
    this.armHesitation()
  }

  /** The player's view hook: stop / ask_family / confirm_intent arrive as full-screen views. */
  private present(item: Guidance): void {
    const ui = this.ui.getState()
    switch (item.action) {
      case 'stop':
        this.phone.getState().setPayDisabled(true)
        ui.patch({ stop: { guidance: item, chips: item.chips ?? [], origin: 'session' }, confirm: null, tiles: false })
        break
      case 'ask_family':
        ui.patch({
          askFamily: {
            guidance: item,
            approvalId: item.approval_id ?? null,
            status: askFamilyStatus(item),
            contactId: item.contact_id ?? null,
          },
        })
        break
      case 'confirm_intent':
        ui.patch({
          confirm: {
            guidance: item,
            purpose: item.navigate_to ? 'take_me_back' : 'intent',
            intent: item.navigate_to ? null : this.pendingIntent,
            navigateTo: item.navigate_to ?? null,
          },
          tiles: false,
        })
        break
      default:
        break
    }
  }

  // =========================================================================
  // hesitation (8 s, offers help, never times out)
  // =========================================================================

  private clearHesitation(): void {
    window.clearTimeout(this.hesitationTimer)
    this.hesitationTimer = 0
    this.hesitationWanted = false
  }

  /** A line started: pause the hesitation timer. Every line done: restart it if it was due. */
  private onSpeaking(speaking: boolean): void {
    if (speaking) {
      if (this.hesitationTimer) {
        window.clearTimeout(this.hesitationTimer)
        this.hesitationTimer = 0
        this.hesitationWanted = true
      }
      return
    }
    if (this.hesitationWanted) this.armHesitation()
  }

  private hesitationAllowed(): boolean {
    const ui = this.ui.getState()
    return shouldWatchHesitation({
      sessionActive: !!this.sessionId && !this.ending,
      hasTarget: !!this.finger?.target_element_id,
      offered: this.offered,
      modal: hasModal(ui),
      secure: isSecureScreen(this.phone.getState().screen),
      listening: ui.listening !== 'idle',
      speaking: false, // checked separately: a line in progress pauses, it does not cancel
    })
  }

  private armHesitation(): void {
    this.clearHesitation()
    if (!this.hesitationAllowed()) return
    if (this.player.speaking) {
      // Sahay is still talking (e.g. the 1930 line): start counting when the line ends.
      this.hesitationWanted = true
      return
    }
    this.hesitationTimer = window.setTimeout(() => this.onHesitation(), HESITATION_MS)
  }

  private onHesitation(): void {
    this.hesitationTimer = 0
    const sid = this.sessionId
    if (!sid || !this.hesitationAllowed()) return
    this.offered = true
    const tMs = this.elapsed()
    this.enqueue(sid, async () => {
      const res = await api.sessionEvent({ session_id: sid, type: 'hesitation', t_ms: tMs })
      this.applyResponse(sid, res, {})
    })
  }

  // =========================================================================
  // helpers (CONTRACTS section 10.3)
  // =========================================================================

  async helper(h: Helper): Promise<void> {
    const sid = this.sessionId && !this.ending ? this.sessionId : null
    this.clearHesitation()
    switch (h) {
      case 'repeat': {
        // Nothing voiced for this step (a silent L3 point): show her instead of saying nothing.
        if (sid && helperWithFallback('repeat', this.player.hasSomethingToRepeat) === 'show_me') {
          this.sendHelper(sid, 'show_me', {})
          return
        }
        // The identical audio first (no wait for the network), then tell the engine.
        const replay = this.player.replay()
        if (sid) this.sendHelper(sid, 'repeat', { silent: true })
        if ((await replay) === 'done') this.armHesitation()
        return
      }
      case 'slower':
        if (!sid) {
          void this.player.replay({ slow: true })
          return
        }
        if (helperWithFallback('slower', this.player.hasSomethingToRepeat) === 'show_me') {
          this.sendHelper(sid, 'show_me', {})
          return
        }
        // The engine answers with its last items: play them at once (she asked; the hint wait is
        // over) and keep hint_shown, so her next tap is not reported as unprompted.
        this.sendHelper(sid, 'slower', { play: { slow: true, ignoreWait: true }, replay: true })
        return
      case 'show_me':
        if (sid) this.sendHelper(sid, 'show_me', {})
        else void this.player.replay()
        return
      case 'call_family':
        if (sid) this.sendHelper(sid, 'call_family', { silent: true })
        this.callPerson(this.trustedPerson)
        return
      case 'take_me_back':
        if (isSecureScreen(this.phone.getState().screen)) return // hidden on bank.pin anyway
        if (sid) this.sendHelper(sid, 'take_me_back', {})
        else await this.localTakeMeBack()
        return
    }
  }

  private sendHelper(sid: string, helper: Helper, opts: ApplyOptions): void {
    const tMs = this.elapsed()
    const restore = opts.silent ? undefined : this.player.interrupt()
    if (helper === 'take_me_back') this.visualBeforeConfirm = restore ?? null
    this.enqueue(sid, async () => {
      const res = await api.sessionEvent({ session_id: sid, type: 'helper', helper, t_ms: tMs })
      this.applyResponse(sid, res, { ...opts, restore })
    })
  }

  /** Outside a session: the same confirm the backend would send, navigate_to home.main. */
  private async localTakeMeBack(): Promise<void> {
    const line = await this.resolveLine('rescue_take_me_back')
    const g: Guidance = {
      action: 'confirm_intent',
      hint_level: 0,
      wait_ms_before_hint: 0,
      navigate_to: 'home.main',
      line_id: line?.line_id ?? null,
      audio_url: line?.audio_url ?? null,
      clip_url: line?.clip_url ?? null,
      subtitle_en: line?.subtitle_en ?? null,
    }
    this.pendingIntent = null
    void this.player.play([g])
  }

  /**
   * Open a voice call to a family member (a local navigation; the call can be ended as usual).
   * Unknown person: open her family list (the star) instead of guessing who to ring.
   */
  private callPerson(contactId: Slug | null): void {
    this.player.interrupt()
    const target = callFamilyTarget(contactId)
    this.phone.getState().navigate(target.screen, target.params, { history: 'push' })
  }

  // =========================================================================
  // confirm (tick / cross), picture tiles, STOP buttons
  // =========================================================================

  confirmYes(): void {
    const c = this.ui.getState().confirm
    if (!c) return
    this.ui.getState().patch({ confirm: null })
    this.player.cancelPlayback()
    this.visualBeforeConfirm = null
    if (c.purpose === 'take_me_back') {
      this.takeMeBack(c.navigateTo ?? 'home.main')
      return
    }
    if (c.purpose === 'offer') {
      if (c.intent) void this.startFromOffer(c.intent)
      return
    }
    if (c.intent) void this.start(c.intent)
  }

  /** Tick on an answer offer: a STOP-ed session ends as stopped first, then the new task starts. */
  private async startFromOffer(intent: StartIntent): Promise<void> {
    if (this.sessionId && !this.ending) await this.end(this.leaveScreen ? 'stopped' : 'abandoned')
    await this.start(intent)
  }

  /** Show an answer offer: big picture + tick / cross (no words), and say its line. */
  private async presentOffer(g: Guidance): Promise<void> {
    const intent = offerAnswerIntent(g, this.trustedPerson)
    if (!intent) return
    if (intent.task_id === 'stop_switch' && this.phone.getState().stopSwitchOn) return // already on
    const ui = this.ui.getState()
    if (ui.stop || ui.confirm || ui.tiles) return
    this.clearHesitation()
    this.pendingIntent = null
    ui.patch({ confirm: { guidance: g, purpose: 'offer', intent, navigateTo: null } })
    void this.player.say(g)
  }

  /** Present the held offer now (after the STOP closed, or after the response finished playing). */
  private async releaseOffer(): Promise<void> {
    const held = this.heldOffer
    this.heldOffer = null
    if (!held) return
    if (held !== 'stop_switch') return this.presentOffer(held)
    const line = await this.resolveLine(STOP_SWITCH_OFFER_LINE)
    if (!line) return
    await this.presentOffer({
      action: 'offer',
      hint_level: 0,
      wait_ms_before_hint: 0,
      line_id: line.line_id,
      audio_url: line.audio_url ?? null,
      clip_url: line.clip_url ?? null,
      subtitle_en: line.subtitle_en ?? null,
    })
  }

  confirmNo(): void {
    const c = this.ui.getState().confirm
    this.ui.getState().patch({ confirm: null })
    this.pendingIntent = null
    this.player.cancelPlayback()
    if (c?.purpose === 'take_me_back' && this.visualBeforeConfirm) this.player.restore(this.visualBeforeConfirm)
    this.visualBeforeConfirm = null
    this.armHesitation()
  }

  /**
   * The one pre-scripted navigation she confirmed. navigate() replaces the whole location, so a
   * ringing call is ended by the same move; the screen handler then sends the `screen` event.
   */
  private takeMeBack(screen: ScreenId): void {
    const p = this.phone.getState()
    this.player.interrupt()
    if (p.screen === screen) {
      if (this.sessionId && !this.ending) this.postScreen(this.sessionId)
      return
    }
    p.navigate(screen)
  }

  chooseTile(id: string): void {
    const tile = TILES.find((t) => t.id === id)
    this.ui.getState().patch({ tiles: false })
    this.player.cancelPlayback()
    if (!tile) return
    const intent = tileIntent(tile)
    if (intent) void this.start(intent)
    else void this.helper('take_me_back')
  }

  closeTiles(): void {
    this.ui.getState().patch({ tiles: false })
    this.player.cancelPlayback()
    this.armHesitation()
  }

  private async showTiles(g?: Guidance | null): Promise<void> {
    this.ui.getState().patch({ tiles: true, confirm: null })
    if (g && (g.audio_url || g.clip_url || g.subtitle_en)) {
      void this.player.say(g)
      return
    }
    const line = await this.resolveLine('confirm_not_understood')
    if (line && this.ui.getState().tiles) void this.player.say(line)
  }

  stopCallFamily(): void {
    const stop = this.ui.getState().stop
    const contact = stop?.guidance.contact_id ?? this.trustedPerson
    // The family call comes first; the Stop Switch offer is not asked over a ringing call.
    this.heldOffer = null
    this.ui.getState().patch({ stop: null })
    this.callPerson(contact)
  }

  async stopCall1930(): Promise<void> {
    const line = await this.resolveLine('stop_call_1930')
    if (line) void this.player.say(line)
  }

  /** Close the STOP view; the STOP stays final (Pay stays inert). Then ask any held offer. */
  stopClose(): void {
    this.ui.getState().patch({ stop: null })
    this.player.cancelPlayback()
    if (this.heldOffer) void this.releaseOffer()
  }

  /** Lines played outside guidance come from GET /voice/lines (never a path built from an id). */
  private async resolveLine(lineId: string): Promise<ResolvedLine | null> {
    const elder = this.elderId
    const key = `${elder}:${lineId}`
    const hit = this.lineCache.get(key)
    if (hit) return hit
    try {
      const res = await api.voiceLines(elder, [lineId])
      const line = res.lines.find((l) => l.requested_id === lineId) ?? res.lines[0] ?? null
      if (line) this.lineCache.set(key, line)
      return line
    } catch (err) {
      this.fail(err)
      return null
    }
  }

  // =========================================================================
  // voice in
  // =========================================================================

  private micPhase(): MicPhase {
    const listening = this.ui.getState().listening
    if (listening === 'recording' && this.micStarting) return 'starting'
    return listening
  }

  /**
   * Mic button: first press records, second press (or 25 s) sends. EVERY press plays its filler
   * chime at once (start / stop), before any await. A press while the browser is still opening
   * the microphone cancels it (the recorder must never start unobserved and stay open).
   */
  async micPress(): Promise<void> {
    const plan = micPressPlan(this.micPhase())
    if (plan.chime) chime(plan.chime)
    switch (plan.action) {
      case 'ignore':
        return
      case 'stop_and_send':
        return this.micStop(false)
      case 'cancel_start':
        this.micStarting = false
        this.mic.cancel()
        this.ui.getState().patch({ listening: 'idle' })
        void this.showTiles()
        return
      case 'start':
        break
    }
    this.player.interrupt()
    this.clearHesitation()
    this.micStarting = true
    this.ui.getState().patch({ listening: 'recording', tiles: false })
    try {
      const started = await this.mic.start(() => this.onMicAutoStop())
      if (!started) return // cancelled while the mic was opening (second press, reset)
      this.micStarting = false
    } catch (err) {
      this.micStarting = false
      this.ui.getState().patch({ listening: 'idle' })
      this.fail(err)
      void this.showTiles()
    }
  }

  /** The 25 s cap: send if she is recording; otherwise just release the microphone. */
  private onMicAutoStop(): void {
    if (micAutoStopPlan(this.micPhase()) === 'stop_and_send') void this.micStop()
    else this.mic.cancel()
  }

  private async micStop(playChime = true): Promise<void> {
    if (this.ui.getState().listening !== 'recording') {
      this.mic.cancel() // never leave a recorder running behind the UI's back
      return
    }
    // The filler sound for the wait on speech-to-text and intent (AGENTS 7), before any await.
    if (playChime) chime('stop')
    this.ui.getState().patch({ listening: 'thinking' })
    const blob = await this.mic.stop()
    if (!blob) {
      this.ui.getState().patch({ listening: 'idle' })
      void this.showTiles()
      return
    }
    try {
      const res = await api.voiceIntent(blob, this.elderId, this.phone.getState().language)
      this.ui.getState().patch({ listening: 'idle' })
      this.handleVoice(res)
    } catch (err) {
      this.ui.getState().patch({ listening: 'idle' })
      this.fail(err)
      void this.showTiles()
    }
  }

  /** Director "pretend she said…": the same path as the microphone, minus speech. */
  async pretend(text: string): Promise<void> {
    this.player.interrupt()
    this.ui.getState().patch({ listening: 'thinking' })
    try {
      const res = await api.voiceIntentText({ elder_id: this.elderId, text })
      this.ui.getState().patch({ listening: 'idle' })
      this.handleVoice(res)
    } catch (err) {
      this.ui.getState().patch({ listening: 'idle' })
      this.fail(err)
      void this.showTiles()
    }
  }

  /** Every intent is confirmed with a photo + tick/cross; the transcript is never read back. */
  handleVoice(res: VoiceIntentResponse): void {
    this.ui.getState().patch({ lastIntent: res })
    const outcome = interpretVoice(res)
    if (outcome.kind === 'tiles') {
      void this.showTiles(res.guidance)
      return
    }
    if (outcome.kind === 'ack') {
      if (res.guidance) void this.player.play([res.guidance])
      return
    }
    if (outcome.kind === 'lost') {
      if (this.sessionId && !this.ending) {
        void this.helper('take_me_back')
        return
      }
      const g = res.guidance
      if (!g) {
        void this.localTakeMeBack()
        return
      }
      this.pendingIntent = null
      void this.player.play([{ ...g, navigate_to: g.navigate_to ?? 'home.main' }])
      return
    }
    this.pendingIntent = outcome.intent
    if (res.guidance) void this.player.play([res.guidance])
  }

  // =========================================================================
  // safety outside a send_money session (CONTRACTS section 11)
  // =========================================================================

  private async checkMessage(): Promise<void> {
    const s = this.phone.getState()
    const thread = selectOpenThread(s)
    if (!thread) return
    const demo = this.demoValues()
    try {
      const res = await api.safetyCheck({
        elder_id: demo.elder_id,
        kind: 'message',
        thread_id: thread.thread_id,
        message_text: thread.text,
        memory: demo.memory,
        day: demo.day,
      })
      this.applyTrace(res.memory_trace)
      if (res.decision === 'stop') {
        this.stoppedThreads.add(thread.thread_id)
        this.presentStop(res, 'message')
      }
    } catch (err) {
      this.fail(err)
    }
  }

  /**
   * kind:'payment' check for the bank.review that just opened outside the engine's review_pay:
   * a pay link (any session), or an ordinary Send -> payee -> amount review outside a send_money
   * session. Pay stays inert until the answer is `allow` (or the family approves); the backend's
   * STOP-flagged payee registry applies here too (invariant 8).
   */
  private async checkPayment(): Promise<void> {
    const p = this.phone.getState()
    const seq = ++this.reviewSeq
    p.setPayDisabled(true)
    const fields = paymentCheckFields(p.params)
    if (!fields) return // nothing checkable: Pay stays inert
    const thread = fields.thread_id ? (p.inbox.find((m) => m.thread_id === fields.thread_id) ?? null) : null
    const demo = this.demoValues()
    try {
      const res = await api.safetyCheck({
        elder_id: demo.elder_id,
        kind: 'payment',
        payee_contact_id: fields.payee_contact_id,
        payee_masked: fields.payee_masked,
        amount: fields.amount,
        thread_id: fields.thread_id,
        message_text: thread?.text ?? null,
        memory: demo.memory,
        day: demo.day,
      })
      this.applyTrace(res.memory_trace)
      // Still the same review? (She may have left, or opened another one, meanwhile.)
      const current = seq === this.reviewSeq && this.phone.getState().screen === 'bank.review'
      if (res.decision === 'stop') {
        if (fields.thread_id) this.stoppedThreads.add(fields.thread_id)
        this.presentStop(res, 'payment') // a STOP is shown even if she already left the review
      } else if (res.decision === 'needs_approval') {
        if (!current) return
        const g = res.guidance ?? this.fallbackItem('ask_family', res)
        const status = askFamilyStatus(g)
        this.ui.getState().patch({
          askFamily: { guidance: g, approvalId: res.approval_id ?? null, status, contactId: g.contact_id ?? null },
        })
        void this.player.say(g)
        if (status === 'pending' && res.approval_id) this.startPolling(res.approval_id, 'local')
      } else if (current && !(fields.thread_id && this.stoppedThreads.has(fields.thread_id))) {
        this.phone.getState().setPayDisabled(false)
      }
    } catch (err) {
      this.fail(err) // no answer: Pay stays inert
    }
  }

  private fallbackItem(action: 'stop' | 'ask_family', res: SafetyCheckResponse): Guidance {
    return {
      action,
      hint_level: 0,
      wait_ms_before_hint: 0,
      chips: res.chips ?? [],
      contact_id: this.trustedPerson,
      approval_id: res.approval_id ?? null,
    }
  }

  private presentStop(res: SafetyCheckResponse, origin: 'message' | 'payment'): void {
    const g = res.guidance ?? this.fallbackItem('stop', res)
    const chips = g.chips?.length ? g.chips : (res.chips ?? [])
    this.phone.getState().setPayDisabled(true)
    this.player.interrupt()
    this.ui.getState().patch({ stop: { guidance: g, chips, origin }, confirm: null, tiles: false })
    // CONTRACTS section 11: with FEATURE_STOP_SWITCH a STOP is followed by the Stop Switch offer.
    // /safety/check carries one guidance item only, so for an SMS / pay-link STOP the phone asks
    // it itself (from the stop_switch_offer line) once the STOP is closed.
    if (offersStopSwitchAfterStop(this.ui.getState().flags, this.phone.getState().stopSwitchOn)) {
      this.heldOffer = 'stop_switch'
    }
    void this.player.say(g)
  }

  // =========================================================================
  // family approval polling (every 2 s)
  // =========================================================================

  private startPolling(approvalId: string, origin: Poll['origin']): void {
    if (this.poll?.id === approvalId) return
    this.stopPolling()
    this.poll = { id: approvalId, origin, timer: window.setTimeout(() => void this.pollOnce(approvalId), APPROVAL_POLL_MS) }
  }

  private stopPolling(): void {
    if (this.poll) window.clearTimeout(this.poll.timer)
    this.poll = null
  }

  private async pollOnce(approvalId: string): Promise<void> {
    const poll = this.poll
    if (!poll || poll.id !== approvalId) return
    const again = () => {
      if (this.poll === poll) poll.timer = window.setTimeout(() => void this.pollOnce(approvalId), APPROVAL_POLL_MS)
    }
    let status: ApprovalState
    let guidance: Guidance | null | undefined
    try {
      const st = await api.approvalStatus(approvalId)
      status = st.status
      guidance = st.guidance
    } catch (err) {
      this.fail(err)
      again()
      return
    }
    if (this.poll !== poll) return
    const ui = this.ui.getState()
    if (status === 'pending') {
      again()
      return
    }
    this.stopPolling()
    if (status === 'approved') {
      ui.patch({ askFamily: null })
      if (poll.origin === 'session') {
        // Re-send the bank.review screen event; the engine answers praise + point at Pay, and only
        // that point unlocks Pay (line ~576). If a STOP flagged this payee after the approval, the
        // backend answers with a stop item instead (invariant 8), so Pay is never unlocked here.
        // ApprovalStatus.guidance is NOT played here (CONTRACTS section 10.1, review_pay).
        const sid = this.sessionId
        if (sid && !this.ending && this.phone.getState().screen === 'bank.review') this.postScreen(sid)
      } else {
        // Outside a session there is no engine: the approved local check is the only gate.
        this.phone.getState().setPayDisabled(false)
        if (guidance) void this.player.say(guidance)
      }
      return
    }
    // declined / expired: final for this payee and amount; Pay stays inert.
    const cur = ui.askFamily
    if (cur) ui.patch({ askFamily: { ...cur, status, guidance: guidance ?? cur.guidance } })
    if (guidance) void this.player.say(guidance)
    if (poll.origin === 'session' && this.sessionId) this.leaveScreen = 'bank.review'
  }

  // =========================================================================

  private fail(err: unknown): void {
    const msg = errorText(err)
    console.warn('sahay:', msg)
    this.ui.getState().patch({ error: msg })
  }
}

/** One controller per phone store. */
const controllers = new WeakMap<PhoneStoreApi, SessionController>()

export function controllerFor(store: PhoneStoreApi): SessionController {
  let c = controllers.get(store)
  if (!c) {
    c = new SessionController(store)
    controllers.set(store, c)
  }
  return c
}

/** The controller of the app's phone. */
export const controller: SessionController = controllerFor(phoneStore)
