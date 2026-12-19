/**
 * The simulated phone's state (zustand) and the small API the session controller drives.
 *
 * Why a separate phone store: the phone must work on its own (dev page, Director, judges
 * clicking around) and must never depend on the backend to know where a tap lands. Navigation
 * is delegated to the pure table in phone/transitions.ts; this store only holds the result and
 * calls the controller's hooks:
 *
 * - `setTapHandler(fn)`   every reported tap, with the screen shown AFTER it (CONTRACTS section 5)
 * - `setTapGuard(fn)`     soft lock: return false and the tap is ignored (still reported, see below)
 * - `setScreenHandler(fn)` screen changes that were NOT caused by a reported tap
 *                          (navigate(), leaving the secure PIN screen): the controller sends a
 *                          `screen` event for these.
 *
 * Privacy: the PIN never enters this store (it lives in the PIN component's local state only),
 * and no tap is ever reported while the secure screen is showing (invariant 4, CONTRACTS section 3).
 */
import { createContext, createElement, useContext, type ReactNode } from 'react'
import { createStore, useStore, type StoreApi } from 'zustand'
import { DEFAULT_LANGUAGE } from './contracts'
import type { ElementId, InboxMessage, Language, MemoryMode, PayLink, ScreenId, Slug } from './contracts'
import { DEFAULT_NEW_PAYEE_MASKED, isPhoneScreen } from './phone/catalogue'
import { isSecureScreen } from './phone/secure'
import {
  HOME,
  afterPinEntered,
  locationFor,
  payDisabledAfterMove,
  safetyScreenFor,
  transition,
  type HistoryEntry,
  type PhoneLocation,
  type PhoneParams,
  type TransitionContext,
} from './phone/transitions'

// ---------------------------------------------------------------------------
// hook types
// ---------------------------------------------------------------------------

export interface TapInfo {
  /** screen the tap happened on */
  beforeScreenId: ScreenId
  /** true when the tap guard (soft lock) refused it: the phone did not move */
  ignored: boolean
  /** true when the screen id changed */
  changed: boolean
  /** false when no transition rule exists for this element on this screen (a no-op tap) */
  matched: boolean
}

/**
 * Called for every tap on a non-secure screen, including system-bar taps and taps the guard
 * ignored (then `afterScreenId === beforeScreenId`, which is what the engine needs for a
 * `correct_line`, CONTRACTS section 4). Called synchronously after the store has updated; call
 * `readScreenAfterRender()` to get the after-screen snapshot once React has painted it.
 */
export type TapHandler = (elementId: ElementId, afterScreenId: ScreenId, info: TapInfo) => void

/** Soft lock. Return false to ignore the tap (the phone stays put but must never crash). */
export type TapGuard = (elementId: ElementId) => boolean

/**
 * Why the screen changed without a reported tap:
 * - `navigate`: navigate() was called (take me back, Director, voice-opened app)
 * - `secure_exit`: the phone left the secure PIN screen (PIN done, or a system-bar press there)
 */
export type ScreenChangeCause = 'navigate' | 'secure_exit'
export type ScreenHandler = (screenId: ScreenId, cause: ScreenChangeCause) => void

export interface TapResult {
  accepted: boolean
  beforeScreenId: ScreenId
  afterScreenId: ScreenId
  changed: boolean
}

export interface NavigateOptions {
  /**
   * `canonical` (default): rebuild the back stack as if she had walked there.
   * `push`: keep the current screen under the new one. `replace`: swap the current screen.
   */
  history?: 'canonical' | 'push' | 'replace'
  /** do not call the screen handler (e.g. returning to home.main before session/start) */
  silent?: boolean
}

// ---------------------------------------------------------------------------
// state
// ---------------------------------------------------------------------------

export interface PhoneState {
  /** current screen id (data-screen of the screen root) */
  screen: ScreenId
  /** values the current screen draws (contact, typed amount, pay link, ...) */
  params: PhoneParams
  /** back stack for nav.btn.back (oldest first) */
  history: readonly HistoryEntry[]

  /** practice mode: pretend money, watermark and a different background */
  practice: boolean
  /**
   * bank.review.pay is inert (every fresh review until a gate allows it, STOP, or waiting for
   * family approval); taps are still reported
   */
  payDisabled: boolean
  /** DemoBank Stop Switch */
  stopSwitchOn: boolean
  /** masked number used when she picks the grey "new payee" silhouette */
  newPayeeMasked: string
  /** DemoBank balance in rupees (real-mode payments reduce it; practice never does) */
  balance: number

