/**
 * Pure helpers for the session controller and the guidance player (no DOM, no React, no fetch).
 *
 * Why separate: the frontend has no test runner, so every decision that can be wrong without a
 * browser (soft lock, hint timing, which tap counts as "hint shown", which screen needs a safety
 * check, what a voice result means) lives here and is asserted by session/selfcheck.ts.
 */
import {
  SOFT_LOCK_ALWAYS_ALLOWED,
  type Action,
  type DemoState,
  type ElementId,
  type ElementRef,
  type Guidance,
  type MemoryTrace,
  type ScreenId,
  type Slug,
  type TaskId,
  type VoiceIntentResponse,
} from '../contracts'

// ---------------------------------------------------------------------------
// timings (CONTRACTS sections 5, 6, 13)
// ---------------------------------------------------------------------------

/** Subtitle-only items stay up about 60 ms per character, at least 1.6 s. */
export const SUBTITLE_MS_PER_CHAR = 60
export const SUBTITLE_MIN_MS = 1600
/** "Slower": pause between chunks (never a slower voice). */
export const SLOW_PAUSE_MS = 900
/** Confetti stays up this long after the celebrate line before the session ends. */
export const CELEBRATE_HOLD_MS = 2500
/** Approval polling interval (GET /approval/{id}). */
export const APPROVAL_POLL_MS = 2000

export function subtitleHoldMs(text: string | null | undefined): number {
  const n = (text ?? '').trim().length
  return n === 0 ? 0 : Math.max(SUBTITLE_MIN_MS, SUBTITLE_MS_PER_CHAR * n)
}

/** Split a subtitle into short chunks for "slower" (sentence ends, then commas for long ones). */
export function splitSentences(text: string | null | undefined): string[] {
  const t = (text ?? '').trim()
  if (!t) return []
  return t
    .split(/(?<=[.!?])\s+/)
    .map((s) => s.trim())
    .filter(Boolean)
}

// ---------------------------------------------------------------------------
// element refs and soft lock
// ---------------------------------------------------------------------------

/**
 * Does an element ref (CONTRACTS section 1) match a concrete id? A `*` segment matches one
 * segment; a TRAILING `*` matches one or more (so `nav.*` covers `nav.btn.back`); a `{slot}`
 * segment matches one segment (guidance normally arrives with slots filled already).
 */
export function refMatches(ref: ElementRef, id: ElementId): boolean {
  const r = ref.split('.')
  const s = id.split('.')
  const trailing = r[r.length - 1] === '*'
  if (trailing ? s.length < r.length : s.length !== r.length) return false
  for (let i = 0; i < r.length; i++) {
    const seg = r[i]
    if (seg === '*' || /^\{[a-z_]+\}$/.test(seg)) continue
    if (seg !== s[i]) return false
  }
  return true
}

/**
 * Soft lock (CONTRACTS section 6): with `soft_lock` on, only the target, the step's `allowed`
 * refs, SOFT_LOCK_ALWAYS_ALLOWED (`nav.*`, `call.btn.end`, `sahay.*`) and any `*.cancel` work.
 * `lock` = the guidance item that currently holds the finger (null = no lock).
 */
export function lockAllows(lock: Guidance | null | undefined, id: ElementId): boolean {
  if (!lock || !lock.soft_lock) return true
  if (lock.target_element_id && refMatches(lock.target_element_id, id)) return true
  if ((lock.allowed ?? []).some((r) => refMatches(r, id))) return true
  if (SOFT_LOCK_ALWAYS_ALLOWED.some((r) => refMatches(r, id))) return true
  return id.endsWith('.cancel')
}

/** Actions that put a finger (or pulse) on a target. */
export const FINGER_ACTIONS: readonly Action[] = ['point', 'warn', 'correct']
/** Actions after which no step is being pointed at any more. */
export const TERMINAL_ACTIONS: readonly Action[] = ['celebrate', 'stop', 'ask_family', 'blind']

/**
 * The item that holds the finger after a response: the last point/warn/correct with a target.
 * An empty response (a neutral tap) keeps the previous one; a terminal item (celebrate, stop,
 * ask_family, blind) clears it; anything else (offer, praise-only, confirm) keeps it.
 */
