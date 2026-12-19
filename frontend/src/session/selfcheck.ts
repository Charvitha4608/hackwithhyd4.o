/**
 * Self-check for the session controller's pure logic (the frontend has no test runner yet).
 *
 * `runSessionSelfCheck()` returns a list of failures (empty = all good). It only imports pure
 * modules, so it compiles under `tsc -b` and can also run under node (e.g. `npx jiti
 * src/session/selfcheck.ts`). It covers: element-ref matching and the soft lock, which item holds
 * the finger, hint timing and "hint shown" (Day 1 vs Day 12), subtitle timing, audio priority,
 * hesitation gating, the frontend safety triggers, voice outcomes, tiles, routes and Director beats,
 * the trusted person, answer offers (practice_ready, stop_switch_offer), the memory badge and
 * the Stop Switch page.
 */
import type { Guidance } from '../contracts'
import { safetyScreenFor } from '../phone/transitions'
import { beatPlan, hashFor, parseHash } from './director'
import {
  PRACTICE_READY_AMOUNT,
  SUBTITLE_MIN_MS,
  TILES,
  askFamilyStatus,
  audioChoices,
  bringsNewPoint,
  callFamilyTarget,
  countsAsHint,
  disablesPay,
  enablesPay,
  engineMayEnablePay,
  frontendRunsSafety,
  frontendSafetyChecks,
  helperWithFallback,
  hintDelayMs,
  hintStateAfter,
  micAutoStopPlan,
  micPressPlan,
  paymentCheckFields,
  resetsRepeat,
  reviewCheckFor,
  showSubtitle,
  tapHintShown,
  interpretVoice,
  isAnswerOffer,
  lineBase,
  lockAllows,
  memoryOffline,
  nextFingerItem,
  offerAnswerIntent,
  offersStopSwitchAfterStop,
  opensMessageThread,
  opensPaylinkReview,
  placeIcon,
  refMatches,
  shouldWatchHesitation,
  splitAnswerOffers,
  splitSentences,
  subtitleHoldMs,
  tileIntent,
  trustedPersonFor,
} from './match'

function g(action: Guidance['action'], extra: Partial<Guidance> = {}): Guidance {
  return { action, hint_level: 0, wait_ms_before_hint: 0, ...extra }
}

/**
 * Replay a list of responses the way the controller tracks "hint shown": a new finger item resets
 * it; an item that counts as a hint and appears before her tap sets it. `tapAfterMs` = how long
 * she waits before tapping after each response.
 */
export function simulateHintShown(responses: Guidance[][], tapAfterMs: number): boolean[] {
  let shown = false
  const sent: boolean[] = []
  for (const items of responses) {
    if (bringsNewPoint(items)) shown = false
    for (const item of items) {
      const delay = hintDelayMs(item)
      if (countsAsHint(item.action) && delay !== null && delay <= tapAfterMs) shown = true
    }
    sent.push(shown)
  }
  return sent
}

