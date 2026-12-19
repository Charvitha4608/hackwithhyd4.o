/**
 * DemoBank: a fictional payment app (never a real bank's name or logo, invariant 10).
 *
 * Screens: bank.home, bank.payees, bank.amount, bank.review, bank.pin (SECURE), bank.success,
 * bank.safety, bank.safety.on.
 *
 * Money safety lives in the backend (rules + family approval); the phone only makes the Pay
 * button inert when the store says so (`payDisabled`). Sahay never presses Pay (invariant 5):
 * the only way past bank.review is her own tap.
 *
 * bank.pin is FLAG_SECURE-style: the keys carry NO data-sid, the typed digits live only in this
 * component's local state and are wiped on unmount, and the store never sees them.
 *
 * Small names (src/i18n.tsx) sit under the main buttons. The shapes stay as they are because the
 * recorded voice lines name them: "the big blue button with the arrow", "the little house at the
 * top left", "the shield at the bottom".
 */
import { useEffect, useRef, useState, type ReactNode } from 'react'
import {
  ArrowUpRightIcon,
  BackspaceIcon,
  CrossIcon,
  DemoBankLogo,
  HandIcon,
  HouseIcon,
  LockIcon,
  PlusIcon,
  RupeeCoinIcon,
  RupeeIcon,
  ShieldIcon,
  TickIcon,
  ToggleIcon,
} from '../../icons'
import { PersonCaption, SmallName } from '../../i18n'
import { usePhoneStore } from '../../store'
import { CONTACT_IDS, NEW_PAYEE } from '../catalogue'
import { BANK_HEADER_PX, BANK_ICON_BTN_PX } from '../sizes'
import { Digits, Info, PersonPhoto, ScreenRoot, Tap, groupIndian } from '../Tap'

/** bank.btn.home and bank.review.cancel are finger targets: 72x72 (sizes.ts, AGENTS 7). */
const ICON_BTN = { width: BANK_ICON_BTN_PX, height: BANK_ICON_BTN_PX } as const

/** The DemoBank top bar: house (in-app home base, "first page") top-left, the made-up logo and
 * the app's name in the middle. */
function BankHeader({ withHome = true, right }: { withHome?: boolean; right?: ReactNode }) {
  return (
    <div className="flex items-center justify-between px-4" style={{ height: BANK_HEADER_PX }}>
      {withHome ? (
        <Tap
          sid="bank.btn.home"
          label="bank home"
          icon="house"
          colour="blue"
          className="relative flex items-center justify-center rounded-2xl bg-white text-blue-700 shadow-sm"
          style={ICON_BTN}
        >
          <HouseIcon size={38} />
          <SmallName k="bank.home" size="sm" />
        </Tap>
      ) : (
        <span style={{ width: BANK_ICON_BTN_PX }} />
      )}
      <span className="flex flex-col items-center gap-0.5">
        <DemoBankLogo size={40} />
        <SmallName k="bank.name" place="inline" size="sm" />
      </span>
      {right ?? <span style={{ width: BANK_ICON_BTN_PX }} />}
    </div>
  )
}

const BANK_BG = 'bg-linear-to-b from-sky-50 to-blue-50'

export function BankHome() {
  const balance = usePhoneStore((s) => s.balance)
  return (
    <ScreenRoot id="bank.home" className={BANK_BG}>
      <BankHeader />
      <Info
        sid="bank.home.balance"
        label="balance"
        icon="rupee_coin"
        value={String(balance)}
        className="mx-6 mt-7 flex h-[96px] items-center gap-4 rounded-3xl bg-white px-6 shadow-sm"
      >
        <RupeeCoinIcon size={48} className="text-amber-500" />
        <Digits className="text-4xl font-semibold text-slate-800">{groupIndian(balance)}</Digits>
      </Info>
      <div className="mt-14 flex justify-center">
        <Tap
          sid="bank.btn.send"
          label="send money"
          icon="arrow_up_right"
          colour="blue"
          className="relative flex h-[168px] w-[168px] items-center justify-center rounded-[44px] bg-blue-600 text-white shadow-lg"
        >
          <ArrowUpRightIcon size={96} strokeWidth={2.6} />
          <SmallName k="bank.send" className="text-[17px]" />
        </Tap>
      </div>
      <div className="absolute inset-x-0 bottom-14 flex justify-center">
        <Tap
          sid="bank.btn.safety"
          label="safety"
          icon="shield"
          colour="blue"
          className="relative flex h-[96px] w-[96px] items-center justify-center rounded-full bg-white text-blue-700 shadow-md ring-2 ring-blue-100"
        >
          <ShieldIcon size={54} />
          <SmallName k="bank.safety" />
        </Tap>
      </div>
    </ScreenRoot>
  )
}

