/**
 * The phone's navigation as a pure transition table: (location, element tapped) -> next location.
 *
 * Why pure: the backend's engine decides "right tap / slip / lost" from the screen shown AFTER a
 * tap (CONTRACTS section 5). If navigation lived inside React components, that after-screen
 * could depend on render timing. Here it is a deterministic function of the current location,
 * the element id and a small context, so the store, the session controller, tests and the
 * replay can all agree on where a tap lands. No clocks, no DOM, no I/O.
 */
import type { ElementId, PayLink, ScreenId, Slug } from '../contracts'
import { DEFAULT_NEW_PAYEE_MASKED, NEW_PAYEE, type PhoneScreenId } from './catalogue'

/** Values a screen needs to draw itself. Everything optional; each screen reads its own. */
export interface PhoneParams {
  /** phone.contact, call.*, bank.amount/review/success, chat.thread. `new` = unknown payee */
  contact_id?: Slug | null
  /** masked number of a new payee, e.g. xxxxxx7741 (never the full number) */
  payee_masked?: string | null
  /** digits typed on bank.amount ('' = nothing yet); also the amount under review */
  amount?: string
  /** set when bank.review was opened from an SMS pay link; Cancel then returns to the thread */
  paylink?: PayLinkParams | null
  /** messages.thread: which thread is open */
  thread_id?: Slug | null
  /** phone.keypad / dialled call: digits typed on the dial pad (local only, never reported) */
  dialed?: string
  /** call screens: microphone muted */
  muted?: boolean
  /** call screens: own camera switched off */
  camera_off?: boolean
}

export interface PayLinkParams extends PayLink {
  thread_id: Slug
}

export interface HistoryEntry {
  screen: ScreenId
  params: PhoneParams
}

/** Where the phone is: the screen, its params and the back stack (oldest first). */
export interface PhoneLocation {
  screen: ScreenId
  params: PhoneParams
  history: readonly HistoryEntry[]
}

/** Read-only facts a transition may depend on (all owned by the store). */
export interface TransitionContext {
  /** pay links of the threads in the inbox, by thread id */
  paylinks: Readonly<Record<Slug, PayLink | null | undefined>>
  /** bank.review.pay is inert (STOP or waiting for family approval): tapping it stays put */
  payDisabled: boolean
  /** the DemoBank Stop Switch is already on (the shield opens bank.safety.on) */
  stopSwitchOn: boolean
  /** masked number used when she picks bank.payee.new */
  newPayeeMasked: string
}

export const DEFAULT_CONTEXT: TransitionContext = {
  paylinks: {},
  payDisabled: false,
  stopSwitchOn: false,
  newPayeeMasked: DEFAULT_NEW_PAYEE_MASKED,
}

/** Side effects a transition asks the store to apply (kept as data so transitions stay pure). */
export interface TransitionEffects {
  /** the Stop Switch was switched on */
  stopSwitch?: boolean
  /** this thread was opened (clear its unread dot) */
  readThread?: Slug
}

/** One navigation step, interpreted by applyMove(). */
export type Move =
  /** open a new screen on top of the current one (back returns here) */
  | { kind: 'push'; screen: ScreenId; params?: PhoneParams }
  /** swap the current screen (e.g. phone tabs: back still leaves the app, like Android) */
  | { kind: 'replace'; screen: ScreenId; params?: PhoneParams }
  /** same screen, params patched (typing digits, mute) */
  | { kind: 'stay'; params?: Partial<PhoneParams> }
  /** pop the back stack (empty stack = home.main) */
  | { kind: 'back' }
  /** unwind to the most recent `screen` in the back stack, or replace the current screen with it */
  | { kind: 'back_to'; screen: ScreenId; params?: PhoneParams }
  /** the Android home button: home.main with an empty back stack */
  | { kind: 'home' }

export interface Rule {
  /** exact element id, or a prefix ending in `.*` whose last segment is a slot */
  match: string
  /** short English note for humans reading the table */
  doc: string
  next: (loc: PhoneLocation, elementId: ElementId, ctx: TransitionContext) => { move: Move; effects?: TransitionEffects }
}

export interface TransitionOutcome {
  location: PhoneLocation
  /** true when the screen id changed (params-only changes do not count) */
  changed: boolean
  /** false when no rule matched: the tap is a no-op (decorative or unknown element) */
  matched: boolean
  effects: TransitionEffects
}

// ---------------------------------------------------------------------------
// helpers
// ---------------------------------------------------------------------------

