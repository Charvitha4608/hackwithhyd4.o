/**
 * The microphone (sahay.btn.mic, 96 px). Press once: a soft chime at once and recording starts;
 * press again (or wait 25 s): it is sent to POST /voice/intent. If the mic is denied or speech
 * fails, the picture tiles open. Amber while recording, a spinner while understanding.
 * A small name under it says "Speak" (or "Listening" while recording) in her language.
 */
import { MicIcon } from '../icons'
import { SmallName } from '../i18n'
import { useController, useSahay } from '../session/hooks'

export function MicButton() {
  const c = useController()
  const listening = useSahay((s) => s.listening)
  const recording = listening === 'recording'
  const thinking = listening === 'thinking'
  return (
    <div className="flex flex-col items-center gap-2">
      <button
        type="button"
        data-sid="sahay.btn.mic"
        aria-label={recording ? 'Stop and send' : 'Speak to Sahay'}
        aria-pressed={recording}
        disabled={thinking}
        onClick={() => void c.micPress()}
        className={`sahay-overlay-btn relative flex h-[96px] w-[96px] items-center justify-center rounded-full text-white shadow-lg ${
          recording ? 'sahay-recording bg-amber-500' : 'bg-sky-700 ring-8 ring-sky-100'
        }`}
      >
        {thinking ? (
          <span className="sahay-spin block h-12 w-12 rounded-full border-[5px] border-white/40 border-t-white" aria-hidden="true" />
        ) : (
          <MicIcon size={48} />
        )}
      </button>
      <SmallName k={recording ? 'dock.mic.recording' : 'dock.mic'} place="inline" />
    </div>
  )
}

export default MicButton
