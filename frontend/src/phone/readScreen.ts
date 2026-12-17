/**
 * readScreen(): what Android's TalkBack would see on the simulated phone (CONTRACTS section 3).
 *
 * Labels only, never message content: an element's label comes from its `data-label` (an
 * English, TalkBack-style name such as "star" or a contact id), never from its text. On a
 * secure screen (bank.pin) Sahay is blind: `{secure: true, elements: []}`.
 *
 * The output must pass the backend's pydantic `ScreenSnapshot` (no extra fields, id patterns,
 * label 1-40 chars, value digits only), so buildSnapshot() normalises everything and drops
 * what would be rejected instead of sending it.
 */
import {
  ELEMENT_ID_PATTERN,
  SCREEN_ID_PATTERN,
  type Colour,
  type Role,
  type ScreenElement,
  type ScreenSnapshot,
} from '../contracts'
import { PHONE_HEIGHT, PHONE_WIDTH } from '../config'
import { isCatalogueElement } from './catalogue'
import { isSecureElement, isSecureScreen } from './secure'

export { isSecureScreen, isSecureElement }

const COLOURS: readonly Colour[] = ['green', 'red', 'grey', 'blue', 'yellow', 'orange', 'purple', 'white', 'black']
const ROLES: readonly Role[] = ['button', 'tab', 'icon', 'photo', 'key', 'text', 'input', 'link', 'list_item']
const VALUE_RE = /^[0-9,.]*$/
const MAX_LABEL = 40
const MAX_VALUE = 12

/** Selector of the phone frame (PhoneShell's outer 390x844 element). */
export const FRAME_SELECTOR = '[data-phone-frame]'
/** Selector of the Android system bar inside the frame. */
export const NAV_SELECTOR = '[data-phone-nav]'

/** One element as collected from the DOM, before validation (pure input to buildSnapshot). */
export interface RawElement {
  id: string
  role?: string | null
  label?: string | null
  icon?: string | null
  colour?: string | null
  /** frame px, unscaled */
  bbox: [number, number, number, number]
  tappable: boolean
  value?: string | null
}

/** Readable fallback label from an id: phone.contact.btn.video -> "video". */
function fallbackLabel(id: string): string {
  return id.slice(id.lastIndexOf('.') + 1).replace(/_/g, ' ')
}

function clampBox([x1, y1, x2, y2]: [number, number, number, number]): [number, number, number, number] {
  const cx = (v: number) => Math.round(Math.min(PHONE_WIDTH, Math.max(0, v)))
  const cy = (v: number) => Math.round(Math.min(PHONE_HEIGHT, Math.max(0, v)))
  return [cx(x1), cy(y1), cx(x2), cy(y2)]
}

/**
 * Pure: normalise raw elements into a contract-valid ScreenSnapshot.
 * Drops ids that fail the pattern or belong to the secure PIN pad; de-duplicates ids (first wins).
 */
export function buildSnapshot(screenId: string, raw: readonly RawElement[]): ScreenSnapshot {
  if (isSecureScreen(screenId)) return { screen_id: screenId, secure: true, elements: [] }
  const seen = new Set<string>()
  const elements: ScreenElement[] = []
  for (const r of raw) {
    if (!ELEMENT_ID_PATTERN.test(r.id) || isSecureElement(r.id) || seen.has(r.id)) continue
    seen.add(r.id)
    const label = (r.label?.trim() || fallbackLabel(r.id)).slice(0, MAX_LABEL)
    const el: ScreenElement = {
      id: r.id,
      role: ROLES.includes(r.role as Role) ? (r.role as Role) : 'button',
      label: label || 'item',
      icon: r.icon || null,
      colour: COLOURS.includes(r.colour as Colour) ? (r.colour as Colour) : null,
      bbox: clampBox(r.bbox),
      tappable: r.tappable,
    }
    if (r.value != null && r.value !== '' && VALUE_RE.test(r.value) && r.value.length <= MAX_VALUE) el.value = r.value
    elements.push(el)
  }
  return { screen_id: screenId, secure: false, elements }
}

/** Scale factor of the frame (rendered width / 390), 1 when unknown. */
export function frameScale(frame: Element): number {
  const w = frame.getBoundingClientRect().width
  return w > 0 ? w / PHONE_WIDTH : 1
}

