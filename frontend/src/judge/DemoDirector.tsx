/**
 * Demo Director: the hidden panel the narrator uses to jump beats and skip the microphone.
 *
 * Hidden by default so judges never see it: shown with ?director=1 or by pressing D (ignored while
 * typing in a text field). It only reports intents through callbacks; the caller performs them
 * (POST /demo/reset, /demo/scam_sms, /voice/intent_text, demo state changes).
 * "Pretend she said…" sends her words as text, exactly as if the speech ladder had heard them.
 */
import { useEffect, useState, type FormEvent } from 'react'
import { isDirectorMode } from '../config'
import { Icon } from '../dashboard/icons'
import { BUTTON_BASE, BUTTON_PRIMARY, FOCUS_RING } from '../dashboard/shared'

export type DirectorBeat = '1' | '2' | '3' | '4' | '5' | '6' | '7' | '8' | '7b'

export const DIRECTOR_BEATS: readonly { beat: DirectorBeat; label: string }[] = [
  { beat: '1', label: 'Hook' },
  { beat: '2', label: 'Day 1' },
  { beat: '3', label: 'Day 12' },
  { beat: '4', label: 'Notebook' },
  { beat: '5', label: 'Memory OFF' },
  { beat: '6', label: 'Amma vs Nanna' },
  { beat: '7', label: 'Scam STOP' },
  { beat: '7b', label: 'Family approval' },
  { beat: '8', label: 'Close' },
]

/**
 * The Director's own button looks. Each is BUTTON_BASE plus ONE background and ONE text colour:
 * stacking a dark background on BUTTON_SECONDARY (which already sets bg-white text-slate-800)
 * left two buttons as blank white boxes, because Tailwind picks between clashing utilities by
 * stylesheet order, not by class order.
 */
const DIRECTOR_AMBER = `${BUTTON_BASE} bg-amber-600 text-white hover:bg-amber-700`
const DIRECTOR_DARK = `${BUTTON_BASE} bg-slate-800 text-white ring-2 ring-slate-600 hover:bg-slate-700`

/** Lines from docs/DEMO_SCRIPT.md, in English (the fakes and the alias matcher understand them). */
export const PRETEND_PHRASES: readonly string[] = [
  'video call chinna',
  'send 500 rupees to chinna',
  'send 15000 to a new number',
  "I'm lost",
]

/** Is the keyboard focus in a place where "d" is typing, not a shortcut? */
function isTypingTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false
  const tag = target.tagName
  return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || target.isContentEditable
}

/** Visible when the URL has ?director=1; the D key toggles it. Returns [visible, setVisible]. */
export function useDirectorVisible(): [boolean, (v: boolean) => void] {
  const [visible, setVisible] = useState<boolean>(() => isDirectorMode())
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (e.key !== 'd' && e.key !== 'D') return
      if (e.ctrlKey || e.metaKey || e.altKey || e.repeat || isTypingTarget(e.target)) return
      setVisible((v) => !v)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])
  return [visible, setVisible]
}

export interface DirectorBusy {
  beat?: boolean
  sms?: boolean
  reset?: boolean
  pretend?: boolean
  warmup?: boolean
}

export interface DemoDirectorProps {
  onJumpBeat: (beat: DirectorBeat) => void
  /** "cbi" = the scam SMS; "bank_otp" = the legitimate OTP SMS (must NOT stop) */
  onScamSms: (threadId: 'cbi' | 'bank_otp') => void
  onReset: () => void
  onPretend: (text: string) => void
  /**
   * Ping every service before presenting. The deployed backend sleeps on Render's free tier and
   * takes about a minute to wake, so the narrator presses this before the slot rather than
   * discovering a cold start on stage.
   */
  onWarmUp?: () => void
  busy?: DirectorBusy
  /** override visibility; omit to use ?director=1 / the D key */
  visible?: boolean
  onClose?: () => void
  /** last outcome to show the narrator, e.g. "reset: cleared 6 things" */
  status?: string | null
  currentBeat?: DirectorBeat | null
}

