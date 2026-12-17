/**
 * Sahay's dock beside the phone: the mic on top, the helpers below. It sits outside the phone
 * frame so it never covers a target (and is never part of readScreen()).
 */
import { HelperButtons } from './HelperButtons'
import { MicButton } from './MicButton'

export function SahayDock() {
  return (
    <div className="flex flex-col items-center gap-5 rounded-[40px] bg-white/80 px-3 py-5 shadow-sm ring-1 ring-slate-200">
      <MicButton />
      <div className="h-px w-12 bg-slate-200" aria-hidden="true" />
      <HelperButtons />
    </div>
  )
}

export default SahayDock