export function nextFingerItem(prev: Guidance | null, items: readonly Guidance[]): Guidance | null {
  let found: Guidance | null = null
  let terminal = false
  for (const g of items) {
    if (FINGER_ACTIONS.includes(g.action) && g.target_element_id) {
      found = g
      terminal = false
    } else if (TERMINAL_ACTIONS.includes(g.action)) {
      found = null
      terminal = true
    }
  }
  if (found) return found
  return terminal ? null : prev
}

/** Does this response bring a NEW finger item (so "hint shown" and the hesitation offer reset)? */
export function bringsNewPoint(items: readonly Guidance[]): boolean {
  return items.some((g) => FINGER_ACTIONS.includes(g.action) && !!g.target_element_id)
}

/**
 * Does showing this item count as "the hint appeared" for the next tap's `hint_shown`?
 * A point, a correct and an offer do. A `warn` does not: the Day-12 pre-warning must still let
 * her finish "alone" (DEMO_SCRIPT beat 3: every tap is sent with hint_shown false).
 */
export function countsAsHint(action: Action): boolean {
  return action === 'point' || action === 'correct' || action === 'offer'
}

/**
 * How long to wait before showing a finger item's spotlight, finger and line.
 * null = silent (L3): nothing appears unless she asks or hesitates. Non-finger actions: 0.
 */
export function hintDelayMs(g: Guidance, opts: { ignoreWait?: boolean } = {}): number | null {
  if (!FINGER_ACTIONS.includes(g.action)) return 0
  const w = g.wait_ms_before_hint
  if (w === null || w === undefined) return null
  // A replay she asked for ("slower") shows the hint at once: she already waited for it once.
  if (opts.ignoreWait) return 0
  return Math.max(0, w)
}

export interface HintState {
  /** had the current point's finger/line appeared? (the next tap's hint_shown) */
  hintShown: boolean
  /** has the hesitation offer been made for the current point? */
  offered: boolean
}

/**
 * Hint state after a response is absorbed. A NEW finger item resets both; a replay of the same
 * items ("slower") does not, so a tap after asking for help is never reported as unprompted.
 */
export function hintStateAfter(prev: HintState, items: readonly Guidance[], replay: boolean): HintState {
  if (replay || !bringsNewPoint(items)) return prev
  return { hintShown: false, offered: false }
}

/**
 * Does play(items) start a new "repeat" memory? Every non-empty response does, a silent L3 point
 * too, so "repeat" never says an older step's line about a button that is no longer the target.
 */
export function resetsRepeat(items: readonly Guidance[], muteAudio: boolean): boolean {
  return items.length > 0 && !muteAudio
}

/**
 * "repeat" / "slower" with nothing voiced for the current step (a silent L3 point): there is no
 * identical audio to replay, so the phone asks for "show me" (one rung more help) instead.
 */
export function helperWithFallback(h: 'repeat' | 'slower', hasSomethingToRepeat: boolean): 'repeat' | 'slower' | 'show_me' {
  return hasSomethingToRepeat ? h : 'show_me'
}

/**
 * The `hint_shown` a tap event carries: always an explicit boolean (a missing field would let the
 * engine count a `warn` as a shown hint and take away her unprompted credit).
 */
export function tapHintShown(hintShown: boolean | null | undefined): boolean {
  return hintShown === true
}

/** Has this item anything to say? (line, audio, clip or subtitle) */
export function isVoiced(p: Playable): boolean {
  return !!(p.clip_url || p.audio_url || (p.subtitle_en && p.subtitle_en.trim()))
}

// ---------------------------------------------------------------------------
// audio choice (CONTRACTS section 13: clip -> mp3 -> subtitle only)
// ---------------------------------------------------------------------------

/** Anything with the audio fields of a Guidance or a ResolvedLine. */
export interface Playable {
  line_id?: string | null
  audio_url?: string | null
  clip_url?: string | null
  subtitle_en?: string | null
}

export type AudioKind = 'clip' | 'mp3'

