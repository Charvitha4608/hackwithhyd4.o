/**
 * "Why?" chips on the phone: an icon + digits only (invariant 9), e.g. her own-history icon and
 * "5" for "seen 5 times". The English text is in the judge Memory panel and the dashboard.
 */
import type { Chip } from '../contracts'
import { ChipRow } from '../dashboard/ChipRow'
import { STATUS_BAR_PX } from '../phone/PhoneShell'
import { useSahay } from '../session/hooks'

export function PhoneChips({ chips }: { chips?: Chip[] }) {
  const fromState = useSahay((s) => s.chips)
  const list = chips ?? fromState
  if (!list.length) return null
  return (
    <div className="pointer-events-none absolute right-3 z-[44] sahay-fade-in" style={{ top: STATUS_BAR_PX + 6 }}>
      <div className="rounded-full bg-white/90 p-1.5 shadow-md">
        <ChipRow chips={list} iconOnly size="lg" />
      </div>
    </div>
  )
}

export default PhoneChips