  /** SMS threads, newest first. Text is written by OTHER people (the one allowed text) */
  inbox: InboxMessage[]
  /** thread ids already opened (no unread dot) */
  readThreads: Slug[]

  /** status-bar time, digits only (HH:MM from the SimClock) */
  statusTime: string

  /** judge toggles */
  subtitles: boolean
  blurText: boolean
  /** the language she speaks into the microphone; sent with POST /voice/intent */
  language: Language
  /** small names under icons, in the elder's language (src/i18n.tsx) */
  smallNames: boolean

  /** who is using the phone, and the demo day / memory switch */
  elderId: Slug | null
  day: number
  memory: MemoryMode

  /** last tap for debugging panels (never includes PIN keys: those are not taps) */
  lastTap: { elementId: ElementId; before: ScreenId; after: ScreenId; ignored: boolean } | null
  /** count of taps the guard ignored (overlays can wobble the spotlight on change) */
  ignoredTaps: number
}

export interface PhoneActions {
  /** A tap on a data-sid element (the phone's own buttons call this). */
  tap: (elementId: ElementId) => TapResult
  /** Jump straight to a screen (take me back, Director, voice-opened app). */
  navigate: (screenId: ScreenId, params?: PhoneParams, opts?: NavigateOptions) => void
  /** Called by the PIN screen once 4 digits are typed. The PIN is NOT passed. */
  completePin: () => void

  setTapHandler: (fn: TapHandler | null) => void
  setTapGuard: (fn: TapGuard | null) => void
  setScreenHandler: (fn: ScreenHandler | null) => void

  setPractice: (on: boolean) => void
  setPayDisabled: (disabled: boolean) => void
  setStopSwitch: (on: boolean) => void
  setNewPayeeMasked: (masked: string | null) => void
  setBalance: (rupees: number) => void

  /** Add (or replace, by thread_id) an SMS; it goes to the top of the inbox, unread. */
  addInboxMessage: (msg: InboxMessage) => void
  removeInboxMessage: (threadId: Slug) => void
  clearInbox: () => void

  setStatusTime: (hhmm: string) => void
  setSubtitles: (on: boolean) => void
  setBlurText: (on: boolean) => void
  setLanguage: (language: Language) => void
  setSmallNames: (on: boolean) => void
  setElder: (elderId: Slug | null) => void
  setDay: (day: number) => void
  setMemory: (mode: MemoryMode) => void

  /** Back to home.main with an empty back stack; keeps inbox, toggles and elder. */
  resetPhone: () => void
  /** Everything back to defaults (Director reset). Hooks stay installed. */
  resetAll: () => void
}

export type PhoneStore = PhoneState & PhoneActions

const INITIAL: PhoneState = {
  screen: HOME.screen,
  params: HOME.params,
  history: HOME.history,
  practice: false,
  payDisabled: false,
  stopSwitchOn: false,
  newPayeeMasked: DEFAULT_NEW_PAYEE_MASKED,
  balance: 48250,
  inbox: [],
  readThreads: [],
  statusTime: '18:00',
  // Off: the phone has no words (invariant 9). Judges switch them on; a line with no audio at
  // all still shows its subtitle (speech-out ladder, see session/match.ts showSubtitle).
  subtitles: false,
  blurText: false,
  language: DEFAULT_LANGUAGE,
  // On: a short name under each icon in her own language (src/i18n.tsx). The icons, colours,
  // positions and spoken lines are unchanged, so a non-reader loses nothing.
  smallNames: true,
  elderId: null,
  day: 1,
  memory: 'on',
  lastTap: null,
  ignoredTaps: 0,
}

/** Masked payee as the contract allows it, or null. */
const MASKED_RE = /^[xX*]{4,}[0-9]{4}$/
const HHMM_RE = /^[0-9]{1,2}:[0-9]{2}$/