const go = (move: Move, effects?: TransitionEffects) => ({ move, effects })
const stay = (params?: Partial<PhoneParams>) => go({ kind: 'stay', params })
const push = (screen: PhoneScreenId, params?: PhoneParams) => go({ kind: 'push', screen, params })
const replace = (screen: PhoneScreenId, params?: PhoneParams) => go({ kind: 'replace', screen, params })
const backTo = (screen: PhoneScreenId, params?: PhoneParams) => go({ kind: 'back_to', screen, params })

/** The slot (last segment) of a slotted element id, e.g. phone.fav.chinna -> chinna. */
export function slotOf(elementId: ElementId): Slug {
  return elementId.slice(elementId.lastIndexOf('.') + 1)
}

/** Does `elementId` match a rule pattern (`exact` or `prefix.*`)? */
export function matchesPattern(pattern: string, elementId: ElementId): boolean {
  if (pattern.endsWith('.*')) {
    const prefix = pattern.slice(0, -1)
    return elementId.startsWith(prefix) && !elementId.slice(prefix.length).includes('.') && elementId.length > prefix.length
  }
  return pattern === elementId
}

const MAX_DIAL_DIGITS = 15
/** Largest amount she can type: 7 digits (₹99,99,999); the review shows it in full. */
export const MAX_AMOUNT_DIGITS = 7

/** Append a digit to the typed amount: no leading zero, at most MAX_AMOUNT_DIGITS digits. */
export function typeAmountDigit(amount: string, digit: string): string {
  if (!/^[0-9]$/.test(digit)) return amount
  if (amount === '' && digit === '0') return amount
  if (amount.length >= MAX_AMOUNT_DIGITS) return amount
  return amount + digit
}

const PHONE_TAB_RULES: Rule[] = [
  { match: 'phone.tab.favourites', doc: 'star tab -> favourites', next: () => replace('phone.favourites') },
  { match: 'phone.tab.recents', doc: 'clock tab -> recents (the demo slip)', next: () => replace('phone.recents') },
  { match: 'phone.tab.keypad', doc: 'dial-pad tab -> keypad', next: () => replace('phone.keypad') },
]

const CALL_RULES: Rule[] = [
  { match: 'call.btn.end', doc: 'end call -> back to where the call started', next: () => go({ kind: 'back' }) },
  { match: 'call.btn.mute', doc: 'toggle mute (same screen)', next: (l) => stay({ muted: !l.params.muted }) },
  {
    // The camera button only toggles her own camera: it never turns a voice call into a video
    // call, which would let a voice slip "complete" the video_call task by accident.
    match: 'call.btn.camera',
    doc: 'toggle own camera (same screen)',
    next: (l) => stay({ camera_off: !l.params.camera_off }),
  },
]

const BANK_HOME_RULE: Rule = {
  match: 'bank.btn.home',
  doc: 'DemoBank house -> bank.home (in-app home base)',
  next: () => backTo('bank.home'),
}

/**
 * Per-screen rules. A screen's rules are tried in order; the first match wins.
 * The Android system bar (GLOBAL_RULES) is tried after them on every screen.
 */
