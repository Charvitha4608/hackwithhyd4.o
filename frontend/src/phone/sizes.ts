/**
 * Frame-px sizes that the UX rules depend on (AGENTS 7: the main target of each step >= 72 px,
 * nothing tappable under 48 px). Pure constants, asserted by transitions.check.ts, so a size
 * that the engine can point the finger at cannot silently shrink below the floor again.
 *
 * Every size is in the unscaled 390x844 frame space. The phone page shows the frame at scale 1
 * (PHONE_PAGE_SCALE), so frame px = CSS px there and the floors hold on screen too.
 */

/** Nothing tappable under this (AGENTS 7). */
export const MIN_TAP_PX = 48
/** The main target of a step, and anything a rescue points the finger at. */
export const MAIN_TARGET_PX = 72

/** Android system bar buttons (nav.btn.back is the target of rescue_go_back). */
export const NAV_BTN_H_PX = 72
export const NAV_BTN_W_PX = 88
/** System-bar height; the screen area is PHONE_HEIGHT - NAV_BAR_PX tall. */
export const NAV_BAR_PX = 80
export const STATUS_BAR_PX = 32

/** DemoBank square icon buttons: bank.btn.home (home_base of send_money / stop_switch) and
 * bank.review.cancel (target of sm_amount_mismatch). */
export const BANK_ICON_BTN_PX = 72
/** DemoBank top bar, tall enough for the icon buttons. */
export const BANK_HEADER_PX = 80

/** The #/phone page never shrinks the phone: the page scrolls instead (sizes stay real). */
export const PHONE_PAGE_SCALE = 1

/**
 * Scale for fitting an outerW x outerH frame into availW x availH, clamped to
 * [minScale, maxScale]. minScale wins over the fit, so a caller that needs real sizes passes 1.
 */
export function fitScale(availW: number, availH: number, outerW: number, outerH: number, maxScale = 1, minScale = 0.3): number {
  const s = Math.min(availW / outerW, availH / outerH, maxScale)
  const fit = Number.isFinite(s) ? s : 1
  return Math.min(maxScale, Math.max(minScale, fit))
}

/** On-screen CSS px of a frame-px size at a given scale. */
export function onScreenPx(framePx: number, scale: number): number {
  return framePx * scale
}
