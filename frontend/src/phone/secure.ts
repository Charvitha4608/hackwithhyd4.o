/**
 * FLAG_SECURE-style screens (CONTRACTS section 3). Kept in its own tiny module so both the store
 * and readScreen() use one definition without importing each other.
 */
import { SECURE_ELEMENT_PREFIXES, SECURE_SCREENS } from '../contracts'

/** True on screens where Sahay is blind: no elements reported, no taps reported. */
export function isSecureScreen(screenId: string | null | undefined): boolean {
  return !!screenId && SECURE_SCREENS.includes(screenId)
}

/** True for element ids that must never leave the browser (PIN keys). */
export function isSecureElement(elementId: string): boolean {
  return SECURE_ELEMENT_PREFIXES.some((p) => elementId.startsWith(p))
}