export function BankPayees() {
  return (
    <ScreenRoot id="bank.payees" className={BANK_BG}>
      <BankHeader />
      <div className="mx-auto mt-6 grid w-[320px] grid-cols-2 justify-items-center gap-y-14">
        {CONTACT_IDS.map((c) => (
          <Tap key={c} sid={`bank.payee.${c}`} role="photo" label={c} className="relative rounded-full shadow-md">
            <PersonPhoto id={c} size={120} />
            <PersonCaption id={c} />
          </Tap>
        ))}
        <Tap sid="bank.payee.new" role="photo" label="new" icon="person" colour="grey" className="relative rounded-full shadow-md">
          <PersonPhoto id={NEW_PAYEE} size={120} />
          {/* a "+" so the silhouette reads as "someone new", not an empty profile */}
          <span className="absolute right-0 bottom-0 flex h-10 w-10 items-center justify-center rounded-full bg-blue-600 text-white ring-4 ring-white" aria-hidden="true">
            <PlusIcon size={22} strokeWidth={3} />
          </span>
          <SmallName k="bank.new_payee" />
        </Tap>
      </div>
    </ScreenRoot>
  )
}

/** Small payee chip used above the amount: photo, or silhouette + masked digits for a new payee. */
function PayeeChip({ size }: { size: number }) {
  const contact = usePhoneStore((s) => s.params.contact_id ?? null)
  const masked = usePhoneStore((s) => s.params.payee_masked ?? null)
  return (
    <div className="flex flex-col items-center gap-1">
      <PersonPhoto id={contact} size={size} className="ring-4 ring-white" />
      {contact === NEW_PAYEE && masked && <Digits className="text-lg tracking-wider text-slate-600">{masked}</Digits>}
    </div>
  )
}

const AMOUNT_KEYS = ['1', '2', '3', '4', '5', '6', '7', '8', '9', 'del', '0', 'next'] as const

export function BankAmount() {
  const amount = usePhoneStore((s) => s.params.amount ?? '')
  return (
    <ScreenRoot id="bank.amount" className={BANK_BG}>
      <BankHeader />
      <div className="flex justify-center">
        <PayeeChip size={56} />
      </div>
      <Info
        sid="bank.amount.display"
        label="amount"
        icon="rupee_coin"
        value={amount}
        className="mx-6 mt-3 flex h-[84px] items-center justify-center gap-2 rounded-3xl bg-white shadow-sm"
      >
        <RupeeIcon size={36} className="text-slate-500" />
        <Digits className="min-w-[2ch] text-5xl font-semibold text-slate-800">{amount ? groupIndian(amount) : ''}</Digits>
      </Info>
      <div className="mx-auto mt-5 grid w-[324px] grid-cols-3 gap-3">
        {AMOUNT_KEYS.map((k) =>
          k === 'next' ? (
            <Tap
              key={k}
              sid="bank.amount.next"
              label="next"
              icon="tick"
              colour="green"
              className="relative flex h-[72px] items-center justify-center rounded-2xl bg-green-600 text-white shadow"
            >
              <TickIcon size={44} strokeWidth={3} />
              <SmallName k="bank.next" size="sm" />
            </Tap>
          ) : k === 'del' ? (
            <Tap
              key={k}
              sid="bank.amount.key.del"
              role="key"
              label="delete"
              icon="backspace"
              colour="grey"
              className="flex h-[72px] items-center justify-center rounded-2xl bg-slate-200 text-slate-600"
            >
              <BackspaceIcon size={38} />
            </Tap>
          ) : (
            <Tap
              key={k}
              sid={`bank.amount.key.${k}`}
              role="key"
              label={k}
              colour="white"
              className="flex h-[72px] items-center justify-center rounded-2xl bg-white text-3xl font-medium text-slate-800 shadow-sm"
            >
              <span className="sahay-text">{k}</span>
            </Tap>
          ),
        )}
      </div>
    </ScreenRoot>
  )
}