/** Audio sources to try, in order. Never built from a line_id: only URLs the backend sent. */
export function audioChoices(p: Playable): { kind: AudioKind; url: string }[] {
  const out: { kind: AudioKind; url: string }[] = []
  if (p.clip_url) out.push({ kind: 'clip', url: p.clip_url })
  if (p.audio_url) out.push({ kind: 'mp3', url: p.audio_url })
  return out
}

// ---------------------------------------------------------------------------
// hesitation (CONTRACTS section 5: offers help, never times out)
// ---------------------------------------------------------------------------

export interface HesitationInput {
  sessionActive: boolean
  /** the current finger item has a target */
  hasTarget: boolean
  /** an offer was already made for this point */
  offered: boolean
  /** a full-screen Sahay view (confirm, tiles, STOP, ask family, celebrate) is up */
  modal: boolean
  /** the phone is on a secure screen (no taps are reported there) */
  secure: boolean
  /** the microphone is recording or the intent is being understood */
  listening: boolean
  /** a Sahay line is playing (guidance, the 1930 line, "not understood"): the timer is paused */
  speaking: boolean
}

/**
 * Should the 8 s hesitation timer run? Only one offer per point, and never while Sahay is still
 * talking (she is listening, not hesitating); the timer restarts once the line has finished.
 */
export function shouldWatchHesitation(h: HesitationInput): boolean {
  return h.sessionActive && h.hasTarget && !h.offered && !h.modal && !h.secure && !h.listening && !h.speaking
}

// ---------------------------------------------------------------------------
// safety checks outside a session (CONTRACTS section 11)
// ---------------------------------------------------------------------------

/** A message thread just opened (or a different one replaced it): run the message check. */
export function opensMessageThread(
  prev: { screen: ScreenId; thread?: Slug | null },
  next: { screen: ScreenId; thread?: Slug | null },
): boolean {
  if (next.screen !== 'messages.thread' || !next.thread) return false
  return prev.screen !== 'messages.thread' || prev.thread !== next.thread
}

/** bank.review just opened from an SMS pay link: run the payment check, Pay inert meanwhile. */
export function opensPaylinkReview(
  prev: { screen: ScreenId },
  next: { screen: ScreenId; paylinkThread?: Slug | null },
): boolean {
  return next.screen === 'bank.review' && !!next.paylinkThread && prev.screen !== 'bank.review'
}

/**
 * Does the frontend run the payment check for an ORDINARY bank.review (Send -> payee -> amount)?
 * Inside a send_money session the engine runs the rules at review_pay: never double-check.
 * Everywhere else (no session, a video_call session, ...) the frontend must, or Pay would be live
 * without any rule having run (invariant 8). Message threads and pay links are always checked
 * by the frontend, whatever the session (see reviewCheckFor).
 */
export function frontendRunsSafety(sessionTask: TaskId | null): boolean {
  return sessionTask !== 'send_money'
}

/**
 * Which frontend payment check a newly opened bank.review needs (CONTRACTS section 11):
 * 'paylink' = opened from an SMS pay link (always: its payee is the link's, never the session's),
 * 'payment' = an ordinary review outside a send_money session, null = none (not a fresh review,
 * or the engine checks it at review_pay). Pay is inert meanwhile (the store makes every fresh
 * bank.review start inert).
 */
export function reviewCheckFor(
  prev: { screen: ScreenId },
  next: { screen: ScreenId; paylinkThread?: Slug | null },
  sessionTask: TaskId | null,
): 'paylink' | 'payment' | null {
  if (next.screen !== 'bank.review' || prev.screen === 'bank.review') return null
  if (next.paylinkThread) return 'paylink'
  return frontendRunsSafety(sessionTask) ? 'payment' : null
}

/**
 * The frontend safety checks a screen change triggers (CONTRACTS section 11). The message check
 * runs whenever a thread opens, in EVERY session (a send_money session too: the engine only
 * checks payments); the payment check follows reviewCheckFor.
 */
