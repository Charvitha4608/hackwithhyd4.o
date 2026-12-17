/**
 * The phone's screen and element catalogue: a typed copy of docs/CONTRACTS.md section 2.
 *
 * Why a copy: the transition table, the screens and the self-check (transitions.check.ts) all
 * need the same list, and a single module keeps them from drifting. If CONTRACTS section 2
 * changes, change this file first; `checkCatalogue()` then reports every screen or transition
 * that no longer matches.
 */
import type { ElementId, ScreenId, Slug } from '../contracts'

/** Family contacts shown on the phone (data/personas/family.json, fictional). */
export const CONTACT_IDS = ['chinna', 'ravi', 'lakshmi', 'dr_rao'] as const
export type ContactId = (typeof CONTACT_IDS)[number]

/** Elders who can pick their face on the face picker. */
export const ELDER_IDS = ['amma', 'nanna'] as const

/** The reserved slot for a payee who is not in the family list (CONTRACTS section 1). */
export const NEW_PAYEE = 'new'

/** Threads the Messages app knows how to draw an avatar for (data/scam_messages.json). */
export const KNOWN_THREADS = ['cbi', 'bank_otp'] as const

/** Default masked number for a new payee when the session did not supply one (Beat 7b). */
export const DEFAULT_NEW_PAYEE_MASKED = 'xxxxxx3210'

export function isContactId(id: string | null | undefined): id is ContactId {
  return !!id && (CONTACT_IDS as readonly string[]).includes(id)
}

/** URL of a person's illustrated portrait in public/photos (contacts and elders alike). */
export function photoUrl(personId: Slug): string {
  return `/photos/${personId}.svg`
}

/** Every screen id in CONTRACTS section 2, in a stable order. */
export const SCREEN_IDS = [
  'home.main',
  'phone.keypad',
  'phone.recents',
  'phone.favourites',
  'phone.contact',
  'call.video.ringing',
  'call.voice.ringing',
  'bank.home',
  'bank.payees',
  'bank.amount',
  'bank.review',
  'bank.pin',
  'bank.success',
  'bank.safety',
  'bank.safety.on',
  'messages.inbox',
  'messages.thread',
  'chat.list',
  'chat.thread',
] as const satisfies readonly ScreenId[]
export type PhoneScreenId = (typeof SCREEN_IDS)[number]

export function isPhoneScreen(id: string): id is PhoneScreenId {
  return (SCREEN_IDS as readonly string[]).includes(id)
}

/** The Android system bar, present on every screen (outside the [data-screen] root). */
export const NAV_IDS = ['nav.btn.back', 'nav.btn.home', 'nav.btn.recents'] as const

const PHONE_TABS = ['phone.tab.favourites', 'phone.tab.recents', 'phone.tab.keypad'] as const
const KEYPAD_KEYS = [
  ...['0', '1', '2', '3', '4', '5', '6', '7', '8', '9'].map((d) => `phone.keypad.key.${d}`),
  'phone.keypad.key.star',
  'phone.keypad.key.hash',
]
const AMOUNT_KEYS = [
  ...['0', '1', '2', '3', '4', '5', '6', '7', '8', '9'].map((d) => `bank.amount.key.${d}`),
  'bank.amount.key.del',
]

export interface ScreenCatalogueEntry {
  /** tappable element ids (concrete; contact and thread slots expanded) */
  tappable: readonly ElementId[]
  /** non-tappable ids the screen must expose (labels the engine reads) */
  info: readonly ElementId[]
}

/**
 * Tappable and informational element ids per screen (system-bar ids excluded; see NAV_IDS).
 * Messages items depend on the inbox, so the catalogue lists the two known threads.
 */
export const CATALOGUE: Readonly<Record<PhoneScreenId, ScreenCatalogueEntry>> = {
  'home.main': {
    tappable: ['home.app.messages', 'home.app.bank', 'home.app.phone', 'home.app.chat'],
    info: [],
  },
  'phone.keypad': { tappable: [...KEYPAD_KEYS, 'phone.keypad.call', ...PHONE_TABS], info: [] },
  'phone.recents': { tappable: [...CONTACT_IDS.map((c) => `phone.recent.${c}`), ...PHONE_TABS], info: [] },
  'phone.favourites': { tappable: [...CONTACT_IDS.map((c) => `phone.fav.${c}`), ...PHONE_TABS], info: [] },
  'phone.contact': {
    tappable: ['phone.contact.btn.voice', 'phone.contact.btn.video'],
    info: ['phone.contact.photo'],
  },
  'call.video.ringing': { tappable: ['call.btn.end', 'call.btn.mute', 'call.btn.camera'], info: ['call.info.photo'] },
  'call.voice.ringing': { tappable: ['call.btn.end', 'call.btn.mute', 'call.btn.camera'], info: ['call.info.photo'] },
  'bank.home': { tappable: ['bank.btn.home', 'bank.btn.send', 'bank.btn.safety'], info: ['bank.home.balance'] },
  'bank.payees': {
    tappable: ['bank.btn.home', ...CONTACT_IDS.map((c) => `bank.payee.${c}`), 'bank.payee.new'],
    info: [],
  },
  'bank.amount': { tappable: ['bank.btn.home', ...AMOUNT_KEYS, 'bank.amount.next'], info: ['bank.amount.display'] },
  'bank.review': {
    tappable: ['bank.btn.home', 'bank.review.pay', 'bank.review.cancel'],
    info: ['bank.review.photo', 'bank.review.amount'],
  },
  // Secure: no element ids at all (the PIN keys never carry a data-sid).
  'bank.pin': { tappable: [], info: [] },
  'bank.success': { tappable: ['bank.success.done'], info: [] },
  'bank.safety': { tappable: ['bank.btn.home', 'bank.safety.stop_switch'], info: [] },
  'bank.safety.on': { tappable: ['bank.btn.home', 'bank.safety.stop_switch'], info: [] },
  'messages.inbox': { tappable: KNOWN_THREADS.map((t) => `messages.item.${t}`), info: [] },
  'messages.thread': { tappable: ['messages.thread.paylink', 'messages.thread.back'], info: [] },
  'chat.list': { tappable: CONTACT_IDS.map((c) => `chat.item.${c}`), info: [] },
  'chat.thread': { tappable: ['chat.thread.btn.video'], info: [] },
}

/** Prefixes of element families whose last segment is a slot (contact or thread id). */
export const SLOT_PREFIXES = [
  'phone.recent.',
  'phone.fav.',
  'bank.payee.',
  'messages.item.',
  'chat.item.',
] as const

/** True if `id` is a catalogue element on `screen` (slot families accept any slug). */
export function isCatalogueElement(screen: string, id: string): boolean {
  if ((NAV_IDS as readonly string[]).includes(id)) return true
  if (!isPhoneScreen(screen)) return false
  const entry = CATALOGUE[screen]
  if (entry.tappable.includes(id) || entry.info.includes(id)) return true
  return SLOT_PREFIXES.some(
    (p) => id.startsWith(p) && entry.tappable.some((t) => t.startsWith(p)) && /^[a-z][a-z0-9_]{0,39}$/.test(id.slice(p.length)),
  )
}
