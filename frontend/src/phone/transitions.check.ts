/**
 * Self-check of the phone's catalogue and transition table (no test runner needed).
 *
 * Why: the frontend has no unit-test runner in the approved stack, yet the engine's
 * "slip vs lost vs right tap" logic depends on every tap landing on the screen the task maps
 * expect. `checkCatalogue()` is pure (no DOM, no React), so `tsc` keeps it compiling and the dev
 * page (PhoneDemo) runs it live; it can also be run under node with a TS loader.
 *
 * It asserts:
 *  1. every screen / element id in CONTRACTS section 2 matches the id patterns and none is a
 *     secure PIN id;
 *  2. every catalogue screen has a transition entry, a parent and (if a list is given) a
 *     rendered component;
 *  3. every tappable catalogue element (and the system bar on every screen) has a rule, and
 *     every rule is reachable from some catalogue element (no orphans);
 *  4. the task-map walks (data/tasks/*.json, copied below) and the demo's slips land exactly
 *     where docs/DEMO_SCRIPT.md says.
 */
import { ELEMENT_ID_PATTERN, SCREEN_ID_PATTERN } from '../contracts'
import { CATALOGUE, NAV_IDS, SCREEN_IDS, type PhoneScreenId } from './catalogue'
import { isSecureElement, isSecureScreen } from './secure'
import {
  BANK_HEADER_PX,
  BANK_ICON_BTN_PX,
  MAIN_TARGET_PX,
  MIN_TAP_PX,
  NAV_BAR_PX,
  NAV_BTN_H_PX,
  NAV_BTN_W_PX,
  PHONE_PAGE_SCALE,
  fitScale,
  onScreenPx,
} from './sizes'
import {
  DEFAULT_CONTEXT,
  PARENT,
  TRANSITIONS,
  afterPinEntered,
  locationFor,
  matchesPattern,
  payDisabledAfterMove,
  transition,
  type PhoneLocation,
  type TransitionContext,
} from './transitions'

/** One expected hop: on `from`, tapping `tap` must show `to`. */
interface Hop {
  tap: string
  to: string
}

interface Walk {
  name: string
  start: PhoneLocation
  hops: Hop[]
  ctx?: Partial<TransitionContext>
}

const HOME: PhoneLocation = { screen: 'home.main', params: {}, history: [] }