export const TRANSITIONS: Readonly<Record<PhoneScreenId, readonly Rule[]>> = {
  'home.main': [
    { match: 'home.app.messages', doc: 'envelope -> inbox', next: () => push('messages.inbox') },
    { match: 'home.app.bank', doc: 'DemoBank -> bank.home', next: () => push('bank.home') },
    { match: 'home.app.phone', doc: 'phone -> keypad (dialers open on the keypad)', next: () => push('phone.keypad') },
    { match: 'home.app.chat', doc: 'chat -> chat list', next: () => push('chat.list') },
  ],
  'phone.keypad': [
    {
      match: 'phone.keypad.key.*',
      doc: 'type a digit, * or # (same screen)',
      next: (l, id) => {
        const k = slotOf(id)
        const ch = k === 'star' ? '*' : k === 'hash' ? '#' : k
        const dialed = (l.params.dialed ?? '') + ch
        return stay({ dialed: dialed.slice(0, MAX_DIAL_DIGITS) })
      },
    },
    {
      match: 'phone.keypad.call',
      doc: 'green call: voice call to the typed number; nothing typed = nothing happens',
      next: (l) =>
        l.params.dialed ? push('call.voice.ringing', { contact_id: null, dialed: l.params.dialed }) : stay(),
    },
    ...PHONE_TAB_RULES,
  ],
  'phone.recents': [
    {
      match: 'phone.recent.*',
      doc: 'a Recents row starts a VOICE call at once (why the clock slip is scary)',
      next: (_l, id) => push('call.voice.ringing', { contact_id: slotOf(id) }),
    },
    ...PHONE_TAB_RULES,
  ],
  'phone.favourites': [
    {
      match: 'phone.fav.*',
      doc: 'a big photo -> that person\'s contact page',
      next: (_l, id) => push('phone.contact', { contact_id: slotOf(id) }),
    },
    ...PHONE_TAB_RULES,
  ],
  'phone.contact': [
    {
      match: 'phone.contact.btn.voice',
      doc: 'green handset (left) -> voice call',
      next: (l) => push('call.voice.ringing', { contact_id: l.params.contact_id ?? null }),
    },
    {
      match: 'phone.contact.btn.video',
      doc: 'green camera (right) -> video call',
      next: (l) => push('call.video.ringing', { contact_id: l.params.contact_id ?? null }),
    },
  ],
  'call.video.ringing': CALL_RULES,
  'call.voice.ringing': CALL_RULES,
  'bank.home': [
    BANK_HOME_RULE,
    { match: 'bank.btn.send', doc: 'big blue arrow -> choose payee', next: () => push('bank.payees') },
    {
      match: 'bank.btn.safety',
      doc: 'shield -> Stop Switch page (already on: the green page)',
      next: (_l, _id, ctx) => push(ctx.stopSwitchOn ? 'bank.safety.on' : 'bank.safety'),
    },
  ],
  'bank.payees': [
    BANK_HOME_RULE,
    {
      match: 'bank.payee.*',
      doc: 'a payee photo (or the grey silhouette = new) -> amount',
      next: (_l, id, ctx) => {
        const contact = slotOf(id)
        return push('bank.amount', {
          contact_id: contact,
          payee_masked: contact === NEW_PAYEE ? ctx.newPayeeMasked : null,
          amount: '',
        })
      },
    },
  ],
  'bank.amount': [
    BANK_HOME_RULE,
    {
      match: 'bank.amount.key.*',
      doc: 'type a digit / delete the last one (same screen)',
      next: (l, id) => {
        const k = slotOf(id)
        const amount = l.params.amount ?? ''
        return stay({ amount: k === 'del' ? amount.slice(0, -1) : typeAmountDigit(amount, k) })
      },
    },
    {
      match: 'bank.amount.next',
      doc: 'green tick -> review (nothing typed = nothing happens)',
      next: (l) =>
        l.params.amount && Number(l.params.amount) > 0
          ? push('bank.review', {
              contact_id: l.params.contact_id ?? null,
              payee_masked: l.params.payee_masked ?? null,
              amount: l.params.amount,
            })
          : stay(),
    },
  ],
  'bank.review': [
    BANK_HOME_RULE,
    {
      // She presses Pay herself, never Sahay (invariant 5). While payDisabled (STOP / waiting
      // for family) the button is inert: the tap is still reported, the screen does not change.
      match: 'bank.review.pay',
      doc: 'long green Pay -> secret-number screen (inert while payDisabled)',
      next: (l, _id, ctx) => (ctx.payDisabled ? stay() : push('bank.pin', { ...l.params })),
    },
    {
      match: 'bank.review.cancel',
      doc: 'grey cross -> back to the amount, or to the SMS thread for a pay-link review',
      next: (l) =>
        l.params.paylink
          ? backTo('messages.thread', { thread_id: l.params.paylink.thread_id })
          : backTo('bank.amount', {
              contact_id: l.params.contact_id ?? null,
              payee_masked: l.params.payee_masked ?? null,
              amount: l.params.amount ?? '',
            }),
    },
  ],
  // Secure screen: the PIN keys have no ids and never reach this table. Leaving it happens via
  // afterPinEntered() or the system bar.
  'bank.pin': [],
  'bank.success': [
    { match: 'bank.success.done', doc: 'green tick -> bank.home', next: () => backTo('bank.home') },
  ],
  'bank.safety': [
    BANK_HOME_RULE,
    {
      match: 'bank.safety.stop_switch',
      doc: 'big toggle -> switch on (green page)',
      next: () => go({ kind: 'replace', screen: 'bank.safety.on' }, { stopSwitch: true }),
    },
  ],
  'bank.safety.on': [
    BANK_HOME_RULE,
    {
      // Switching it off is a family / bank decision, not something a stray tap should do.
      match: 'bank.safety.stop_switch',
      doc: 'toggle is already on: stays on',
      next: () => stay(),
    },
  ],
  'messages.inbox': [
    {
      match: 'messages.item.*',
      doc: 'a thread -> that thread',
      next: (_l, id) => go({ kind: 'push', screen: 'messages.thread', params: { thread_id: slotOf(id) } }, { readThread: slotOf(id) }),
    },
  ],
  'messages.thread': [
    {
      match: 'messages.thread.paylink',
      doc: 'pay link -> DemoBank review pre-filled (new payee, amount, masked number)',
      next: (l, _id, ctx) => {
        const thread = l.params.thread_id
        const link = thread ? ctx.paylinks[thread] : null
        if (!thread || !link) return stay()
        return push('bank.review', {
          contact_id: NEW_PAYEE,
          payee_masked: link.payee_masked,
          amount: String(link.amount),
          paylink: { amount: link.amount, payee_masked: link.payee_masked, thread_id: thread },
        })
      },
    },
    { match: 'messages.thread.back', doc: 'back arrow -> inbox', next: () => backTo('messages.inbox') },
  ],
  'chat.list': [
    { match: 'chat.item.*', doc: 'a person -> their chat', next: (_l, id) => push('chat.thread', { contact_id: slotOf(id) }) },
  ],
  'chat.thread': [
    {
      match: 'chat.thread.btn.video',
      doc: 'camera -> video call',
      next: (l) => push('call.video.ringing', { contact_id: l.params.contact_id ?? null }),
    },
  ],
}