export function DemoDirector({
  onJumpBeat,
  onScamSms,
  onReset,
  onPretend,
  onWarmUp,
  busy = {},
  visible,
  onClose,
  status,
  currentBeat = null,
}: DemoDirectorProps) {
  const [hookVisible, setHookVisible] = useDirectorVisible()
  const shown = visible ?? hookVisible
  const [text, setText] = useState('')

  if (!shown) return null

  function submit(e: FormEvent) {
    e.preventDefault()
    const t = text.trim()
    if (!t || busy.pretend) return
    onPretend(t)
    setText('')
  }

  const close = () => (onClose ? onClose() : setHookVisible(false))

  return (
    <aside
      aria-label="Demo Director"
      className="fixed bottom-4 right-4 z-50 flex max-h-[90vh] w-[28rem] max-w-[95vw] flex-col gap-4 overflow-y-auto rounded-2xl bg-slate-900 p-5 text-white shadow-2xl ring-2 ring-slate-700"
    >
      <header className="flex items-center justify-between">
        <h2 className="text-xl font-bold">Director <span className="text-sm font-normal text-slate-400">(D toggles)</span></h2>
        <button
          type="button"
          onClick={close}
          aria-label="Hide the Director panel"
          className={`inline-flex h-12 w-12 items-center justify-center rounded-xl bg-slate-800 hover:bg-slate-700 ${FOCUS_RING}`}
        >
          <Icon name="cross" />
        </button>
      </header>

      <section aria-label="Jump to beat">
        <h3 className="mb-2 text-sm font-bold uppercase tracking-wide text-slate-400">Beats</h3>
        <div className="grid grid-cols-3 gap-2">
          {DIRECTOR_BEATS.map((b) => (
            <button
              key={b.beat}
              type="button"
              disabled={busy.beat}
              onClick={() => onJumpBeat(b.beat)}
              aria-label={`Jump to beat ${b.beat}: ${b.label}`}
              aria-current={currentBeat === b.beat ? 'step' : undefined}
              className={`flex min-h-14 flex-col items-center justify-center rounded-xl px-2 text-center leading-tight disabled:opacity-50 ${FOCUS_RING} ${
                currentBeat === b.beat ? 'bg-sky-600' : 'bg-slate-800 hover:bg-slate-700'
              }`}
            >
              <span className="text-lg font-extrabold">{b.beat}</span>
              <span className="text-xs text-slate-300">{b.label}</span>
            </button>
          ))}
        </div>
      </section>

      <section aria-label="Messages and reset" className="flex flex-col gap-2">
        <button type="button" disabled={busy.sms} onClick={() => onScamSms('cbi')} className={DIRECTOR_AMBER}>
          <Icon name="bell" /> Trigger scam SMS
        </button>
        <button type="button" disabled={busy.sms} onClick={() => onScamSms('bank_otp')} className={DIRECTOR_DARK}>
          <Icon name="lock" /> Deliver legit OTP SMS
        </button>
        <button type="button" disabled={busy.reset} onClick={onReset} className={DIRECTOR_DARK}>
          <Icon name="refresh" /> {busy.reset ? 'Resetting…' : 'Reset demo'}
        </button>
        {onWarmUp ? (
          <button type="button" disabled={busy.warmup} onClick={onWarmUp} className={DIRECTOR_DARK}>
            <Icon name="bolt" /> {busy.warmup ? 'Warming up…' : 'Warm up services'}
          </button>
        ) : null}
      </section>

      <section aria-label="Pretend she said">
        <h3 className="mb-2 text-sm font-bold uppercase tracking-wide text-slate-400">Pretend she said…</h3>
        <div className="flex flex-col gap-2">
          {PRETEND_PHRASES.map((p) => (
            <button
              key={p}
              type="button"
              disabled={busy.pretend}
              onClick={() => onPretend(p)}
              aria-label={`Pretend she said: ${p}`}
              className={`min-h-12 rounded-xl bg-slate-800 px-4 text-left text-lg hover:bg-slate-700 disabled:opacity-50 ${FOCUS_RING}`}
            >
              “{p}”
            </button>
          ))}
        </div>
        <form onSubmit={submit} className="mt-2 flex gap-2">
          <label htmlFor="director-pretend" className="sr-only">
            Free text she said
          </label>
          <input
            id="director-pretend"
            value={text}
            onChange={(e) => setText(e.target.value)}
            maxLength={200}
            placeholder="type what she said"
            className={`h-12 min-w-0 flex-1 rounded-xl bg-slate-800 px-3 text-lg text-white placeholder:text-slate-500 ${FOCUS_RING}`}
          />
          <button type="submit" disabled={busy.pretend || !text.trim()} aria-label="Send as if she said it" className={`${BUTTON_PRIMARY}`}>
            Say
          </button>
        </form>
      </section>

      {status ? (
        <p aria-live="polite" className="rounded-xl bg-slate-800 p-3 text-base text-slate-200">
          {status}
        </p>
      ) : null}
    </aside>
  )
}

export default DemoDirector
