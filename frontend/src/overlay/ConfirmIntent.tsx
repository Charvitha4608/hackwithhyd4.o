/**
 * Confirm what she asked for: a big photo (or the place she will be taken) + tick / cross.
 * The same card answers Sahay's own offers (practice_ready: the person's photo + coin + digits;
 * stop_switch_offer: a big shield), so there is one yes/no gesture on the phone.
 * Never her transcript (AGENTS.md section 7.6); only small "No" / "Yes" names in her language. Tick = sahay.confirm.yes (green,
 * right), cross = sahay.confirm.no (grey, left), both 112 px.
 */
import { ChipRow } from '../dashboard/ChipRow'
import { CrossIcon, ShieldIcon, TickIcon } from '../icons'
import { SmallName } from '../i18n'
import { Digits, PersonPhoto, groupIndian } from '../phone/Tap'
import { useController, useSahay } from '../session/hooks'
import { placeIcon } from '../session/match'
import { PlaceIcon, TaskBadge } from './PlaceIcon'

export function ConfirmIntent() {
  const c = useController()
  const view = useSahay((s) => s.confirm)
  if (!view) return null
  const g = view.guidance
  const intent = view.intent
  const contact = intent?.contact_id ?? g.contact_id ?? null
  const amount = intent?.amount ?? null

  return (
    <div className="pointer-events-auto absolute inset-0 z-[50] flex flex-col items-center justify-between bg-white/95 px-6 pt-20 pb-24 sahay-fade-in">
      <div className="flex flex-col items-center gap-5">
        {view.purpose === 'take_me_back' ? (
          <span className="flex h-[220px] w-[220px] items-center justify-center rounded-full bg-sky-100 text-sky-800 ring-8 ring-sky-50" role="img" aria-label="Go back to this place">
            <PlaceIcon place={placeIcon(view.navigateTo)} size={130} />
          </span>
        ) : (
          <div className="relative" role="img" aria-label={`${intent?.task_id ?? 'task'} ${contact ?? ''}`.trim()}>
            {contact ? (
              <PersonPhoto id={contact} size={220} className="ring-8 ring-sky-50" />
            ) : intent?.task_id === 'stop_switch' ? (
              <span className="flex h-[220px] w-[220px] items-center justify-center rounded-full bg-amber-50 text-amber-600 ring-8 ring-amber-100">
                <ShieldIcon size={140} />
              </span>
            ) : (
              <span className="flex h-[220px] w-[220px] items-center justify-center rounded-full bg-sky-100" />
            )}
            {intent && (contact || intent.task_id !== 'stop_switch') ? (
              <span className="absolute -right-2 -bottom-2">
                <TaskBadge task={intent.task_id} size={88} />
              </span>
            ) : null}
          </div>
        )}
        {amount ? (
          <Digits className="text-4xl font-bold text-slate-800">₹{groupIndian(amount)}</Digits>
        ) : null}
        {view.purpose === 'offer' && g.chips?.length ? (
          // The Why? chip of an offer (e.g. "3 practice runs in a row"): icons + digits only.
          <div className="rounded-full bg-white p-1.5 ring-1 ring-slate-200">
            <ChipRow chips={g.chips} iconOnly size="lg" />
          </div>
        ) : null}
      </div>

      <div className="flex w-full items-center justify-between px-2">
        <button
          type="button"
          data-sid="sahay.confirm.no"
          aria-label="No"
          onClick={() => c.confirmNo()}
          className="sahay-overlay-btn relative flex h-[112px] w-[112px] items-center justify-center rounded-full bg-slate-300 text-slate-700 shadow-md"
        >
          <CrossIcon size={60} strokeWidth={3} />
          <SmallName k="confirm.no" className="text-[17px]" />
        </button>
        <button
          type="button"
          data-sid="sahay.confirm.yes"
          aria-label="Yes"
          onClick={() => c.confirmYes()}
          className="sahay-overlay-btn relative flex h-[112px] w-[112px] items-center justify-center rounded-full bg-emerald-600 text-white shadow-md"
        >
          <TickIcon size={64} strokeWidth={3} />
          <SmallName k="confirm.yes" className="text-[17px]" />
        </button>
      </div>
    </div>
  )
}

export default ConfirmIntent
