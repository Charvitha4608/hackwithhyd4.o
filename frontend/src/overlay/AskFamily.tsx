/**
 * Asking the family: a calm sheet over the Pay area with the trusted person's photo, a breathing
 * ring and three dots while waiting; a grey cross badge if they declined (never red: this is not
 * a STOP). Pay stays inert underneath until the approval is approved. The top of bank.review
 * (cancel, home) stays usable so she can leave.
 */
import { CrossIcon, TickIcon } from '../icons'
import { NAV_BAR_PX } from '../phone/PhoneShell'
import { PersonPhoto } from '../phone/Tap'
import { useSahay } from '../session/hooks'
import { trustedPersonFor } from '../session/match'
import { HourglassIcon } from './icons'

export function AskFamily() {
  const view = useSahay((s) => s.askFamily)
  const trusted = useSahay((s) => trustedPersonFor(s.demo))
  if (!view) return null
  const person = view.contactId ?? trusted
  const pending = view.status === 'pending'
  const approved = view.status === 'approved'

  return (
    <div
      className="pointer-events-auto absolute inset-x-0 z-[48] flex flex-col items-center gap-4 rounded-t-[36px] bg-sky-50 px-6 pt-7 pb-8 shadow-[0_-12px_30px_rgba(15,23,42,0.18)] sahay-fade-in"
      style={{ bottom: NAV_BAR_PX }}
      role="status"
      aria-label={pending ? 'Waiting for family' : approved ? 'Family approved' : 'Family said no'}
    >
      <div className="relative">
        <span className={`block rounded-full ${pending ? 'sahay-breathe' : ''}`}>
          <PersonPhoto id={person} size={132} className="ring-8 ring-white" />
        </span>
        <span
          className={`absolute -right-1 -bottom-1 flex h-14 w-14 items-center justify-center rounded-full ring-4 ring-white ${
            pending ? 'bg-sky-600 text-white' : approved ? 'bg-emerald-600 text-white' : 'bg-slate-400 text-white'
          }`}
          aria-hidden="true"
        >
          {pending ? <HourglassIcon size={28} /> : approved ? <TickIcon size={30} /> : <CrossIcon size={28} />}
        </span>
      </div>
      {pending ? (
        <div className="flex gap-2" aria-hidden="true">
          <span className="sahay-dot h-4 w-4 rounded-full bg-sky-500" />
          <span className="sahay-dot h-4 w-4 rounded-full bg-sky-500" />
          <span className="sahay-dot h-4 w-4 rounded-full bg-sky-500" />
        </div>
      ) : null}
    </div>
  )
}

export default AskFamily