export function BankReview() {
  const contact = usePhoneStore((s) => s.params.contact_id ?? null)
  const amount = usePhoneStore((s) => s.params.amount ?? '')
  const payDisabled = usePhoneStore((s) => s.payDisabled)
  return (
    <ScreenRoot id="bank.review" className={BANK_BG}>
      <BankHeader
        right={
          <Tap
            sid="bank.review.cancel"
            label="cancel"
            icon="cross"
            colour="grey"
            className="relative flex items-center justify-center rounded-full bg-slate-200 text-slate-600"
            style={ICON_BTN}
          >
            <CrossIcon size={36} strokeWidth={2.6} />
            <SmallName k="bank.cancel" size="sm" />
          </Tap>
        }
      />
      <div className="mt-6 flex justify-center">
        <Info sid="bank.review.photo" role="photo" label={contact ?? NEW_PAYEE} className="flex flex-col items-center">
          <PayeeChip size={132} />
        </Info>
      </div>
      <div className="mt-4 flex justify-center text-blue-300">
        <ArrowUpRightIcon size={40} className="rotate-[-45deg]" />
      </div>
      <Info
        sid="bank.review.amount"
        label="amount"
        icon="rupee_coin"
        value={amount}
        className="mx-6 mt-2 flex h-[100px] items-center justify-center gap-2 rounded-3xl bg-white shadow-sm"
      >
        <RupeeIcon size={44} className="text-slate-500" />
        <Digits className="text-6xl font-semibold text-slate-800">{groupIndian(amount)}</Digits>
      </Info>
      <div className="absolute inset-x-6 bottom-10">
        <Tap
          sid="bank.review.pay"
          label="pay"
          icon="tick"
          colour="green"
          aria-disabled={payDisabled}
          className={`flex h-[88px] w-full items-center justify-center gap-3 rounded-3xl text-white shadow-lg ${
            payDisabled ? 'bg-green-600/40' : 'bg-green-600'
          }`}
        >
          {payDisabled ? <LockIcon size={40} /> : <TickIcon size={52} strokeWidth={3} />}
          <RupeeIcon size={34} />
          <SmallName k="bank.pay" tone="light" place="inline" className="text-[19px]" />
        </Tap>
      </div>
    </ScreenRoot>
  )
}

const PIN_LENGTH = 4
const PIN_KEYS = ['1', '2', '3', '4', '5', '6', '7', '8', '9', 'del', '0', ''] as const

/**
 * Secure PIN entry. No data-sid anywhere (readScreen reports secure + no elements; the store's
 * tap() is never called), the digits stay in local state, and after 4 digits the phone moves
 * on to bank.success by itself (the controller hears it as a `screen` event).
 */
