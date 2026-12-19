/**
 * STOP: full-screen red (the ONLY red in Sahay), a big raised hand, the trusted person's photo to
 * call them, "1930" (the cyber-fraud helpline line plays), and a small grey cross that closes the
 * view. Closing never lifts the STOP: Pay stays inert (invariant 8). The line is spoken; the two
 * buttons carry a small name in her language ("Call Chinna", "Fraud helpline").
 *
 * The Why? chips are not drawn here any more: as icons they meant nothing to her. They are shown
 * with their English text in the judge column (App.tsx, StopWhy) and on the family Alerts tab.
 */
import { CrossIcon, HandIcon, HandsetIcon } from '../icons'
import { SmallName, callPersonText, useSmallNames } from '../i18n'
import { Digits, PersonPhoto } from '../phone/Tap'
import { useController, useSahay } from '../session/hooks'
import { trustedPersonFor } from '../session/match'
import { STATUS_BAR_PX } from '../phone/PhoneShell'

export function StopScreen() {
  const c = useController()
  const stop = useSahay((s) => s.stop)
  const trusted = useSahay((s) => trustedPersonFor(s.demo))
  const { lang } = useSmallNames()
  if (!stop) return null
  // Unknown person: the silhouette; the button then opens her family list (never a guess).
  const person = stop.guidance.contact_id ?? trusted

  return (
    <div
      className="pointer-events-auto absolute inset-0 z-[60] flex flex-col items-center bg-red-600 px-6 pb-20 text-white sahay-fade-in"
      style={{ paddingTop: STATUS_BAR_PX + 8 }}
      role="alertdialog"
      aria-label="Stop"
    >
      <div className="flex w-full justify-end">
        <button
          type="button"
          data-sid="sahay.stop.close"
          aria-label="Close"
          onClick={() => c.stopClose()}
          className="sahay-overlay-btn flex h-12 w-12 items-center justify-center rounded-full bg-slate-300/90 text-slate-700"
        >
          <CrossIcon size={24} />
        </button>
      </div>

      <span className="mt-2 flex h-[180px] w-[180px] items-center justify-center rounded-full bg-white/15 ring-8 ring-white/25" aria-hidden="true">
        <HandIcon size={130} strokeWidth={1.8} />
      </span>

      <div className="mt-auto flex w-full items-end justify-between gap-4">
        <button
          type="button"
          data-sid="sahay.stop.call_family"
          aria-label={person ? `Call ${person}` : "Call family"}
          onClick={() => c.stopCallFamily()}
          className="sahay-overlay-btn relative flex flex-col items-center"
        >
          <PersonPhoto id={person} size={136} className="ring-8 ring-white" />
          <span className="absolute -right-1 -bottom-1 flex h-14 w-14 items-center justify-center rounded-full bg-emerald-600 ring-4 ring-white">
            <HandsetIcon size={30} />
          </span>
          <SmallName text={callPersonText(person, lang)} tone="light" className="mt-3" />
        </button>
        <button
          type="button"
          data-sid="sahay.stop.call_1930"
          aria-label="Call 1930 cyber fraud helpline"
          onClick={() => void c.stopCall1930()}
          className="sahay-overlay-btn relative flex h-[96px] min-w-[150px] items-center justify-center gap-2 rounded-full bg-white px-5 text-red-700 shadow-lg"
        >
          <HandsetIcon size={30} />
          <Digits className="text-4xl font-black tracking-wide">1930</Digits>
          <SmallName k="stop.helpline" tone="light" />
        </button>
      </div>
    </div>
  )
}

export default StopScreen
