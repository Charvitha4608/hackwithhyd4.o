/**
 * Guidance player: plays a GuidanceResponse's items IN ORDER (CONTRACTS section 6).
 *
 * point / warn / correct  spotlight + finger + line, after wait_ms_before_hint
 *                         (null = silent: nothing unless she asks or hesitates)
 * rescue                  calm line, no finger (the next item points)
 * praise / celebrate      line (+ confetti for celebrate)
 * offer                   gentle pulse on the target + line
 * stop / ask_family / confirm_intent / blind
 *                         the controller presents the view (onPresent), the player says the line
 *
 * Audio priority per item: clip_url -> audio_url -> subtitle only (about 60 ms per character,
 * at least 1.6 s). A newer play() or interrupt() cancels the current one at once: the newest
 * guidance always wins, and a tap before a hint's wait ends cancels that hint.
 */
import { playUrl, sleep, stopAudio } from '../audio/audio'
import type { Guidance } from '../contracts'
import {
  SLOW_PAUSE_MS,
  audioChoices,
  countsAsHint,
  hintDelayMs,
  isVoiced,
  resetsRepeat,
  splitSentences,
  subtitleHoldMs,
  type Playable,
} from './match'
import { NO_VISUAL, type SahayUiApi, type SahayUiState, type Visual } from './uiStore'

export interface PlayOptions {
  /** "slower": pauses between chunks and items; the voice itself is never slowed */
  slow?: boolean
  /** visuals only (the identical audio was just replayed by "repeat") */
  muteAudio?: boolean
  /** a replay she asked for ("slower"): show the hint at once instead of after its wait */
  ignoreWait?: boolean
}

export type PlayOutcome = 'done' | 'cancelled'

export interface PlayerHooks {
  /** a point/correct/offer's finger or line has appeared (drives the next tap's hint_shown) */
  onHintShown?: (item: Guidance) => void
  /** stop / ask_family / confirm_intent / blind: the controller shows its view */
  onPresent?: (item: Guidance) => void
  /** a Sahay line started (true) or every line has finished (false): pauses hesitation */
  onSpeaking?: (speaking: boolean) => void
}

export class GuidancePlayer {
  private readonly ui: SahayUiApi
  private readonly hooks: PlayerHooks
  private abort: AbortController | null = null
  private visualKey = 0
  /** the voiced items of the last response that spoke (for "repeat") */
  private lastVoiced: Playable[] = []
  /** lines being voiced right now (an aborted line may finish after the next one started) */
  private speakingCount = 0

  constructor(ui: SahayUiApi, hooks: PlayerHooks = {}) {
    this.ui = ui
    this.hooks = hooks
  }

  /** Play items in order. Resolves 'done', or 'cancelled' if something newer interrupted it. */
  async play(items: readonly Guidance[], opts: PlayOptions = {}): Promise<PlayOutcome> {
    this.cancelPlayback()
    const ac = new AbortController()
    this.abort = ac
    // Every new response replaces what "repeat" says, even a silent one (an L3 point): repeat must
    // never replay an older step's line about a button that is no longer the target.
    if (resetsRepeat(items, !!opts.muteAudio)) this.lastVoiced = []
    if (items.length) this.patch({ chips: [] })
    for (const item of items) {
      if (ac.signal.aborted) return 'cancelled'
      const ok = await this.playItem(item, ac.signal, opts)
      if (!ok) return 'cancelled'
    }
    if (this.abort === ac) this.abort = null
    return 'done'
  }

  /** Say one line outside guidance (1930 button, "not understood"), no visuals. */
  async say(line: Playable, opts: PlayOptions = {}): Promise<PlayOutcome> {
    this.cancelPlayback()
    const ac = new AbortController()
    this.abort = ac
    const ok = await this.voice(line, ac.signal, opts, false)
    if (this.abort === ac) this.abort = null
    return ok ? 'done' : 'cancelled'
  }

  /** "Repeat": replay the identical audio of the last response that spoke (no visual change). */
  async replay(opts: PlayOptions = {}): Promise<PlayOutcome> {
    const lines = [...this.lastVoiced]
    this.cancelPlayback()
    const ac = new AbortController()
    this.abort = ac
    for (const line of lines) {
      if (!(await this.voice(line, ac.signal, opts, false))) return 'cancelled'
    }
    if (this.abort === ac) this.abort = null
    return 'done'
  }

  /** A tap (or the mic): stop talking, hide the finger and spotlight. Views stay. */
  interrupt(): Visual {
    const prev = this.ui.getState().visual
    this.cancelPlayback()
    this.patch({ visual: NO_VISUAL, subtitle: null, voice: null, chips: [] })
    return prev
  }

  /** Put a visual back without speaking (a neutral tap got an empty response). */
  restore(v: Visual): void {
    if (v.kind === 'none') return
    this.patch({ visual: { ...v, key: ++this.visualKey } })
  }