/** The Android system bar. Tried on every screen after the screen's own rules. */
export const GLOBAL_RULES: readonly Rule[] = [
  {
    match: 'nav.btn.back',
    doc: 'system back: pop the back stack; on a call nothing happens (end it with the red button)',
    next: (l) => (l.screen.startsWith('call.') ? stay() : go({ kind: 'back' })),
  },
  { match: 'nav.btn.home', doc: 'system home -> home.main, back stack cleared', next: () => go({ kind: 'home' }) },
  {
    // The app switcher is not simulated: one fewer way to get lost.
    match: 'nav.btn.recents',
    doc: 'recent apps: not simulated, nothing happens',
    next: () => stay(),
  },
]

/**
 * Canonical parent of each screen: the back stack navigate() builds when it jumps somewhere
 * directly (take me back, Director, voice-opened app), so "back" afterwards behaves as if she
 * had walked there.
 */
export const PARENT: Readonly<Record<PhoneScreenId, PhoneScreenId | null>> = {
  'home.main': null,
  'phone.keypad': 'home.main',
  'phone.recents': 'home.main',
  'phone.favourites': 'home.main',
  'phone.contact': 'phone.favourites',
  'call.video.ringing': 'phone.contact',
  'call.voice.ringing': 'phone.contact',
  'bank.home': 'home.main',
  'bank.payees': 'bank.home',
  'bank.amount': 'bank.payees',
  'bank.review': 'bank.amount',
  'bank.pin': 'bank.review',
  'bank.success': 'bank.home',
  'bank.safety': 'bank.home',
  'bank.safety.on': 'bank.home',
  'messages.inbox': 'home.main',
  'messages.thread': 'messages.inbox',
  'chat.list': 'home.main',
  'chat.thread': 'chat.list',
}

const CARRIED_PARAMS: readonly (keyof PhoneParams)[] = ['contact_id', 'payee_masked', 'amount', 'thread_id']

/** The back stack for jumping straight to `screen` (oldest first, `screen` itself excluded). */
export function canonicalHistory(screen: ScreenId, params: PhoneParams = {}): HistoryEntry[] {
  const carried: PhoneParams = {}
  for (const k of CARRIED_PARAMS) {
    if (params[k] !== undefined) (carried as Record<string, unknown>)[k] = params[k]
  }
  const chain: HistoryEntry[] = []
  let p = screen in PARENT ? PARENT[screen as PhoneScreenId] : 'home.main'
  while (p) {
    chain.unshift({ screen: p, params: p === 'home.main' ? {} : { ...carried } })
    p = PARENT[p]
  }
  return chain
}