export function runSessionSelfCheck(): string[] {
  const fails: string[] = []
  const ok = (cond: boolean, msg: string) => {
    if (!cond) fails.push(msg)
  }

  // --- element refs -------------------------------------------------------
  ok(refMatches('nav.*', 'nav.btn.back'), 'nav.* matches nav.btn.back (trailing * spans segments)')
  ok(refMatches('sahay.*', 'sahay.helper.repeat'), 'sahay.* matches sahay.helper.repeat')
  ok(refMatches('bank.amount.key.*', 'bank.amount.key.7'), 'bank.amount.key.* matches key 7')
  ok(!refMatches('bank.amount.key.*', 'bank.amount.next'), 'bank.amount.key.* does not match next')
  ok(!refMatches('bank.amount.key.*', 'bank.amount.key'), 'trailing * needs at least one segment')
  ok(refMatches('phone.fav.{contact}', 'phone.fav.chinna'), '{slot} matches one segment')
  ok(refMatches('phone.tab.favourites', 'phone.tab.favourites'), 'exact ref matches')
  ok(!refMatches('phone.tab.favourites', 'phone.tab.recents'), 'different id does not match')
  ok(!refMatches('call.btn.end', 'call.btn.end.x'), 'exact ref does not match a longer id')

  // --- soft lock -----------------------------------------------------------
  const pay = g('point', { target_element_id: 'bank.review.pay', soft_lock: true, allowed: ['bank.review.cancel'], hint_level: 1 })
  ok(lockAllows(pay, 'bank.review.pay'), 'lock allows the target')
  ok(lockAllows(pay, 'bank.review.cancel'), 'lock allows an allowed ref')
  ok(lockAllows(pay, 'nav.btn.home'), 'lock allows nav.*')
  ok(lockAllows(pay, 'call.btn.end'), 'lock allows call.btn.end')
  ok(lockAllows(pay, 'sahay.helper.take_me_back'), 'lock allows sahay.*')
  ok(lockAllows(pay, 'messages.thread.cancel'), 'lock allows any *.cancel')
  ok(!lockAllows(pay, 'bank.btn.home'), 'lock refuses other elements')
  const amount = g('point', { target_element_id: 'bank.amount.next', soft_lock: true, allowed: ['bank.amount.key.*'] })
  ok(lockAllows(amount, 'bank.amount.key.3'), 'lock allows amount keys via a * ref')
  ok(!lockAllows(amount, 'bank.payee.ravi'), 'lock refuses a payee on the amount step')
  ok(lockAllows({ ...pay, soft_lock: false }, 'bank.btn.home'), 'no soft_lock = every tap works')
  ok(lockAllows(null, 'anything.at.all'), 'no finger item = every tap works')

  // --- which item holds the finger -----------------------------------------
  const star = g('point', { target_element_id: 'phone.tab.favourites', wait_ms_before_hint: 0 })
  const fix = g('point', { target_element_id: 'phone.tab.favourites', line_id: 'vc_fix_clock' })
  ok(nextFingerItem(star, []) === star, 'empty response keeps the finger')
  ok(nextFingerItem(star, [g('rescue'), fix]) === fix, 'rescue + point -> the point')
  ok(nextFingerItem(star, [g('praise'), g('celebrate')]) === null, 'celebrate clears the finger')
  ok(nextFingerItem(star, [g('stop')]) === null, 'stop clears the finger')
  ok(nextFingerItem(star, [g('blind')]) === null, 'blind clears the finger')
  ok(nextFingerItem(star, [g('offer', { target_element_id: 'phone.tab.favourites' })]) === star, 'offer keeps the finger')
  ok(nextFingerItem(star, [g('confirm_intent', { navigate_to: 'phone.keypad' })]) === star, 'take-me-back confirm keeps the finger')
  ok(bringsNewPoint([g('warn', { target_element_id: 'phone.tab.favourites' })]), 'warn is a new finger item')
  ok(!bringsNewPoint([g('offer', { target_element_id: 'x.y.z' })]), 'offer is not a new point')

  // --- hint timing ------------------------------------------------------------
  ok(hintDelayMs(g('point', { wait_ms_before_hint: null })) === null, 'L3 point is silent (null)')
  ok(hintDelayMs(g('point', { wait_ms_before_hint: 7000 })) === 7000, 'L2 point waits 7 s')
  ok(hintDelayMs(g('point', { wait_ms_before_hint: -5 })) === 0, 'negative wait clamps to 0')
  ok(hintDelayMs(g('praise', { wait_ms_before_hint: null })) === 0, 'non-finger items never wait')
  ok(!countsAsHint('warn'), 'a warn does not count as hint shown (Day 12 finishes alone)')
  ok(countsAsHint('point') && countsAsHint('correct') && countsAsHint('offer'), 'point/correct/offer count as hints')

  // Day 12 (DEMO_SCRIPT beat 3): she taps within 2 s each time -> every tap hint_shown false.
  const day12: Guidance[][] = [
    [g('point', { target_element_id: 'home.app.phone', hint_level: 3, wait_ms_before_hint: null })],
    [g('warn', { target_element_id: 'phone.tab.favourites', line_id: 'vc_warn_clock' })],
    [g('point', { target_element_id: 'phone.fav.chinna', hint_level: 3, wait_ms_before_hint: null })],
    [g('point', { target_element_id: 'phone.contact.btn.video', hint_level: 2, wait_ms_before_hint: 7000, line_id: 'generic_you_know_this' })],
  ]
  ok(simulateHintShown(day12, 2000).every((v) => v === false), 'Day 12: every tap is sent with hint_shown false')
  // Day 1 (beat 2): every point is L0 (wait 0) -> every tap hint_shown true.
  const day1: Guidance[][] = [
    [g('point', { target_element_id: 'home.app.phone', line_id: 'vc_open_phone_L0' })],
    [g('praise'), g('point', { target_element_id: 'phone.tab.favourites', line_id: 'vc_star_L0' })],
  ]
  ok(simulateHintShown(day1, 2000).every((v) => v === true), 'Day 1: L0 points are shown before her taps')
  // L2 point: a tap after the 7 s wait sees the hint.
  ok(simulateHintShown([day12[3]], 9000)[0] === true, 'L2 hint counts once its wait has passed')

  // A2: hint_shown is always an explicit boolean (a missing field would count the warn as a hint).
  ok(tapHintShown(undefined) === false && tapHintShown(null) === false, 'hint_shown is sent as false, never left out')
  ok(tapHintShown(true) === true && tapHintShown(false) === false, 'hint_shown passes booleans through')
  ok(simulateHintShown([day12[1]], 0)[0] === false, 'a warn shown at once still sends hint_shown false')

  // F3 ("slower"): the replay shows the hint at once and keeps hint_shown / offered.
  const l2 = day12[3][0]
  ok(hintDelayMs(l2, { ignoreWait: true }) === 0, 'slower replay: no 7 s wait before the L2 hint')
  ok(hintDelayMs(g('point', { wait_ms_before_hint: null }), { ignoreWait: true }) === null, 'a silent L3 point stays silent (no line to replay)')
  const seen = { hintShown: true, offered: true }
  const afterReplay = hintStateAfter(seen, [l2], true)
  ok(afterReplay.hintShown && afterReplay.offered, 'a replay of the same point keeps hint_shown true (her next tap is prompted)')
  const afterNew = hintStateAfter(seen, [l2], false)
  ok(!afterNew.hintShown && !afterNew.offered, 'a NEW point resets hint_shown and the offer')
  ok(hintStateAfter(seen, [], false) === seen, 'an empty answer keeps the hint state')

  // F2 ("repeat"): a silent response replaces what repeat says; nothing voiced -> show me.
  ok(resetsRepeat([day12[2][0]], false), 'a silent L3 point clears the repeat memory (no stale line)')
  ok(!resetsRepeat([], false), 'an empty answer keeps the repeat memory (same step)')
  ok(!resetsRepeat([l2], true), 'a muted visual replay keeps the repeat memory')
  ok(helperWithFallback('repeat', false) === 'show_me' && helperWithFallback('slower', false) === 'show_me', 'nothing to repeat -> show me')
  ok(helperWithFallback('repeat', true) === 'repeat' && helperWithFallback('slower', true) === 'slower', 'something to repeat -> repeat / slower')

  // F1 / F8: every mic press chimes at once; a press while the mic is opening cancels it.
  ok(micPressPlan('idle').chime === 'start' && micPressPlan('idle').action === 'start', 'first press: start chime + record')
  ok(micPressPlan('recording').chime === 'stop' && micPressPlan('recording').action === 'stop_and_send', 'second press: stop chime + send')
  ok(micPressPlan('starting').chime === 'stop' && micPressPlan('starting').action === 'cancel_start', 'press while the mic opens: chime + cancel')
  ok(micPressPlan('thinking').action === 'ignore', 'press while understanding: ignored')
  ok(micAutoStopPlan('recording') === 'stop_and_send', '25 s cap while recording: send')
  ok(micAutoStopPlan('idle') === 'release' && micAutoStopPlan('starting') === 'release', '25 s cap otherwise: release the microphone')

  // F4 (subtitles): off by default; the judge toggle or a line with no audio at all shows them.
  ok(!showSubtitle(false, 'Tap the star.', 'sahay'), 'toggle off + audio playing: no text on the phone')
  ok(showSubtitle(true, 'Tap the star.', 'sahay'), 'toggle on: the judges see the subtitle')
  ok(showSubtitle(false, 'Tap the star.', null), 'no audio at all: the subtitles-only rung shows it')
  ok(!showSubtitle(true, '  ', null) && !showSubtitle(true, null, null), 'nothing to show')

  // --- subtitles and audio priority ---------------------------------------------
  ok(subtitleHoldMs('Tap the star.') === SUBTITLE_MIN_MS, 'short subtitles stay at least 1.6 s')
  ok(subtitleHoldMs('x'.repeat(100)) === 6000, '60 ms per character')
  ok(subtitleHoldMs('') === 0 && subtitleHoldMs(null) === 0, 'no subtitle, no hold')
  ok(splitSentences('Good. Now the star! Then?').length === 3, 'slower splits sentences')
  const both = audioChoices({ clip_url: '/clips/a.m4a', audio_url: '/voice/a.mp3' })
  ok(both.length === 2 && both[0].kind === 'clip' && both[1].kind === 'mp3', 'clip before mp3')
  ok(audioChoices({ line_id: 'vc_star_L0', subtitle_en: 'x' }).length === 0, 'never builds a URL from a line_id')

  // --- hesitation -----------------------------------------------------------------
  const base = { sessionActive: true, hasTarget: true, offered: false, modal: false, secure: false, listening: false, speaking: false }
  ok(shouldWatchHesitation(base), 'hesitation watched on a pointed step')
  ok(!shouldWatchHesitation({ ...base, offered: true }), 'only one offer per point')
  ok(!shouldWatchHesitation({ ...base, secure: true }), 'no hesitation on the PIN screen')
  ok(!shouldWatchHesitation({ ...base, modal: true }), 'no hesitation behind a STOP / confirm')
  ok(!shouldWatchHesitation({ ...base, sessionActive: false }), 'no hesitation outside a session')
  ok(!shouldWatchHesitation({ ...base, listening: true }), 'no hesitation while listening')
  ok(!shouldWatchHesitation({ ...base, speaking: true }), 'hesitation paused while a Sahay line plays (1930, not understood)')

  // --- safety triggers (CONTRACTS section 11) ----------------------------------------
  ok(opensMessageThread({ screen: 'messages.inbox' }, { screen: 'messages.thread', thread: 'cbi' }), 'opening a thread checks it')
  ok(!opensMessageThread({ screen: 'messages.thread', thread: 'cbi' }, { screen: 'messages.thread', thread: 'cbi' }), 'same thread is not re-checked')
  ok(opensMessageThread({ screen: 'messages.thread', thread: 'cbi' }, { screen: 'messages.thread', thread: 'bank_otp' }), 'another thread is checked')
  ok(opensPaylinkReview({ screen: 'messages.thread' }, { screen: 'bank.review', paylinkThread: 'cbi' }), 'pay link review is checked')
  ok(!opensPaylinkReview({ screen: 'bank.amount' }, { screen: 'bank.review', paylinkThread: null }), 'a session review is not a pay link')
  ok(!frontendRunsSafety('send_money'), 'inside send_money the engine runs the rules')
  ok(frontendRunsSafety(null) && frontendRunsSafety('video_call'), 'outside send_money the frontend checks')
  ok(enablesPay(g('point', { target_element_id: 'bank.review.pay' })), 'a point at Pay enables it')
  ok(!enablesPay(g('point', { target_element_id: 'bank.review.cancel' })), 'pointing elsewhere does not enable Pay')
  ok(disablesPay(g('stop')) && disablesPay(g('ask_family')), 'stop / ask_family keep Pay inert')

  // F3 (invariant 8): EVERY fresh bank.review outside a send_money session gets a payment check.
  ok(reviewCheckFor({ screen: 'bank.amount' }, { screen: 'bank.review' }, null) === 'payment', 'no session: an ordinary review is checked')
  ok(reviewCheckFor({ screen: 'bank.amount' }, { screen: 'bank.review' }, 'video_call') === 'payment', 'video_call session: an ordinary review is checked')
  ok(reviewCheckFor({ screen: 'bank.amount' }, { screen: 'bank.review' }, 'stop_switch') === 'payment', 'stop_switch session: an ordinary review is checked')
  ok(reviewCheckFor({ screen: 'bank.amount' }, { screen: 'bank.review' }, 'send_money') === null, 'send_money session: the engine checks at review_pay')
  ok(reviewCheckFor({ screen: 'messages.thread' }, { screen: 'bank.review', paylinkThread: 'cbi' }, 'send_money') === 'paylink', 'a pay link is checked in every session (its payee is not the session\'s)')
  ok(reviewCheckFor({ screen: 'bank.review' }, { screen: 'bank.review' }, null) === null, 'staying on the review does not re-check')
  ok(reviewCheckFor({ screen: 'bank.pin' }, { screen: 'bank.review' }, null) === 'payment', 'back from the PIN screen re-checks')
  const scamNew = paymentCheckFields({ contact_id: 'new', payee_masked: 'xxxxxx7741', amount: '30000' })
  ok(
    scamNew?.payee_contact_id === 'new' && scamNew.payee_masked === 'xxxxxx7741' && scamNew.amount === 30000 && scamNew.thread_id === null,
    'Send -> new payee -> ₹30,000 is checked as new / masked / 30000',
  )
  const toChinna = paymentCheckFields({ contact_id: 'chinna', payee_masked: null, amount: '500' })
  ok(toChinna?.payee_contact_id === 'chinna' && toChinna.payee_masked === null && toChinna.amount === 500, 'a family payee is sent without a masked number')
  const link = paymentCheckFields({ contact_id: 'new', payee_masked: 'xxxxxx7741', amount: '30000', paylink: { thread_id: 'cbi', payee_masked: 'xxxxxx7741', amount: 30000 } })
  ok(link?.thread_id === 'cbi' && link.payee_contact_id === 'new' && link.amount === 30000, 'a pay link uses the link (and its thread)')
  ok(paymentCheckFields({ contact_id: 'new', payee_masked: null, amount: '30000' }) === null, 'new payee without a masked number: nothing checkable (Pay stays inert)')
  ok(paymentCheckFields({ contact_id: null, amount: '500' }) === null, 'no payee: nothing checkable')
  ok(paymentCheckFields({ contact_id: 'chinna', amount: '' })?.amount === null, 'no readable amount -> null (the rules treat it as unknown)')
  const payPoint = g('point', { target_element_id: 'bank.review.pay' })
  ok(engineMayEnablePay(payPoint, { replay: false, paylinkReview: false }), 'the engine\'s point at Pay lifts the lock')
  ok(!engineMayEnablePay(payPoint, { replay: true, paylinkReview: false }), 'a "slower" replay never lifts the lock')
  ok(!engineMayEnablePay(payPoint, { replay: false, paylinkReview: true }), 'the engine never lifts the lock on a pay-link review')

  // F4: a message thread is checked whenever it opens, in a send_money session too.
  for (const task of [null, 'video_call', 'send_money', 'stop_switch'] as const) {
    ok(
      frontendSafetyChecks({ screen: 'messages.inbox' }, { screen: 'messages.thread', thread: 'cbi' }, task).message,
      `opening the scam SMS runs the message check (session ${task ?? 'none'})`,
    )
  }
  ok(frontendSafetyChecks({ screen: 'bank.amount' }, { screen: 'bank.review' }, 'send_money').review === null, 'send_money review: no duplicate payment check')

  // A1: every ask_family carries its approval_id; the line decides pending vs final.
  ok(askFamilyStatus({ line_id: 'approval_ask_family__chinna', approval_id: 'ap-1' }) === 'pending', 'approval_ask_family -> pending (poll)')
  ok(askFamilyStatus({ line_id: 'approval_declined__chinna', approval_id: 'ap-1' }) === 'declined', 'approval_declined WITH an approval_id is still final')
  ok(askFamilyStatus({ line_id: 'approval_declined', approval_id: 'ap-1' }) === 'declined', 'approval_declined (no variant) is final')
  ok(askFamilyStatus({ line_id: 'approval_waiting', approval_id: 'ap-1' }) === 'pending', 'approval_waiting -> pending')
  ok(askFamilyStatus({ line_id: null, approval_id: null }) === 'declined', 'no approval to wait for -> declined')

  // --- voice outcomes and tiles ------------------------------------------------------
  const confirm = g('confirm_intent', { contact_id: 'chinna' })
  const vc = interpretVoice({ intent: 'video_call', contact_id: 'chinna', amount: 500, guidance: confirm })
  ok(vc.kind === 'confirm' && vc.intent.task_id === 'video_call' && vc.intent.amount === undefined, 'video call never carries an amount')
  const sm = interpretVoice({ intent: 'send_money', contact_id: 'chinna', amount: 500, guidance: confirm })
  ok(sm.kind === 'confirm' && sm.intent.amount === 500, 'send money keeps its amount')
  ok(interpretVoice({ intent: 'unknown', contact_id: null, amount: null, guidance: confirm }).kind === 'tiles', 'unknown -> tiles')
  ok(interpretVoice({ intent: 'video_call', contact_id: null, amount: null, guidance: confirm }).kind === 'tiles', 'no person -> tiles')
  ok(interpretVoice({ intent: 'im_lost', contact_id: null, amount: null, guidance: confirm }).kind === 'lost', 'im_lost -> take me back')
  ok(interpretVoice({ intent: 'video_call', contact_id: 'chinna', amount: null, guidance: null }).kind === 'tiles', 'no confirm item -> tiles')
  ok(interpretVoice({ intent: 'small_talk', contact_id: null, amount: null, guidance: confirm }).kind === 'ack', 'small_talk -> spoken reply, no tiles')
  ok(TILES.length === 4 && TILES.every((t) => /^[a-z][a-z0-9_]*$/.test(t.id)), 'four tiles with sid-safe ids')
  ok(tileIntent(TILES[0])?.task_id === 'video_call' && tileIntent(TILES[3]) === null, 'tile intents')
  // --- trusted person (DemoState.trusted_person, no hard-coded map) -----------------
  ok(trustedPersonFor({ trusted_person: 'chinna' }) === 'chinna', 'trusted person comes from DemoState')
  ok(trustedPersonFor({ trusted_person: 'ravi' }) === 'ravi', 'any elder: whatever DemoState says')
  ok(trustedPersonFor({ trusted_person: null }) === null && trustedPersonFor(null) === null && trustedPersonFor({}) === null, 'unknown -> null, never a guess')
  ok(callFamilyTarget('chinna').screen === 'call.voice.ringing' && callFamilyTarget('chinna').params.contact_id === 'chinna', 'call family rings the trusted person')
  ok(callFamilyTarget(null).screen === 'phone.favourites' && callFamilyTarget('new').screen === 'phone.favourites', 'unknown person -> her family list')
  ok(placeIcon('home.main') === 'house' && placeIcon('phone.keypad') === 'keypad' && placeIcon('bank.home') === 'bank', 'place icons')

  // --- answer offers (practice_ready, stop_switch_offer) ----------------------------
  const ready = g('offer', { line_id: 'practice_ready__chinna', contact_id: 'chinna' })
  const sso = g('offer', { line_id: 'stop_switch_offer' })
  const helpOffer = g('offer', { line_id: 'generic_offer_help', target_element_id: 'phone.fav.chinna' })
  ok(lineBase('practice_ready__chinna') === 'practice_ready' && lineBase('stop_switch_offer') === 'stop_switch_offer' && lineBase(null) === '', 'line base drops the variant')
  ok(isAnswerOffer(ready) && isAnswerOffer(sso), 'practice_ready and stop_switch_offer need an answer')
  ok(!isAnswerOffer(helpOffer), 'the hesitation offer (with a target) is not a question')
  ok(!isAnswerOffer(g('point', { line_id: 'stop_switch_offer' })), 'only offer items are answer offers')
  const readyIntent = offerAnswerIntent(ready, 'ravi')
  ok(
    readyIntent?.task_id === 'send_money' && readyIntent.contact_id === 'chinna' && readyIntent.amount === PRACTICE_READY_AMOUNT && readyIntent.practice === false,
    'practice_ready tick = a real ₹10 send_money to the person the line names',
  )
  ok(offerAnswerIntent(g('offer', { line_id: 'practice_ready' }), 'ravi')?.contact_id === 'ravi', 'practice_ready without contact uses the trusted person')
  ok(offerAnswerIntent(g('offer', { line_id: 'practice_ready' }), null) === null, 'practice_ready with nobody known starts nothing')
  ok(offerAnswerIntent(sso, null)?.task_id === 'stop_switch', 'stop_switch_offer tick = the stop_switch task')
  ok(offerAnswerIntent(helpOffer, 'chinna') === null, 'a hesitation offer starts nothing')
  const split = splitAnswerOffers([g('stop', { contact_id: 'chinna' }), sso])
  ok(split.play.length === 1 && split.play[0].action === 'stop' && split.offers.length === 1, 'stop plays now; the Stop Switch offer is held')
  ok(offersStopSwitchAfterStop({ FEATURE_STOP_SWITCH: true }, false), 'flag on + switch off -> offer after a STOP')
  ok(!offersStopSwitchAfterStop({ FEATURE_STOP_SWITCH: true }, true), 'switch already on -> no offer')
  ok(!offersStopSwitchAfterStop({ FEATURE_STOP_SWITCH: false }, false) && !offersStopSwitchAfterStop(null, false), 'flag off -> no offer')

  // --- memory badge (one source of truth) ---------------------------------------------
  ok(memoryOffline({ source: 'cache' }, { source: 'hindsight' }), 'trace source cache -> memory offline')
  ok(!memoryOffline({ source: 'hindsight' }, { source: 'cache' }), 'the newest trace wins over the demo state')
  ok(memoryOffline(null, { source: 'cache' }), 'before any guidance, DemoState.source decides')
  ok(!memoryOffline({ source: 'off' }, null) && !memoryOffline(null, null), 'memory OFF / nothing yet is not "offline"')

  // --- Stop Switch page -----------------------------------------------------------------
  ok(safetyScreenFor('bank.safety', true) === 'bank.safety.on', 'switch on: the safety page shows ON')
  ok(safetyScreenFor('bank.safety.on', false) === 'bank.safety', 'switch off: never shows ON')
  ok(safetyScreenFor('bank.safety', false) === 'bank.safety' && safetyScreenFor('bank.home', true) === 'bank.home', 'other screens unchanged')

  // --- routes and Director beats ---------------------------------------------------
  for (const r of ['picker', 'phone', 'family', 'demo', 'dashboard', 'compare'] as const) {
    ok(parseHash(hashFor(r)).route === r, `route ${r} round-trips`)
  }
  ok(parseHash('#/dashboard/notebook').tab === 'notebook', 'dashboard tab parsed')
  ok(parseHash(hashFor('family', 'alerts')).tab === 'alerts', 'family tab round-trips')
  for (const b of ['2', '3', '5', '7', '7b']) {
    ok(beatPlan(b).route === 'demo', `beat ${b} opens the demo page (phone + judge column), not the grandparent page`)
  }
  ok(parseHash('#/nonsense').route === 'picker', 'unknown hash -> picker')
  const b7 = beatPlan('7')
  ok(b7.sms === 'cbi' && b7.open === 'messages.inbox' && b7.demo?.day === 12 && b7.demo?.memory === 'on', 'beat 7 = Day 12 + scam SMS + inbox')
  const b7b = beatPlan('7b')
  ok(
    b7b.start?.task_id === 'send_money' && b7b.start.contact_id === 'new' && b7b.start.amount === 15000 && b7b.newPayeeMasked === 'xxxxxx3210',
    'beat 7b = new payee ₹15,000',
  )
  ok(beatPlan('5').demo?.memory === 'off' && beatPlan('5').demo?.day === 12, 'beat 5 = Day 12 memory off')
  ok(beatPlan('2').demo?.day === 1, 'beat 2 = Day 1')
  ok(beatPlan('4').route === 'dashboard' && beatPlan('4').tab === 'notebook', 'beat 4 = Notebook')
  ok(beatPlan('8').tab === 'chart' && beatPlan('6').route === 'compare', 'beats 6 and 8')
  ok(beatPlan('6').reset === true, 'beat 6 resets first (a finished Beat 3 changes the Day-12 plan)')
  ok(beatPlan('1').reset === true && beatPlan('1').route === 'picker' && beatPlan('1').demo.day === 1, 'beat 1 = Reset + face picker, ready for Day 1')
  for (const b of ['1', '2', '3', '4', '5', '6', '7', '7b', '8']) {
    const d = beatPlan(b).demo
    ok(d.elder_id === 'amma' && (d.day === 1 || d.day === 12) && (d.memory === 'on' || d.memory === 'off'), `beat ${b} sets elder, day and memory`)
  }
  ok(beatPlan('3').demo.day === 12 && beatPlan('3').demo.memory === 'on', 'beat 3 = Day 12 memory on')
  ok(beatPlan('6').demo.day === 12 && beatPlan('7b').demo.day === 12 && beatPlan('8').demo.day === 12, 'beats 6, 7b, 8 on Day 12')
  ok(!beatPlan('2').reset && !beatPlan('7').reset, 'only beat 1 resets')

  return fails
}

/** Throw with every failure listed (for a dev page or a node run). */
export function assertSessionSelfCheck(): void {
  const fails = runSessionSelfCheck()
  if (fails.length) throw new Error(`session self-check failed:\n- ${fails.join('\n- ')}`)
}
