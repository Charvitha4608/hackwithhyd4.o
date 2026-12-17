/**
 * The microphone (sahay.btn.mic, 96 px). Press once: a soft chime at once and recording starts;
 * press again (or wait 25 s): it is sent to POST /voice/intent. If the mic is denied or speech
 * fails, the picture tiles open. Amber while recording, a spinner while understanding.
 */
import { MicIcon } from '../icons'
import { useController, useSahay } from '../session/hooks'

export function MicButton() {
  const c = useController()
  const listening = useSahay((s) => s.listening)
  const recording = listening === 'recording'
  const thinking = listening === 'thinking'
  return (
    <button
      type="button"
      data-sid="sahay.btn.mic"
      aria-label={recording ? 'Stop and send' : 'Speak to Sahay'}
      aria-pressed={recording}
      disabled={thinking}
      onClick={() => void c.micPress()}
      className={`sahay-overlay-btn relative flex h-[96px] w-[96px] items-center justify-center rounded-full text-white shadow-lg ${
        recording ? 'sahay-recording bg-amber-500' : 'bg-sky-700'
      }`}
    >
      {thinking ? (
        <span className="sahay-spin block h-12 w-12 rounded-full border-[5px] border-white/40 border-t-white" aria-hidden="true" />
      ) : (
        <MicIcon size={48} />
      )}
    </button>
  )
}

export default MicButton
