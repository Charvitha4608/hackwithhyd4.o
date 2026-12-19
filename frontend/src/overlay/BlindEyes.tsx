/**
 * "Sahay isn't looking": closed eyes + a lock while she types her secret number on bank.pin.
 * No finger, no spotlight, pointer events pass through to the PIN pad.
 */
import { EyeClosedIcon, LockIcon } from '../icons'
import { SmallName } from '../i18n'
import { STATUS_BAR_PX } from '../phone/PhoneShell'

export function BlindEyes() {
  return (
    <div className="pointer-events-none absolute inset-x-0 z-[44] flex justify-center sahay-fade-in" style={{ top: STATUS_BAR_PX + 8 }}>
      <div
        className="flex items-center gap-3 rounded-full bg-slate-800/85 px-5 py-3 text-white shadow-lg"
        role="img"
        aria-label="Sahay is not looking"
      >
        <EyeClosedIcon size={44} />
        <LockIcon size={30} />
        <SmallName k="pin.blind" tone="light" place="inline" />
      </div>
    </div>
  )
}

export default BlindEyes