/** Walks copied from data/tasks/*.json (step target -> expect_screen) and DEMO_SCRIPT.md. */
export const WALKS: readonly Walk[] = [
  {
    name: 'video_call (task map)',
    start: HOME,
    hops: [
      { tap: 'home.app.phone', to: 'phone.keypad' },
      { tap: 'phone.tab.favourites', to: 'phone.favourites' },
      { tap: 'phone.fav.chinna', to: 'phone.contact' },
      { tap: 'phone.contact.btn.video', to: 'call.video.ringing' },
    ],
  },
  {
    name: 'video_call Day-1 slip onto Recents, then the star',
    start: HOME,
    hops: [
      { tap: 'home.app.phone', to: 'phone.keypad' },
      { tap: 'phone.tab.recents', to: 'phone.recents' },
      { tap: 'phone.tab.favourites', to: 'phone.favourites' },
    ],
  },
  {
    name: 'lost: Recents from Favourites, back via the star',
    start: locationFor('phone.favourites'),
    hops: [
      { tap: 'phone.tab.recents', to: 'phone.recents' },
      { tap: 'phone.tab.favourites', to: 'phone.favourites' },
    ],
  },
  {
    name: 'voice slip: voice call, end call returns to the contact page',
    start: locationFor('phone.contact', { contact_id: 'chinna' }),
    hops: [
      { tap: 'phone.contact.btn.voice', to: 'call.voice.ringing' },
      { tap: 'nav.btn.back', to: 'call.voice.ringing' },
      { tap: 'call.btn.end', to: 'phone.contact' },
      { tap: 'phone.contact.btn.video', to: 'call.video.ringing' },
    ],
  },
  {
    name: 'a Recents row starts a voice call at once',
    start: locationFor('phone.recents'),
    hops: [
      { tap: 'phone.recent.chinna', to: 'call.voice.ringing' },
      { tap: 'call.btn.end', to: 'phone.recents' },
    ],
  },
  {
    name: 'wrong person: back to Favourites',
    start: locationFor('phone.favourites'),
    hops: [
      { tap: 'phone.fav.ravi', to: 'phone.contact' },
      { tap: 'nav.btn.back', to: 'phone.favourites' },
    ],
  },
  {
    name: 'send_money (task map)',
    start: HOME,
    hops: [
      { tap: 'home.app.bank', to: 'bank.home' },
      { tap: 'bank.btn.send', to: 'bank.payees' },
      { tap: 'bank.payee.chinna', to: 'bank.amount' },
      { tap: 'bank.amount.next', to: 'bank.amount' }, // nothing typed: stays
      { tap: 'bank.amount.key.5', to: 'bank.amount' },
      { tap: 'bank.amount.key.0', to: 'bank.amount' },
      { tap: 'bank.amount.key.0', to: 'bank.amount' },
      { tap: 'bank.amount.next', to: 'bank.review' },
      { tap: 'bank.review.cancel', to: 'bank.amount' },
      { tap: 'bank.amount.next', to: 'bank.review' },
      { tap: 'bank.review.pay', to: 'bank.pin' },
    ],
  },
  {
    name: 'send_money to a new payee (Beat 7b), Pay inert while waiting for family',
    start: locationFor('bank.payees'),
    ctx: { payDisabled: true },
    hops: [
      { tap: 'bank.payee.new', to: 'bank.amount' },
      { tap: 'bank.amount.key.1', to: 'bank.amount' },
      { tap: 'bank.amount.key.5', to: 'bank.amount' },
      { tap: 'bank.amount.next', to: 'bank.review' },
      { tap: 'bank.review.pay', to: 'bank.review' },
      { tap: 'bank.btn.home', to: 'bank.home' },
    ],
  },
  {
    name: 'scam pay link (Beat 7): review pre-filled, Cancel returns to the thread',
    start: locationFor('messages.inbox'),
    ctx: { paylinks: { cbi: { amount: 30000, payee_masked: 'xxxxxx7741' } }, payDisabled: true },
    hops: [
      { tap: 'messages.item.cbi', to: 'messages.thread' },
      { tap: 'messages.thread.paylink', to: 'bank.review' },
      { tap: 'bank.review.pay', to: 'bank.review' },
      { tap: 'bank.review.cancel', to: 'messages.thread' },
      { tap: 'messages.thread.back', to: 'messages.inbox' },
    ],
  },
  {
    name: 'stop_switch (task map)',
    start: HOME,
    hops: [
      { tap: 'home.app.bank', to: 'bank.home' },
      { tap: 'bank.btn.safety', to: 'bank.safety' },
      { tap: 'bank.safety.stop_switch', to: 'bank.safety.on' },
      { tap: 'bank.safety.stop_switch', to: 'bank.safety.on' },
      { tap: 'bank.btn.home', to: 'bank.home' },
    ],
  },
  {
    name: 'chat video call',
    start: HOME,
    hops: [
      { tap: 'home.app.chat', to: 'chat.list' },
      { tap: 'chat.item.chinna', to: 'chat.thread' },
      { tap: 'chat.thread.btn.video', to: 'call.video.ringing' },
      { tap: 'call.btn.end', to: 'chat.thread' },
    ],
  },
  {
    name: 'system bar: home clears, recents does nothing',
    start: locationFor('phone.contact', { contact_id: 'chinna' }),
    hops: [
      { tap: 'nav.btn.recents', to: 'phone.contact' },
      { tap: 'nav.btn.home', to: 'home.main' },
      { tap: 'nav.btn.back', to: 'home.main' },
    ],
  },
]