export function frontendSafetyChecks(
  prev: { screen: ScreenId; thread?: Slug | null },
  next: { screen: ScreenId; thread?: Slug | null; paylinkThread?: Slug | null },
  sessionTask: TaskId | null,
): { message: boolean; review: 'paylink' | 'payment' | null } {
  return {
    message: opensMessageThread(prev, next),
    review: reviewCheckFor(prev, next, sessionTask),
  }
}

/** What bank.review shows (PhoneParams, structurally). */
export interface ReviewParams {
  contact_id?: Slug | null
  payee_masked?: string | null
  amount?: string | null
  paylink?: { thread_id: Slug; payee_masked: string; amount: number } | null
}

export interface PaymentCheckFields {
  payee_contact_id: Slug
  payee_masked: string | null
  amount: number | null
  thread_id: Slug | null
}

/**
 * The payee / amount fields of a kind:'payment' /safety/check for the review on screen.
 * A pay link uses the link's payee and amount (+ its thread, so the SMS rules fire again); an
 * ordinary review uses the payee photo and typed amount. null = nothing checkable (Pay stays inert).
 * `payee_masked` is sent only with the "new" payee (the contract wants both or neither).
 */
export function paymentCheckFields(params: ReviewParams): PaymentCheckFields | null {
  const link = params.paylink
  if (link) return { payee_contact_id: NEW_PAYEE, payee_masked: link.payee_masked, amount: link.amount, thread_id: link.thread_id }
  const contact = params.contact_id
  if (!contact) return null
  const typed = Number(params.amount ?? '')
  const amount = Number.isFinite(typed) && typed > 0 ? typed : null
  if (contact === NEW_PAYEE) {
    if (!params.payee_masked) return null
    return { payee_contact_id: NEW_PAYEE, payee_masked: params.payee_masked, amount, thread_id: null }
  }
  return { payee_contact_id: contact, payee_masked: null, amount, thread_id: null }
}

/** A response item that makes Pay usable (the engine pointed at Pay = allow or approved). */
export function enablesPay(g: Guidance): boolean {
  return (g.action === 'point' || g.action === 'warn') && g.target_element_id === 'bank.review.pay'
}

/**
 * May an engine item lift the Pay lock right now? Never on a replay ("slower" re-sends old items,
 * which must not undo a later STOP) and never on a pay-link review (the engine checks the
 * session's payee, not the link's: only the frontend pay-link check may allow that payment).
 */
export function engineMayEnablePay(g: Guidance, ctx: { replay: boolean; paylinkReview: boolean }): boolean {
  return enablesPay(g) && !ctx.replay && !ctx.paylinkReview
}

export const APPROVAL_DECLINED_LINE = 'approval_declined'

/**
 * An ask_family item's status. Every ask_family item carries its approval_id, the final
 * "family said no" one too, so the LINE decides: approval_declined* = declined (final: no polling,
 * Pay inert, the session ends as stopped when she leaves); otherwise pending (poll the approval).
 * No approval id at all = nothing to wait for = declined.
 */
export function askFamilyStatus(g: Pick<Guidance, 'line_id' | 'approval_id'>): 'pending' | 'declined' {
  if (lineBase(g.line_id) === APPROVAL_DECLINED_LINE) return 'declined'
  return g.approval_id ? 'pending' : 'declined'
}

/** Mic button phases ('starting' = pressed, waiting for the browser to open the microphone). */
export type MicPhase = 'idle' | 'starting' | 'recording' | 'thinking'
export type MicPressAction = 'start' | 'cancel_start' | 'stop_and_send' | 'ignore'

/**
 * What one mic press does, and the filler sound it plays at once (AGENTS 7: a filler sound within
 * 300 ms of EVERY mic press). A press while the mic is still opening cancels it (otherwise the
 * recorder would start later and never be stopped).
 */
export function micPressPlan(phase: MicPhase): { action: MicPressAction; chime: 'start' | 'stop' | null } {
  switch (phase) {
    case 'idle':
      return { action: 'start', chime: 'start' }
    case 'starting':
      return { action: 'cancel_start', chime: 'stop' }
    case 'recording':
      return { action: 'stop_and_send', chime: 'stop' }
    default:
      return { action: 'ignore', chime: null }
  }
}