/** Interpret one Move against a location. Pure. */
export function applyMove(loc: PhoneLocation, move: Move): PhoneLocation {
  switch (move.kind) {
    case 'stay':
      return move.params ? { ...loc, params: { ...loc.params, ...move.params } } : loc
    case 'push':
      return {
        screen: move.screen,
        params: move.params ?? {},
        history: [...loc.history, { screen: loc.screen, params: loc.params }],
      }
    case 'replace':
      return { screen: move.screen, params: move.params ?? {}, history: loc.history }
    case 'back': {
      if (loc.history.length === 0) {
        return loc.screen === 'home.main' ? loc : { screen: 'home.main', params: {}, history: [] }
      }
      const prev = loc.history[loc.history.length - 1]
      return { screen: prev.screen, params: prev.params, history: loc.history.slice(0, -1) }
    }
    case 'back_to': {
      for (let i = loc.history.length - 1; i >= 0; i--) {
        if (loc.history[i].screen === move.screen) {
          const entry = loc.history[i]
          return {
            screen: entry.screen,
            params: { ...entry.params, ...(move.params ?? {}) },
            history: loc.history.slice(0, i),
          }
        }
      }
      return { screen: move.screen, params: move.params ?? {}, history: loc.history }
    }
    case 'home':
      return { screen: 'home.main', params: {}, history: [] }
  }
}

function findRule(screen: ScreenId, elementId: ElementId): Rule | undefined {
  const own = (TRANSITIONS as Record<string, readonly Rule[] | undefined>)[screen] ?? []
  return own.find((r) => matchesPattern(r.match, elementId)) ?? GLOBAL_RULES.find((r) => matchesPattern(r.match, elementId))
}

/**
 * Where a tap on `elementId` takes the phone from `loc`. Pure and total: an element with no rule
 * (decorative, or not on this screen) leaves the phone where it is with `matched: false`.
 */
export function transition(
  loc: PhoneLocation,
  elementId: ElementId,
  ctx: TransitionContext = DEFAULT_CONTEXT,
): TransitionOutcome {
  const rule = findRule(loc.screen, elementId)
  if (!rule) return { location: loc, changed: false, matched: false, effects: {} }
  const { move, effects } = rule.next(loc, elementId, ctx)
  const location = applyMove(loc, move)
  return { location, changed: location.screen !== loc.screen, matched: true, effects: effects ?? {} }
}

/** The screen a tap lands on (convenience for the session controller and tests). */
export function afterScreen(loc: PhoneLocation, elementId: ElementId, ctx: TransitionContext = DEFAULT_CONTEXT): ScreenId {
  return transition(loc, elementId, ctx).location.screen
}

/**
 * The automatic move off the secure PIN screen once four digits are typed: bank.success, with a
 * back stack of [home.main, bank.home] so "back" never returns to the PIN or the review.
 * The PIN itself is not an argument: it never leaves the PIN component.
 */
export function afterPinEntered(loc: PhoneLocation): PhoneLocation {
  if (loc.screen !== 'bank.pin') return loc
  const params: PhoneParams = {
    contact_id: loc.params.contact_id ?? null,
    payee_masked: loc.params.payee_masked ?? null,
    amount: loc.params.amount ?? '',
  }
  return { screen: 'bank.success', params, history: canonicalHistory('bank.success') }
}

/** A location for jumping straight to `screen` (navigate()): canonical back stack. */
export function locationFor(screen: ScreenId, params: PhoneParams = {}): PhoneLocation {
  return { screen, params, history: canonicalHistory(screen, params) }
}

export const HOME: PhoneLocation = { screen: 'home.main', params: {}, history: [] }

/**
 * The DemoBank safety page always shows the Stop Switch as it really is: a jump (navigate, take
 * me back, back stack) to bank.safety while the switch is on lands on bank.safety.on, and the
 * reverse. Every other screen is unchanged.
 */
export function safetyScreenFor(screen: ScreenId, stopSwitchOn: boolean): ScreenId {
  if (screen === 'bank.safety' && stopSwitchOn) return 'bank.safety.on'
  if (screen === 'bank.safety.on' && !stopSwitchOn) return 'bank.safety'
  return screen
}

/**
 * Pay is inert every time bank.review opens (invariant 8, CONTRACTS section 11): the move onto the
 * review and the lock happen in one store update, so Pay is never live before a gate has spoken.
 * Only the engine's point at Pay (send_money session), an `allow` from the frontend payment check
 * or an approved family approval lifts it (session/controller.ts). Other moves keep the value.
 */
export function payDisabledAfterMove(before: ScreenId, after: ScreenId, current: boolean): boolean {
  if (after === 'bank.review' && before !== 'bank.review') return true
  return current
}
