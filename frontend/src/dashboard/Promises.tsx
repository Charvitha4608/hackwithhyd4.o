/**
 * Sahay's Promises: the Hindsight directives made visible (and audible) for the family.
 *
 * Why separate from the code that enforces them: directives only shape Hindsight `reflect`; the
 * promises are actually kept by our code (privacy.scrub(), the engine never targets Pay, consent
 * checks). This page says so honestly. Lines are played via GET /voice/lines (clip -> mp3 ->
 * subtitle), the same priority as the phone.
 */
import { api } from '../api'
import type { ResolvedLine, Slug } from '../contracts'
import { Icon, type IconName } from './icons'
import { useAudioPlayer } from './useAudioPlayer'
import { BUTTON_SECONDARY, Card, ErrorState, LoadingState, useApiData } from './shared'

export interface PromiseDef {
  /** voice line id, or null when there is no recorded line (promise 4) */
  lineId: string | null
  icon: IconName
  title: string
  body: string
  enforcedBy: string
}

export const PROMISES: readonly PromiseDef[] = [
  {
    lineId: 'promise_no_pin',
    icon: 'lock',
    title: 'Never asks for your PIN, OTP or money',
    body: 'Secret numbers are never asked for, stored or sent. On the PIN screen Sahay covers its eyes.',
    enforcedBy: 'privacy.scrub() on every memory write; the PIN screen sends no taps',
  },
  {
    lineId: 'promise_no_pay',
    icon: 'hand',
    title: 'Never presses Pay for you',
    body: 'Sahay points and explains. She always presses Pay herself.',
    enforcedBy: 'the guidance engine never targets an action on your behalf',
  },
  {
    lineId: 'promise_tell_family',
    icon: 'home',
    title: 'Tells family only what you agree to',
    body: 'Family alerts are sent only with her consent, and never include the scam message.',
    enforcedBy: 'consent check before every Telegram alert',
  },
  {
    lineId: null,
    icon: 'speech',
    title: 'Speaks to you as an adult',
    body: 'Colours, shapes and positions; praise for what you did; blames the design, never says "wrong".',
    enforcedBy: 'reviewed voice-line templates (no free-form AI speech)',
  },
]

const PROMISE_LINE_IDS = PROMISES.flatMap((p) => (p.lineId ? [p.lineId] : []))

export interface PromisesProps {
  elderId: Slug
}

export function Promises({ elderId }: PromisesProps) {
  const lines = useApiData(() => api.voiceLines(elderId, PROMISE_LINE_IDS), [elderId])
  const player = useAudioPlayer()

  const byId = new Map<string, ResolvedLine>((lines.data?.lines ?? []).map((l) => [l.requested_id, l]))

  return (
    <div className="flex flex-col gap-6">
      {lines.error ? <ErrorState message={lines.error} onRetry={lines.reload} /> : null}
      {lines.loading && !lines.data ? <LoadingState label="Loading the recorded promises…" /> : null}
      <ul className="grid gap-6 md:grid-cols-2">
        {PROMISES.map((p, i) => {
          const line = p.lineId ? byId.get(p.lineId) : undefined
          const url = line?.clip_url ?? line?.audio_url ?? null
          const playing = player.playingKey === p.lineId
          return (
            <li key={p.title} className="flex flex-col gap-4 rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
              <div className="flex items-start gap-4">
                <span className="flex h-20 w-20 shrink-0 items-center justify-center rounded-2xl bg-sky-50 text-sky-800 ring-1 ring-sky-200">
                  <Icon name={p.icon} size={48} />
                </span>
                <div>
                  <p className="text-sm font-bold uppercase tracking-wide text-slate-500">Promise {i + 1}</p>
                  <h3 className="text-2xl font-bold text-slate-900">{p.title}</h3>
                </div>
              </div>
              <p className="text-xl text-slate-700">{p.body}</p>
              {p.lineId ? (
                <div className="flex flex-wrap items-center gap-3">
                  {url ? (
                    <button
                      type="button"
                      className={BUTTON_SECONDARY}
                      onClick={() => (playing ? player.stop() : player.play(p.lineId as string, url))}
                      aria-label={playing ? `Stop promise ${i + 1}` : `Play promise ${i + 1} in Sahay's voice`}
                    >
                      <Icon name={playing ? 'pause' : 'play'} />
                      {playing ? 'Stop' : line?.clip_url ? "Play (Arjun's voice)" : "Play (Sahay's voice)"}
                    </button>
                  ) : line ? (
                    <span className="text-base text-slate-500">No approved recording yet. Spoken line:</span>
                  ) : null}
                  {line?.subtitle_en ? <q className="text-lg text-slate-800">{line.subtitle_en}</q> : null}
                </div>
              ) : null}
              <p className="mt-auto text-sm text-slate-500">Kept by: {p.enforcedBy}</p>
            </li>
          )
        })}
      </ul>
      {player.error ? (
        <p role="alert" className="text-lg text-amber-900">
          {player.error}
        </p>
      ) : null}
      <Card>
        <p className="text-lg text-slate-700">
          These match the directives on every Hindsight memory bank ("Sahay's Promises"). Directives shape what Hindsight
          writes in the Notebook; the promises themselves are enforced by Sahay's own code, so they hold even if memory is
          offline.
        </p>
      </Card>
    </div>
  )
}

export default Promises