/** The 25 s cap fired: send if she is recording, otherwise just release the microphone. */
export function micAutoStopPlan(phase: MicPhase): 'stop_and_send' | 'release' {
  return phase === 'recording' ? 'stop_and_send' : 'release'
}

/**
 * Is the English subtitle drawn on the phone? When the judge toggle is on, or when the line has
 * no audio at all (the last rung of the speech-out ladder: clip -> mp3 -> subtitles only), so a
 * line is never silent AND invisible. `voice` null with a subtitle = the subtitle-only rung.
 */
export function showSubtitle(toggleOn: boolean, text: string | null | undefined, voice: 'clip' | 'sahay' | null): boolean {
  if (!text || !text.trim()) return false
  return toggleOn || voice === null
}

/** A response item that keeps Pay inert (STOP is final; ask_family waits for the family). */
export function disablesPay(g: Guidance): boolean {
  return g.action === 'stop' || g.action === 'ask_family'
}

// ---------------------------------------------------------------------------
// people, places, intents
// ---------------------------------------------------------------------------

/**
 * The elder's trusted person, from DemoState.trusted_person (data/personas/family.json, served by
 * GET/POST /demo/state). null when unknown: callers then never guess a person (see
 * callFamilyTarget). STOP / ask_family use the backend's own `contact_id` first.
 */
export function trustedPersonFor(demo: Pick<DemoState, 'trusted_person'> | null | undefined): Slug | null {
  return demo?.trusted_person || null
}

/**
 * Where "call family" goes: a voice call to the trusted person, or (unknown person) her family
 * list (the star) so she picks the face herself. Never a guessed person.
 */
export function callFamilyTarget(person: Slug | null | undefined): { screen: ScreenId; params: { contact_id?: Slug } } {
  if (person && person !== NEW_PAYEE) return { screen: 'call.voice.ringing', params: { contact_id: person } }
  return { screen: 'phone.favourites', params: {} }
}

const NEW_PAYEE = 'new'

// ---------------------------------------------------------------------------
// offers that need a tick / cross answer (practice_ready, stop_switch_offer)
// ---------------------------------------------------------------------------

/** "practice_ready__chinna" -> "practice_ready" (CONTRACTS section 1 line-id variants). */
export function lineBase(lineId: string | null | undefined): string {
  return (lineId ?? '').split('__')[0]
}

/** The amount the practice_ready line promises ("send a real 10 rupees", voice_lines.csv). */
export const PRACTICE_READY_AMOUNT = 10
export const PRACTICE_READY_LINE = 'practice_ready'
export const STOP_SWITCH_OFFER_LINE = 'stop_switch_offer'

/** An `offer` with no target that asks a yes/no question (answered with tick / cross). */
export function isAnswerOffer(g: Guidance): boolean {
  if (g.action !== 'offer' || g.target_element_id) return false
  const base = lineBase(g.line_id)
  return base === PRACTICE_READY_LINE || base === STOP_SWITCH_OFFER_LINE
}

/**
 * What the tick starts for an answer offer (null = nothing to start, e.g. no trusted person).
 * practice_ready: a REAL send_money of ₹10 to the person the line names (never practice money).
 * stop_switch_offer: the stop_switch task (no contact).
 */
export function offerAnswerIntent(g: Guidance, trusted: Slug | null | undefined): StartIntent | null {
  if (!isAnswerOffer(g)) return null
  const base = lineBase(g.line_id)
  if (base === STOP_SWITCH_OFFER_LINE) return { task_id: 'stop_switch' }
  const contact = g.contact_id || trusted || null
  if (!contact || contact === NEW_PAYEE) return null
  return { task_id: 'send_money', contact_id: contact, amount: PRACTICE_READY_AMOUNT, practice: false }
}

/** Split a response into what plays now and the answer offers held for a tick/cross card. */
export function splitAnswerOffers(items: readonly Guidance[]): { play: Guidance[]; offers: Guidance[] } {
  const play: Guidance[] = []
  const offers: Guidance[] = []
  for (const g of items) (isAnswerOffer(g) ? offers : play).push(g)
  return { play, offers }
}

