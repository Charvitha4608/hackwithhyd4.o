/**
 * English labels for the family dashboard and judge tools.
 *
 * Why a lookup table: the backend speaks in slugs (kc ids, task ids, levels). Families and judges
 * need plain words. Unknown slugs fall back to a readable form of the slug, so a new kc never
 * breaks a page; add it here when it appears.
 */
import type { PracticeStage, TaskId } from '../contracts'

/** Knowledge components (one per task-map step; mastery is per kc, never per task). */
export const KC_LABELS: Record<string, string> = {
  open_phone_app: 'Opens the Phone app',
  find_star: 'Finds the star (Favourites)',
  find_contact_photo: "Taps the person's photo",
  find_video_button: 'Finds the video-call button',
  open_bank_app: 'Opens DemoBank',
  bank_find_send: 'Finds the Send button',
  bank_choose_payee: 'Chooses who to pay',
  bank_enter_amount: 'Types the amount',
  bank_review_and_pay: 'Checks and presses Pay herself',
  bank_enter_pin_alone: 'Types her secret number alone',
  bank_find_safety: 'Finds the safety shield',
  bank_stop_switch: 'Turns on the Stop Switch',
}

export const TASK_LABELS: Record<TaskId | string, string> = {
  video_call: 'Video call',
  send_money: 'Send money',
  stop_switch: 'Stop Switch',
}

/** Turn an unknown slug into readable words: "bank_find_send" -> "Bank find send". */
export function humanise(slug: string): string {
  const words = slug.replace(/[_-]+/g, ' ').trim()
  return words ? words[0].toUpperCase() + words.slice(1) : slug
}

export const kcLabel = (kc: string): string => KC_LABELS[kc] ?? humanise(kc)
export const taskLabel = (task: string): string => TASK_LABELS[task] ?? humanise(task)

export interface LevelMeta {
  level: 0 | 1 | 2 | 3
  short: string
  long: string
  /** the level in plain words, for the family page (no L-codes) */
  plain: string
  /** Tailwind background class for the filled bar segment (one calm hue, light -> dark). */
  fill: string
}

/** CONTRACTS section 10.4: L0 full guidance ... L3 silent. One hue, light to dark (magnitude). */
export const LEVELS: readonly LevelMeta[] = [
  { level: 0, short: 'L0', long: 'Full guidance (finger + full sentence)', plain: 'Needs full help', fill: 'bg-sky-300' },
  { level: 1, short: 'L1', long: 'Short hint after 3 s', plain: 'Needs a short hint', fill: 'bg-sky-500' },
  { level: 2, short: 'L2', long: '"You know this one", hint only after a pause', plain: 'Almost on her own', fill: 'bg-sky-700' },
  { level: 3, short: 'L3', long: 'Does it alone (silent, cheer at the end)', plain: 'Does it alone', fill: 'bg-sky-900' },
]

export function levelMeta(level: number): LevelMeta {
  const clamped = Math.max(0, Math.min(3, Math.round(level)))
  return LEVELS[clamped]
}

export interface StageMeta {
  stage: PracticeStage
  title: string
  explain: string
}

/** Practice -> Ready -> Doing it for real (CONTRACTS section 7, Practice row). */
export const PRACTICE_STAGES: readonly StageMeta[] = [
  { stage: 'practice', title: 'Practice', explain: 'Practising with pretend money.' },
  {
    stage: 'ready',
    title: 'Ready',
    explain: '3 practice runs in a row with no slip at the payee, amount or Pay step.',
  },
  { stage: 'real', title: 'Doing it for real', explain: 'Has completed a real payment with DemoBank.' },
]