export function BankPin() {
  const [count, setCount] = useState(0)
  const digits = useRef<string[]>([])
  const completePin = usePhoneStore((s) => s.completePin)

  useEffect(() => {
    const held = digits.current
    return () => {
      held.length = 0 // wipe on unmount: the PIN never outlives this screen
    }
  }, [])

  useEffect(() => {
    if (count < PIN_LENGTH) return
    const t = window.setTimeout(() => {
      digits.current.length = 0
      completePin()
    }, 350)
    return () => window.clearTimeout(t)
  }, [count, completePin])

  const press = (k: string) => {
    if (count >= PIN_LENGTH) return
    if (k === 'del') {
      digits.current.pop()
    } else {
      digits.current.push(k)
    }
    setCount(digits.current.length)
  }

  return (
    <ScreenRoot id="bank.pin" className="bg-linear-to-b from-blue-900 to-slate-900">
      <div className="flex flex-col items-center pt-14 text-sky-200">
        <LockIcon size={56} />
      </div>
      <div className="mt-8 flex justify-center gap-5" aria-hidden="true">
        {Array.from({ length: PIN_LENGTH }, (_, i) => (
          <span
            key={i}
            className={`h-6 w-6 rounded-full border-2 border-sky-200 ${i < count ? 'sahay-pop bg-sky-200' : ''}`}
          />
        ))}
      </div>
      <div className="mx-auto mt-12 grid w-[300px] grid-cols-3 gap-3">
        {PIN_KEYS.map((k, i) =>
          k === '' ? (
            <span key={`blank-${i}`} />
          ) : (
            <button
              key={k}
              type="button"
              aria-label={k === 'del' ? 'delete' : undefined}
              onClick={() => press(k)}
              className="sahay-tap flex h-[72px] items-center justify-center rounded-2xl bg-white/10 text-3xl text-white"
            >
              {k === 'del' ? <BackspaceIcon size={34} /> : <span className="sahay-text">{k}</span>}
            </button>
          ),
        )}
      </div>
    </ScreenRoot>
  )
}

export function BankSuccess() {
  const contact = usePhoneStore((s) => s.params.contact_id ?? null)
  const amount = usePhoneStore((s) => s.params.amount ?? '')
  return (
    <ScreenRoot id="bank.success" className="bg-linear-to-b from-green-50 to-emerald-100">
      <BankHeader withHome={false} />
      <div className="mt-10 flex justify-center">
        <span className="flex h-[150px] w-[150px] items-center justify-center rounded-full bg-green-600 text-white shadow-lg">
          <TickIcon size={96} strokeWidth={3} />
        </span>
      </div>
      <div className="mt-8 flex items-center justify-center gap-4">
        <PersonPhoto id={contact} size={64} className="ring-4 ring-white" />
        <RupeeIcon size={32} className="text-slate-600" />
        <Digits className="text-4xl font-semibold text-slate-800">{groupIndian(amount)}</Digits>
      </div>
      <div className="absolute inset-x-0 bottom-12 flex justify-center">
        <Tap
          sid="bank.success.done"
          label="done"
          icon="tick"
          colour="green"
          className="relative flex h-[96px] w-[96px] items-center justify-center rounded-full bg-white text-green-700 shadow-md"
        >
          <TickIcon size={56} strokeWidth={3} />
          <SmallName k="bank.done" />
        </Tap>
      </div>
    </ScreenRoot>
  )
}

/** bank.safety / bank.safety.on: one big round toggle (the Stop Switch blocks outgoing money). */
function BankSafety({ on }: { on: boolean }) {
  return (
    <ScreenRoot id={on ? 'bank.safety.on' : 'bank.safety'} className={on ? 'bg-linear-to-b from-green-50 to-emerald-100' : BANK_BG}>
      <BankHeader />
      <div className={`mt-8 flex justify-center ${on ? 'text-green-600' : 'text-blue-700'}`}>
        <ShieldIcon size={88} />
      </div>
      <div className="mt-12 flex justify-center">
        <Tap
          sid="bank.safety.stop_switch"
          label={on ? 'stop switch, on' : 'stop switch, off'}
          icon="toggle"
          colour={on ? 'green' : 'grey'}
          aria-pressed={on}
          className={`relative flex h-[180px] w-[180px] flex-col items-center justify-center gap-2 rounded-full shadow-lg ${
            on ? 'bg-green-600 text-white' : 'bg-white text-slate-500 ring-8 ring-slate-200'
          }`}
        >
          {on ? <TickIcon size={72} strokeWidth={3} /> : <HandIcon size={72} />}
          <ToggleIcon on={on} size={56} />
          <SmallName k="bank.stop_switch" className="mt-4" />
        </Tap>
      </div>
    </ScreenRoot>
  )
}

export function BankSafetyOff() {
  return <BankSafety on={false} />
}

export function BankSafetyOn() {
  return <BankSafety on />
}