/**
 * After a STOP outside a session (SMS or pay link), should the phone offer the Stop Switch?
 * Only with FEATURE_STOP_SWITCH on and the switch still off. (Inside a session the engine sends
 * the stop_switch_offer item itself.)
 */
export function offersStopSwitchAfterStop(flags: Record<string, boolean> | null | undefined, stopSwitchOn: boolean): boolean {
  return !!flags?.FEATURE_STOP_SWITCH && !stopSwitchOn
}

// ---------------------------------------------------------------------------
// memory badge (one source of truth)
// ---------------------------------------------------------------------------

/**
 * "memory offline" = Hindsight was unreachable and the cached scoreboard was used. The last
 * guidance's memory_trace wins (it is the newest observation); before any guidance, the demo
 * state's source. Fake mode is NOT offline (its source is "hindsight").
 */
export function memoryOffline(
  trace: Pick<MemoryTrace, 'source'> | null | undefined,
  demo: Pick<DemoState, 'source'> | null | undefined,
): boolean {
  if (trace) return trace.source === 'cache'
  return demo?.source === 'cache'
}

/** Picture for a place (take-me-back confirm): an icon name the overlay knows how to draw. */
export type PlaceIcon = 'house' | 'star' | 'keypad' | 'clock' | 'bank' | 'envelope' | 'chat' | 'person' | 'handset'

export function placeIcon(screen: ScreenId | null | undefined): PlaceIcon {
  if (!screen || screen === 'home.main') return 'house'
  if (screen === 'phone.favourites') return 'star'
  if (screen === 'phone.keypad') return 'keypad'
  if (screen === 'phone.recents') return 'clock'
  if (screen === 'phone.contact') return 'person'
  if (screen.startsWith('bank.')) return 'bank'
  if (screen.startsWith('messages.')) return 'envelope'
  if (screen.startsWith('chat.')) return 'chat'
  if (screen.startsWith('call.')) return 'handset'
  return 'house'
}

/** What the controller starts (CONTRACTS SessionStartRequest minus elder/day/memory). */
export interface StartIntent {
  task_id: TaskId
  contact_id?: Slug | null
  amount?: number | null
  payee_masked?: string | null
  practice?: boolean
}

export type VoiceOutcome =
  | { kind: 'tiles' }
  | { kind: 'lost' }
  | { kind: 'ack' }
  | { kind: 'confirm'; intent: StartIntent }

/** What a /voice/intent answer means for the phone. Unknown or contact-less tasks -> tiles. */
export function interpretVoice(res: Pick<VoiceIntentResponse, 'intent' | 'contact_id' | 'amount' | 'guidance'>): VoiceOutcome {
  if (res.intent === 'im_lost') return { kind: 'lost' }
  // No task, nothing to confirm with a photo: just speak the reply (CONTRACTS section 8).
  if (res.intent === 'small_talk') return { kind: 'ack' }
  if (res.intent === 'unknown' || !res.guidance) return { kind: 'tiles' }
  if (res.intent === 'stop_switch') return { kind: 'confirm', intent: { task_id: 'stop_switch' } }
  if (!res.contact_id) return { kind: 'tiles' }
  const intent: StartIntent = { task_id: res.intent, contact_id: res.contact_id }
  if (res.intent === 'send_money' && res.amount != null) intent.amount = res.amount
  return { kind: 'confirm', intent }
}

/** Picture tiles shown when speech fails or was not understood (photo + icon, no words). */
export interface TileDef {
  id: string
  contact_id: Slug | null
  task: TaskId | 'im_lost'
}

export const TILES: readonly TileDef[] = [
  { id: 'video_call_chinna', contact_id: 'chinna', task: 'video_call' },
  { id: 'send_money_chinna', contact_id: 'chinna', task: 'send_money' },
  { id: 'video_call_ravi', contact_id: 'ravi', task: 'video_call' },
  { id: 'im_lost', contact_id: null, task: 'im_lost' },
]

export function tileIntent(tile: TileDef): StartIntent | null {
  if (tile.task === 'im_lost') return null
  return { task_id: tile.task, contact_id: tile.contact_id }
}
