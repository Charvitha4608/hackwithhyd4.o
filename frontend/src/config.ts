/**
 * Frontend config + feature flags.
 *
 * Flags mirror backend/app/config.py (docs/CONTRACTS.md section 14). Each one is read from
 * import.meta.env.VITE_<NAME> at build time and keeps the same default as the backend.
 * At runtime the backend's /api/health `flags` field is the source of truth: the app should
 * prefer it once loaded (these build-time values are only the offline fallback).
 * A broken feature is switched off here, not hot-fixed on stage.
 */

/**
 * Same rule as backend/app/config.py _env_bool: absent or blank -> default,
 * "1"/"true"/"yes"/"on" (any case) -> true, anything else -> false.
 */
export function parseFlag(value: string | undefined, defaultValue: boolean): boolean {
  if (value === undefined) return defaultValue
  const v = value.trim().toLowerCase()
  if (v === '') return defaultValue
  return v === '1' || v === 'true' || v === 'yes' || v === 'on'
}

// Static property access so Vite can replace each value at build time.
export const FEATURE_COMMUNITY = parseFlag(import.meta.env.VITE_FEATURE_COMMUNITY, true)
export const FEATURE_SOFT_LOCK_L0 = parseFlag(import.meta.env.VITE_FEATURE_SOFT_LOCK_L0, false)
export const FEATURE_UNSEEN_APP = parseFlag(import.meta.env.VITE_FEATURE_UNSEEN_APP, false)
export const FEATURE_APPROVAL = parseFlag(import.meta.env.VITE_FEATURE_APPROVAL, true)
export const FEATURE_PRACTICE = parseFlag(import.meta.env.VITE_FEATURE_PRACTICE, true)
export const FEATURE_PROMISES = parseFlag(import.meta.env.VITE_FEATURE_PROMISES, true)
export const FEATURE_CLIPS = parseFlag(import.meta.env.VITE_FEATURE_CLIPS, true)
export const FEATURE_NOTEBOOK = parseFlag(import.meta.env.VITE_FEATURE_NOTEBOOK, true)
export const FEATURE_RUSTY = parseFlag(import.meta.env.VITE_FEATURE_RUSTY, false)
export const FEATURE_STOP_SWITCH = parseFlag(import.meta.env.VITE_FEATURE_STOP_SWITCH, false)

/** All flags in one place (judge panel / debugging). */
export const FEATURES = {
  FEATURE_COMMUNITY,
  FEATURE_SOFT_LOCK_L0,
  FEATURE_UNSEEN_APP,
  FEATURE_APPROVAL,
  FEATURE_PRACTICE,
  FEATURE_PROMISES,
  FEATURE_CLIPS,
  FEATURE_NOTEBOOK,
  FEATURE_RUSTY,
  FEATURE_STOP_SWITCH,
} as const

export type FeatureName = keyof typeof FEATURES

/** Simulated phone frame in CSS pixels; every ScreenElement.bbox uses this space. */
export const PHONE_WIDTH = 390
export const PHONE_HEIGHT = 844

/** No tap for this long on a step = a "hesitation" event (offers help; nothing ever times out). */
export const HESITATION_MS = 8000

/** Vite proxies /api to the backend on :8000. */
export const API_BASE = '/api'

/** Demo Director controls are shown only when the URL has ?director=1. */
export function isDirectorMode(): boolean {
  if (typeof window === 'undefined') return false
  return new URLSearchParams(window.location.search).get('director') === '1'
}