/** Params a screen needs so its rules can fire (e.g. a typed amount for bank.amount.next). */
function sampleLocation(screen: PhoneScreenId): PhoneLocation {
  const params =
    screen === 'bank.amount' || screen === 'bank.review'
      ? { contact_id: 'chinna', amount: '500' }
      : screen === 'messages.thread'
        ? { thread_id: 'cbi' }
        : screen === 'phone.keypad'
          ? { dialed: '1930' }
          : screen.startsWith('call.') || screen === 'phone.contact' || screen === 'chat.thread'
            ? { contact_id: 'chinna' }
            : {}
  return locationFor(screen, params)
}

const SAMPLE_CTX: TransitionContext = {
  ...DEFAULT_CONTEXT,
  paylinks: { cbi: { amount: 30000, payee_masked: 'xxxxxx7741' }, bank_otp: null },
}

/**
 * Run every check. Returns human-readable problems; an empty list means the catalogue, the
 * transition table and the task-map walks agree. `renderedScreens` = the screen ids that have
 * a component (pass Object.keys(SCREEN_COMPONENTS)); omitted = not checked.
 */
export function checkCatalogue(renderedScreens?: readonly string[]): string[] {
  const problems: string[] = []

  for (const screen of SCREEN_IDS) {
    if (!SCREEN_ID_PATTERN.test(screen)) problems.push(`screen id ${screen} fails the pattern`)
    if (!(screen in TRANSITIONS)) problems.push(`${screen}: no transition entry`)
    if (!(screen in PARENT)) problems.push(`${screen}: no canonical parent`)
    if (renderedScreens && !renderedScreens.includes(screen)) problems.push(`${screen}: no screen component`)

    const entry = CATALOGUE[screen]
    if (isSecureScreen(screen) && (entry.tappable.length > 0 || entry.info.length > 0)) {
      problems.push(`${screen} is secure but lists element ids`)
    }
    for (const id of [...entry.tappable, ...entry.info]) {
      if (!ELEMENT_ID_PATTERN.test(id)) problems.push(`${screen}: element id ${id} fails the pattern`)
      if (isSecureElement(id)) problems.push(`${screen}: ${id} is a secure PIN id`)
    }

    // every tappable element has a rule (system bar included)
    const loc = sampleLocation(screen)
    for (const id of [...entry.tappable, ...NAV_IDS]) {
      if (!transition(loc, id, SAMPLE_CTX).matched) problems.push(`${screen}: tapping ${id} has no transition rule`)
    }
    // no orphan rules
    for (const rule of TRANSITIONS[screen]) {
      if (!entry.tappable.some((id) => matchesPattern(rule.match, id))) {
        problems.push(`${screen}: rule ${rule.match} matches no catalogue element`)
      }
    }
  }

  for (const walk of WALKS) {
    let loc = walk.start
    const ctx = { ...SAMPLE_CTX, ...(walk.ctx ?? {}) }
    for (const hop of walk.hops) {
      const out = transition(loc, hop.tap, ctx)
      if (out.location.screen !== hop.to) {
        problems.push(`${walk.name}: ${loc.screen} --${hop.tap}--> ${out.location.screen}, expected ${hop.to}`)
        break
      }
      loc = out.location
    }
  }

  // the secure PIN screen exits only to bank.success, with no way back to the PIN
  const success = afterPinEntered(locationFor('bank.pin', { contact_id: 'chinna', amount: '500' }))
  if (success.screen !== 'bank.success') problems.push(`afterPinEntered went to ${success.screen}`)
  if (success.history.some((h) => h.screen === 'bank.pin' || h.screen === 'bank.review')) {
    problems.push('bank.success back stack still contains the PIN or review screen')
  }
  // the pay-link review must say "new payee" with the masked number from the SMS
  const review = transition(locationFor('messages.thread', { thread_id: 'cbi' }), 'messages.thread.paylink', SAMPLE_CTX)
  if (review.location.params.contact_id !== 'new' || review.location.params.payee_masked !== 'xxxxxx7741' || review.location.params.amount !== '30000') {
    problems.push('pay-link review is not pre-filled with new / xxxxxx7741 / 30000')
  }
  // the stop switch reports its effect
  if (transition(locationFor('bank.safety'), 'bank.safety.stop_switch').effects.stopSwitch !== true) {
    problems.push('bank.safety.stop_switch does not switch the Stop Switch on')
  }

  // Invariant 8: Pay is inert every time bank.review opens, whatever opened it (Send -> new payee
  // -> amount outside a session included); only a gate lifts it later.
  if (!payDisabledAfterMove('bank.amount', 'bank.review', false)) problems.push('bank.amount -> bank.review leaves Pay live')
  if (!payDisabledAfterMove('messages.thread', 'bank.review', false)) problems.push('pay link -> bank.review leaves Pay live')
  if (!payDisabledAfterMove('bank.pin', 'bank.review', false)) problems.push('back from the PIN to bank.review leaves Pay live')
  if (payDisabledAfterMove('bank.review', 'bank.review', false)) problems.push('a tap that stays on bank.review re-locks an allowed Pay')
  if (payDisabledAfterMove('home.main', 'bank.home', false)) problems.push('leaving for another screen locks Pay for no reason')
  // ...and a review reached by real taps is inert until a gate speaks (the store applies this rule)
  let walk: PhoneLocation = locationFor('bank.home')
  let pay = false
  for (const id of ['bank.btn.send', 'bank.payee.new', 'bank.amount.key.3', 'bank.amount.key.0', 'bank.amount.key.0', 'bank.amount.key.0', 'bank.amount.key.0', 'bank.amount.next']) {
    const out = transition(walk, id, { ...SAMPLE_CTX, payDisabled: pay })
    pay = payDisabledAfterMove(walk.screen, out.location.screen, pay)
    walk = out.location
  }
  if (walk.screen !== 'bank.review' || !pay) problems.push('Send -> new payee -> ₹30,000 reaches bank.review with Pay live')
  if (transition(walk, 'bank.review.pay', { ...SAMPLE_CTX, payDisabled: pay }).location.screen !== 'bank.review') {
    problems.push('Pay on an unchecked review opens the PIN screen')
  }

  // AGENTS 7 UX sizes (frame px): finger targets >= 72, nothing tappable under 48, and the phone
  // page keeps real size so the floors hold in CSS px too.
  if (NAV_BTN_H_PX < MAIN_TARGET_PX || NAV_BTN_W_PX < MAIN_TARGET_PX) problems.push('nav.btn.* (rescue_go_back target) is under 72 px')
  if (NAV_BAR_PX < NAV_BTN_H_PX) problems.push('the system bar is shorter than its buttons')
  if (BANK_ICON_BTN_PX < MAIN_TARGET_PX) problems.push('bank.btn.home / bank.review.cancel are under 72 px')
  if (BANK_HEADER_PX < BANK_ICON_BTN_PX) problems.push('the DemoBank header is shorter than its buttons')
  if (onScreenPx(MAIN_TARGET_PX, PHONE_PAGE_SCALE) < MAIN_TARGET_PX) problems.push('the phone page shrinks 72 px targets on screen')
  if (onScreenPx(MIN_TAP_PX, PHONE_PAGE_SCALE) < MIN_TAP_PX) problems.push('the phone page shrinks 48 px taps on screen')
  if (fitScale(418, 700, 418, 872, 1, 1) !== 1) problems.push('fitScale ignores minScale 1 on a short window')
  if (fitScale(418, 436, 418, 872) !== 0.5) problems.push('fitScale no longer fits a small container')
  return problems
}

/** Throws with every problem listed (for scripts and dev-time assertions). */
export function assertCatalogue(renderedScreens?: readonly string[]): void {
  const problems = checkCatalogue(renderedScreens)
  if (problems.length > 0) throw new Error(`phone catalogue check failed:\n- ${problems.join('\n- ')}`)
}