/** Build the transition context from state (pure). */
export function contextOf(s: Pick<PhoneState, 'inbox' | 'payDisabled' | 'stopSwitchOn' | 'newPayeeMasked'>): TransitionContext {
  const paylinks: Record<Slug, PayLink | null | undefined> = {}
  for (const m of s.inbox) paylinks[m.thread_id] = m.paylink ?? null
  return {
    paylinks,
    payDisabled: s.payDisabled,
    stopSwitchOn: s.stopSwitchOn,
    newPayeeMasked: s.newPayeeMasked,
  }
}

function locationOf(s: PhoneState): PhoneLocation {
  return { screen: s.screen, params: s.params, history: s.history }
}

export type PhoneStoreApi = StoreApi<PhoneStore>

/**
 * Create an independent phone (its own screen, inbox and hooks). The app normally uses the
 * global `phoneStore`; a split-screen comparison (Amma vs Nanna) mounts a second one through
 * <PhoneShell store={...}>.
 */
export function createPhoneStore(initial: Partial<PhoneState> = {}): PhoneStoreApi {
  return createStore<PhoneStore>()((set, get) => {
    // Hooks live outside the reactive state: they are functions, and swapping one must not
    // re-render every screen. One set per phone instance.
    const hooks: { tap: TapHandler | null; guard: TapGuard | null; screen: ScreenHandler | null } = {
      tap: null,
      guard: null,
      screen: null,
    }

    /** Apply a location; notify the screen handler when the screen id changed. */
    const moveTo = (loc: PhoneLocation, cause: ScreenChangeCause | null) => {
      const { screen: before, payDisabled } = get()
      set({
        screen: loc.screen,
        params: loc.params,
        history: loc.history,
        payDisabled: payDisabledAfterMove(before, loc.screen, payDisabled),
      })
      if (cause && hooks.screen && loc.screen !== before) hooks.screen(loc.screen, cause)
    }

    return {
      ...INITIAL,
      ...initial,

      tap: (elementId) => {
        const s = get()
        const before = s.screen

        // Secure screen: nothing is ever reported. Only the system bar can move the phone off it
        // (the PIN keys do not even call tap()); leaving it is announced as a screen change.
        if (isSecureScreen(before)) {
          if (!elementId.startsWith('nav.')) return { accepted: false, beforeScreenId: before, afterScreenId: before, changed: false }
          const out = transition(locationOf(s), elementId, contextOf(s))
          moveTo(out.location, 'secure_exit')
          return { accepted: true, beforeScreenId: before, afterScreenId: out.location.screen, changed: out.changed }
        }

        if (hooks.guard && hooks.guard(elementId) === false) {
          set({ lastTap: { elementId, before, after: before, ignored: true }, ignoredTaps: s.ignoredTaps + 1 })
          hooks.tap?.(elementId, before, { beforeScreenId: before, ignored: true, changed: false, matched: false })
          return { accepted: false, beforeScreenId: before, afterScreenId: before, changed: false }
        }

        const out = transition(locationOf(s), elementId, contextOf(s))
        const patch: Partial<PhoneState> = {
          screen: out.location.screen,
          params: out.location.params,
          history: out.location.history,
          payDisabled: payDisabledAfterMove(before, out.location.screen, s.payDisabled),
          lastTap: { elementId, before, after: out.location.screen, ignored: false },
        }
        if (out.effects.stopSwitch !== undefined) patch.stopSwitchOn = out.effects.stopSwitch
        const read = out.effects.readThread
        if (read && !s.readThreads.includes(read)) patch.readThreads = [...s.readThreads, read]
        set(patch)
        hooks.tap?.(elementId, out.location.screen, {
          beforeScreenId: before,
          ignored: false,
          changed: out.changed,
          matched: out.matched,
        })
        return { accepted: true, beforeScreenId: before, afterScreenId: out.location.screen, changed: out.changed }
      },

      navigate: (requested, params = {}, opts = {}) => {
        const s = get()
        // The Stop Switch page shows the switch as it is (on survives every jump in the session).
        const screenId = safetyScreenFor(requested, s.stopSwitchOn)
        if (!isPhoneScreen(screenId)) {
          console.warn(`phone: navigate() to unknown screen ${screenId} ignored`)
          return
        }
        const mode = opts.history ?? 'canonical'
        let loc: PhoneLocation
        if (mode === 'push') loc = { screen: screenId, params, history: [...s.history, { screen: s.screen, params: s.params }] }
        else if (mode === 'replace') loc = { screen: screenId, params, history: s.history }
        else loc = locationFor(screenId, params)
        moveTo(loc, opts.silent ? null : isSecureScreen(s.screen) ? 'secure_exit' : 'navigate')
      },

      completePin: () => {
        const s = get()
        if (s.screen !== 'bank.pin') return
        const loc = afterPinEntered(locationOf(s))
        const amount = Number(s.params.amount ?? 0)
        // Pretend money in practice: the balance never moves.
        if (!s.practice && Number.isFinite(amount) && amount > 0) set({ balance: Math.max(0, s.balance - amount) })
        moveTo(loc, 'secure_exit')
      },

      setTapHandler: (fn) => {
        hooks.tap = fn
      },
      setTapGuard: (fn) => {
        hooks.guard = fn
      },
      setScreenHandler: (fn) => {
        hooks.screen = fn
      },

      setPractice: (on) => set({ practice: on }),
      setPayDisabled: (disabled) => set({ payDisabled: disabled }),
      setStopSwitch: (on) => set({ stopSwitchOn: on }),
      setNewPayeeMasked: (masked) =>
        set({ newPayeeMasked: masked && MASKED_RE.test(masked) ? masked : DEFAULT_NEW_PAYEE_MASKED }),
      setBalance: (rupees) => set({ balance: Math.max(0, Math.round(rupees)) }),

      addInboxMessage: (msg) =>
        set((s) => ({
          inbox: [msg, ...s.inbox.filter((m) => m.thread_id !== msg.thread_id)],
          readThreads: s.readThreads.filter((t) => t !== msg.thread_id),
        })),
      removeInboxMessage: (threadId) => set((s) => ({ inbox: s.inbox.filter((m) => m.thread_id !== threadId) })),
      clearInbox: () => set({ inbox: [], readThreads: [] }),

      setStatusTime: (hhmm) => {
        if (HHMM_RE.test(hhmm)) set({ statusTime: hhmm })
      },
      setSubtitles: (on) => set({ subtitles: on }),
      setBlurText: (on) => set({ blurText: on }),
      setLanguage: (language) => set({ language }),
      setSmallNames: (on) => set({ smallNames: on }),
      setElder: (elderId) => set({ elderId }),
      setDay: (day) => set({ day: Math.max(1, Math.round(day)) }),
      setMemory: (mode) => set({ memory: mode }),

      resetPhone: () => set({ screen: HOME.screen, params: HOME.params, history: HOME.history, payDisabled: false, lastTap: null }),
      resetAll: () => set({ ...INITIAL, ...initial }),
    }
  })
}

