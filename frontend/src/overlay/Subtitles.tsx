/**
 * English subtitle bar for judges (the subtitles toggle). Not for her: the phone itself has no
 * words, so this is off unless a judge switches it on, and the blur QA toggle hides it too
 * (`sahay-text` is blurred under data-blur-text).
 */
import { NAV_BAR_PX } from '../phone/PhoneShell'
import { useSahay } from '../session/hooks'
import { usePhoneStore } from '../store'

export function Subtitles() {
  const on = usePhoneStore((s) => s.subtitles)
  const text = useSahay((s) => s.subtitle)
  if (!on || !text) return null
  return (
    <div className="pointer-events-none absolute inset-x-3 z-[45] flex justify-center" style={{ bottom: NAV_BAR_PX + 10 }}>
      <p
        lang="en"
        aria-live="polite"
        className="sahay-text sahay-fade-in rounded-2xl bg-slate-900/85 px-4 py-3 text-center text-lg leading-snug font-medium text-white shadow-lg"
      >
        {text}
      </p>
    </div>
  )
}

export default Subtitles