  /** Cancel audio and timers only. */
  cancelPlayback(): void {
    if (this.abort) {
      this.abort.abort()
      this.abort = null
    }
    stopAudio()
  }

  get hasSomethingToRepeat(): boolean {
    return this.lastVoiced.length > 0
  }

  // -------------------------------------------------------------------------

  private patch(p: Partial<SahayUiState>): void {
    this.ui.getState().patch(p)
  }

  private show(kind: Visual['kind'], item: Guidance, finger: boolean): void {
    this.patch({
      visual: {
        kind,
        target: item.target_element_id ?? null,
        action: item.action,
        finger,
        light: (item.allowed?.length ?? 0) > 0,
        key: ++this.visualKey,
      },
    })
  }

  private async playItem(item: Guidance, signal: AbortSignal, opts: PlayOptions): Promise<boolean> {
    if (item.chips?.length) this.patch({ chips: item.chips })
    switch (item.action) {
      case 'point':
      case 'warn':
      case 'correct': {
        this.patch({ currentTarget: item.target_element_id ?? null, visual: NO_VISUAL })
        const wait = hintDelayMs(item, { ignoreWait: opts.ignoreWait })
        if (wait === null) return true // silent (L3): help only if she asks or hesitates
        if (wait > 0 && !(await sleep(wait, signal))) return false
        if (item.target_element_id) this.show('spotlight', item, true)
        if (countsAsHint(item.action)) this.hooks.onHintShown?.(item)
        return this.voice(item, signal, opts, true)
      }
      case 'offer': {
        if (item.target_element_id) {
          this.patch({ currentTarget: item.target_element_id })
          this.show('pulse', item, false)
        }
        this.hooks.onHintShown?.(item)
        return this.voice(item, signal, opts, true)
      }
      case 'rescue':
      case 'praise':
        this.patch({ visual: NO_VISUAL })
        return this.voice(item, signal, opts, true)
      case 'celebrate':
        this.patch({ visual: NO_VISUAL, celebrate: true, currentTarget: null })
        return this.voice(item, signal, opts, true)
      case 'blind':
        this.patch({ visual: NO_VISUAL, blind: true, currentTarget: null })
        this.hooks.onPresent?.(item)
        return this.voice(item, signal, opts, true)
      case 'stop':
      case 'ask_family':
      case 'confirm_intent':
        this.patch({ visual: NO_VISUAL })
        this.hooks.onPresent?.(item)
        return this.voice(item, signal, opts, true)
      default:
        return true
    }
  }

  /**
   * Say one item: clip -> mp3 -> subtitle only. Returns false if cancelled.
   * `remember`: part of a response (kept for "repeat").
   */
  private async voice(p: Playable, signal: AbortSignal, opts: PlayOptions, remember: boolean): Promise<boolean> {
    if (!isVoiced(p)) return !signal.aborted
    if (opts.muteAudio) return !signal.aborted
    if (signal.aborted) return false
    if (this.speakingCount++ === 0) this.hooks.onSpeaking?.(true)
    try {
      return await this.voiceNow(p, signal, opts, remember)
    } finally {
      if (--this.speakingCount === 0) this.hooks.onSpeaking?.(false)
    }
  }

  /** Is a line being voiced right now? */
  get speaking(): boolean {
    return this.speakingCount > 0
  }

  private async voiceNow(p: Playable, signal: AbortSignal, opts: PlayOptions, remember: boolean): Promise<boolean> {
    if (remember) this.lastVoiced.push({ line_id: p.line_id, audio_url: p.audio_url, clip_url: p.clip_url, subtitle_en: p.subtitle_en })
    const text = p.subtitle_en?.trim() || null
    let played = false
    for (const choice of audioChoices(p)) {
      this.patch({ subtitle: text, voice: choice.kind === 'clip' ? 'clip' : 'sahay' })
      const r = await playUrl(choice.url, signal)
      if (r === 'aborted') return this.clearVoice(false)
      if (r === 'ended') {
        played = true
        break
      }
    }
    if (!played && text) {
      this.patch({ voice: null })
      const chunks = opts.slow ? splitSentences(text) : [text]
      for (let i = 0; i < chunks.length; i++) {
        this.patch({ subtitle: chunks[i] })
        if (!(await sleep(subtitleHoldMs(chunks[i]), signal))) return this.clearVoice(false)
        if (opts.slow && i < chunks.length - 1 && !(await sleep(SLOW_PAUSE_MS, signal))) return this.clearVoice(false)
      }
    }
    this.clearVoice(true)
    if (opts.slow && !(await sleep(SLOW_PAUSE_MS, signal))) return false
    return !signal.aborted
  }

  private clearVoice(ok: boolean): boolean {
    this.patch({ subtitle: null, voice: null })
    return ok
  }
}
