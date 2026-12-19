/**
 * Sahay's dock beside the phone: the mic on top, the helpers below, each with a small name in
 * her language. It sits outside the phone frame so it never covers a target (and is never part
 * of readScreen()).
 *
 * On a narrow window (a judge's own phone) the caller asks for `direction="row"`, which lays the
 * dock out underneath the phone instead of beside it, so nothing is cut off the right edge.
 */
import { HelperButtons } from './HelperButtons'
import { MicButton } from './MicButton'

export interface SahayDockProps {
  /** column = beside the phone (default) · row = under the phone, for narrow windows */
  direction?: 'column' | 'row'
}

export function SahayDock({ direction = 'column' }: SahayDockProps) {
  const row = direction === 'row'
  return (
    <div
      className={`flex items-center rounded-[40px] bg-white/80 shadow-sm ring-1 ring-slate-200 ${
        row ? 'w-full flex-row flex-wrap justify-center gap-4 px-4 py-4' : 'w-[128px] flex-col gap-4 px-2 py-5'
      }`}
    >
      <MicButton />
      <div className={`bg-slate-200 ${row ? 'h-12 w-px' : 'h-px w-12'}`} aria-hidden="true" />
      <HelperButtons direction={direction} />
    </div>
  )
}

export default SahayDock