/** The phone the app shows (and the one the session controller drives). */
export const phoneStore: PhoneStoreApi = createPhoneStore()

const PhoneStoreContext = createContext<PhoneStoreApi | null>(null)

/** Scope the phone components below to another store instance (split screen). */
export function PhoneStoreProvider({ store, children }: { store: PhoneStoreApi; children?: ReactNode }) {
  return createElement(PhoneStoreContext.Provider, { value: store }, children)
}

/** The store instance the current component tree uses (context, else the global phone). */
export function usePhoneStoreApi(): PhoneStoreApi {
  return useContext(PhoneStoreContext) ?? phoneStore
}

/**
 * React hook: select from the phone store (context-aware). Outside React, use
 * `usePhoneStore.getState()` / `phoneStore.getState()` for the global phone.
 */
export const usePhoneStore = Object.assign(
  function usePhoneStore<T>(selector: (s: PhoneStore) => T): T {
    return useStore(usePhoneStoreApi(), selector)
  },
  {
    getState: phoneStore.getState,
    setState: phoneStore.setState,
    subscribe: phoneStore.subscribe,
  },
)

// ---------------------------------------------------------------------------
// selectors (stable, for components)
// ---------------------------------------------------------------------------

/** The message shown on messages.thread, if any. */
export const selectOpenThread = (s: PhoneState): InboxMessage | null =>
  s.params.thread_id ? (s.inbox.find((m) => m.thread_id === s.params.thread_id) ?? null) : null

/** HH:MM in IST from an ISO date-time with offset (SimClock `sim_now`), for setStatusTime(). */
export function hhmmFromIso(iso: string): string | null {
  const m = /T([0-9]{2}):([0-9]{2})/.exec(iso)
  return m ? `${m[1]}:${m[2]}` : null
}