/** An element's bbox in unscaled frame px. */
export function frameBox(el: Element, frame: Element): [number, number, number, number] {
  const f = frame.getBoundingClientRect()
  const r = el.getBoundingClientRect()
  const s = frameScale(frame)
  return [(r.left - f.left) / s, (r.top - f.top) / s, (r.right - f.left) / s, (r.bottom - f.top) / s]
}

function rawFrom(el: HTMLElement, frame: Element): RawElement {
  const d = el.dataset
  return {
    id: d.sid ?? '',
    role: d.role ?? null,
    label: d.label ?? null,
    icon: d.icon ?? null,
    colour: d.colour ?? null,
    bbox: frameBox(el, frame),
    tappable: d.tappable !== 'false',
    value: d.value ?? null,
  }
}

/** Find the phone frame: inside `root` if given, else the first one in the document. */
export function findFrame(root?: ParentNode | null): HTMLElement | null {
  const scope: ParentNode = root ?? document
  if (root instanceof HTMLElement && root.matches(FRAME_SELECTOR)) return root
  return scope.querySelector<HTMLElement>(FRAME_SELECTOR) ?? (root instanceof HTMLElement ? root.closest<HTMLElement>(FRAME_SELECTOR) : null)
}

/**
 * Read the current screen like TalkBack. `root` = the phone frame or anything containing it
 * (defaults to the document). Returns home.main with no elements if no phone is mounted.
 */
export function readScreen(root?: HTMLElement | null): ScreenSnapshot {
  const frame = findFrame(root)
  const screenEl = frame?.querySelector<HTMLElement>('[data-screen]') ?? null
  const screenId = screenEl?.dataset.screen ?? ''
  if (!frame || !screenEl || !SCREEN_ID_PATTERN.test(screenId)) return { screen_id: 'home.main', secure: false, elements: [] }
  if (isSecureScreen(screenId) || screenEl.dataset.secure === 'true') return { screen_id: screenId, secure: true, elements: [] }
  const nodes = [
    ...screenEl.querySelectorAll<HTMLElement>('[data-sid]'),
    ...frame.querySelectorAll<HTMLElement>(`${NAV_SELECTOR} [data-sid]`),
  ]
  return buildSnapshot(screenId, nodes.map((n) => rawFrom(n, frame)))
}

/** readScreen() after React has committed and the browser has laid out the new screen. */
export function readScreenAfterRender(root?: HTMLElement | null): Promise<ScreenSnapshot> {
  return new Promise((resolve) => {
    requestAnimationFrame(() => requestAnimationFrame(() => resolve(readScreen(root))))
  })
}

/** Frame-px bbox of one element by data-sid (for the overlay's spotlight and finger). */
export function elementBox(sid: string, root?: HTMLElement | null): [number, number, number, number] | null {
  const frame = findFrame(root)
  if (!frame) return null
  const el = frame.querySelector(`[data-sid="${CSS.escape(sid)}"]`)
  return el ? clampBox(frameBox(el, frame)) : null
}

/**
 * Developer check: problems that would make the backend reject this snapshot or that break the
 * contract (ids outside the CONTRACTS section 2 catalogue, tappable targets under 48 px, ...).
 * Empty list = fine. Used by the dev page; never blocks anything at runtime.
 */
export function validateSnapshot(snap: ScreenSnapshot): string[] {
  const problems: string[] = []
  if (!SCREEN_ID_PATTERN.test(snap.screen_id)) problems.push(`bad screen id ${snap.screen_id}`)
  if (snap.secure && (snap.elements?.length ?? 0) > 0) problems.push('secure screen exposes elements')
  for (const e of snap.elements ?? []) {
    if (!ELEMENT_ID_PATTERN.test(e.id)) problems.push(`bad element id ${e.id}`)
    if (!isCatalogueElement(snap.screen_id, e.id)) problems.push(`${e.id} is not in the catalogue for ${snap.screen_id}`)
    if (e.label.length < 1 || e.label.length > MAX_LABEL) problems.push(`${e.id} label length ${e.label.length}`)
    const [x1, y1, x2, y2] = e.bbox
    if (e.tappable && (x2 - x1 < 48 || y2 - y1 < 48)) problems.push(`${e.id} is smaller than 48 px (${x2 - x1}x${y2 - y1})`)
    if (e.value != null && !VALUE_RE.test(e.value)) problems.push(`${e.id} value is not digits`)
  }
  return problems
}
