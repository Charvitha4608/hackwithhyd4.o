/**
 * Sahay's own UI state: what the overlay draws (spotlight, finger, STOP, confirm, ...) and what
 * the judge column shows (memory trace, snapshot, learned today).
 *
 * Why a store separate from the phone store: the phone must work without Sahay (dev page, split
 * screen), and the overlay must never be part of readScreen(). The controller and the player are
 * the only writers; components only read.
 */
import { createStore, type StoreApi } from 'zustand'
import type {
  Action,
  ApprovalState,
  Chip,
  DemoState,
  Guidance,
  MemoryTrace,
  PlannedStep,
  RecalledItem,
  ScreenId,
  ScreenSnapshot,
  SessionEndResponse,
  SessionProgress,
  Slug,
  TaskId,
  VoiceIntentResponse,
} from '../contracts'
import type { StartIntent } from './match'

export type VisualKind = 'none' | 'spotlight' | 'pulse'

export interface Visual {
  kind: VisualKind
  target: string | null
  action: Action | null
  /** the animated finger is drawn (point / warn / correct) */
  finger: boolean
  /** lighter dimming: the step has neutral taps (e.g. amount keys) that must stay visible */
  light: boolean
  /** bumps on every new visual so animations restart */
  key: number
}

export const NO_VISUAL: Visual = { kind: 'none', target: null, action: null, finger: false, light: false, key: 0 }

export type VoiceSource = 'clip' | 'sahay' | null

export interface ConfirmView {
  guidance: Guidance
  /**
   * intent: start a task on tick · take_me_back: do the one navigation on tick ·
   * offer: an answer offer (practice_ready, stop_switch_offer); tick starts `intent`
   */
  purpose: 'intent' | 'take_me_back' | 'offer'
  intent: StartIntent | null
  navigateTo: ScreenId | null
}

export interface StopView {
  guidance: Guidance
  chips: Chip[]
  /** where the STOP came from (judge panel) */
  origin: 'session' | 'message' | 'payment'
}

export interface AskFamilyView {
  guidance: Guidance
  approvalId: string | null
  status: ApprovalState
  contactId: Slug | null
}

export type Listening = 'idle' | 'recording' | 'thinking'

export interface SahayUiState {
  sessionId: string | null
  taskId: TaskId | null
  contactId: Slug | null
  practice: boolean
  plan: PlannedStep[]
  progress: SessionProgress | null
  /** a session/start or session/end request is in flight */
  busy: boolean

  visual: Visual
  subtitle: string | null
  chips: Chip[]
  voice: VoiceSource
  blind: boolean
  celebrate: boolean
  confirm: ConfirmView | null
  tiles: boolean
  stop: StopView | null
  askFamily: AskFamilyView | null

  /** "What Sahay learned today" after the last session (judge column) */
  learned: SessionEndResponse | null
  listening: Listening

  /** judge panels */
  trace: MemoryTrace | null
  lastRecalled: RecalledItem[]
  snapshot: ScreenSnapshot | null
  /** the element Sahay is pointing at, even when silent (ScreenAsSahayReadsIt) */
  currentTarget: string | null
  lastIntent: VoiceIntentResponse | null

  demo: DemoState | null
  flags: Record<string, boolean> | null
  /** last problem, for the judge column (never shown on the phone) */
  error: string | null
}

export interface SahayUiActions {
  patch: (p: Partial<SahayUiState>) => void
  /** Clear every on-phone view (keeps judge data and the demo state). */
  clearViews: () => void
}

export type SahayUi = SahayUiState & SahayUiActions
export type SahayUiApi = StoreApi<SahayUi>

export const INITIAL_UI: SahayUiState = {
  sessionId: null,
  taskId: null,
  contactId: null,
  practice: false,
  plan: [],
  progress: null,
  busy: false,
  visual: NO_VISUAL,
  subtitle: null,
  chips: [],
  voice: null,
  blind: false,
  celebrate: false,
  confirm: null,
  tiles: false,
  stop: null,
  askFamily: null,
  learned: null,
  listening: 'idle',
  trace: null,
  lastRecalled: [],
  snapshot: null,
  currentTarget: null,
  lastIntent: null,
  demo: null,
  flags: null,
  error: null,
}

export function createSahayUi(): SahayUiApi {
  return createStore<SahayUi>()((set) => ({
    ...INITIAL_UI,
    patch: (p) => set(p),
    clearViews: () =>
      set({
        visual: NO_VISUAL,
        subtitle: null,
        chips: [],
        voice: null,
        blind: false,
        celebrate: false,
        confirm: null,
        tiles: false,
        stop: null,
        askFamily: null,
        currentTarget: null,
      }),
  }))
}

/** Is a full-screen Sahay view up (blocks hesitation)? */
export function hasModal(s: SahayUiState): boolean {
  return !!(s.confirm || s.tiles || s.stop || s.askFamily || s.celebrate)
}
