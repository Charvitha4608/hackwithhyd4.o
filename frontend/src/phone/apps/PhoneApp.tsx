/**
 * The Phone (dialer) app: phone.keypad, phone.recents, phone.favourites and phone.contact.
 *
 * The tab bar puts the clock (Recents) RIGHT next to the star (Favourites) on purpose: that is
 * the slip the demo is built on (Day 1 she taps the clock; Day 12 memory warns her first).
 * They still keep an 8 px gap and >= 72 px targets (AGENTS.md UX rules). Each tab now carries a
 * small name in her language ("Family", "Recent calls", "Numbers"); the star and clock stay side
 * by side so the Day 1 -> Day 12 story is unchanged.
 */
import { CallDirectionIcon, ClockIcon, HandsetIcon, KeypadIcon, StarIcon, VideoCameraIcon } from '../../icons'
import { PersonCaption, SmallName, personName, useSmallNames } from '../../i18n'
import { usePhoneStore } from '../../store'
import { CONTACT_IDS } from '../catalogue'
import { Digits, Info, PersonPhoto, ScreenRoot, Tap } from '../Tap'

type Tab = 'favourites' | 'recents' | 'keypad'

/** Bottom tab bar, left -> right: star, clock, dial pad. 96 px tall, above the system bar. */
function TabBar({ active }: { active: Tab }) {
  const { on } = useSmallNames()
  const tab = (t: Tab) =>
    `flex h-[80px] w-[100px] flex-col items-center justify-center gap-1 rounded-2xl ${
      active === t ? 'bg-blue-100 text-blue-700' : 'bg-slate-100 text-slate-500'
    }`
  const icon = on ? 36 : 44
  return (
    <div className="absolute inset-x-0 bottom-0 flex h-[96px] items-center gap-2 border-t border-slate-200 bg-white px-4">
      <Tap sid="phone.tab.favourites" role="tab" label="star" icon="star" colour={active === 'favourites' ? 'blue' : 'grey'} className={tab('favourites')}>
        <StarIcon size={icon} />
        <SmallName k="phone.favourites" place="inline" size="sm" />
      </Tap>
      <Tap sid="phone.tab.recents" role="tab" label="clock" icon="clock" colour={active === 'recents' ? 'blue' : 'grey'} className={tab('recents')}>
        <ClockIcon size={icon} strokeWidth={2.4} />
        <SmallName k="phone.recents" place="inline" size="sm" />
      </Tap>
      <span className="flex-1" />
      <Tap sid="phone.tab.keypad" role="tab" label="keypad" icon="keypad" colour={active === 'keypad' ? 'blue' : 'grey'} className={tab('keypad')}>
        <KeypadIcon size={on ? 34 : 40} />
        <SmallName k="phone.keypad" place="inline" size="sm" />
      </Tap>
    </div>
  )
}

const KEY_ROWS = [
  ['1', '2', '3'],
  ['4', '5', '6'],
  ['7', '8', '9'],
  ['star', '0', 'hash'],
] as const

export function PhoneKeypad() {
  const dialed = usePhoneStore((s) => s.params.dialed ?? '')
  return (
    <ScreenRoot id="phone.keypad" className="bg-white">
      <div className="flex h-[80px] items-center justify-center px-6">
        <Digits className="truncate text-4xl font-light tracking-widest text-slate-800">{dialed}</Digits>
      </div>
      <div className="mx-auto grid w-[300px] grid-cols-3 justify-items-center gap-y-3">
        {KEY_ROWS.flat().map((k) => (
          <Tap
            key={k}
            sid={`phone.keypad.key.${k}`}
            role="key"
            label={k === 'star' ? 'star key' : k === 'hash' ? 'hash key' : k}
            colour="grey"
            className="flex h-[72px] w-[80px] items-center justify-center rounded-full bg-slate-100 text-3xl text-slate-800"
          >
            <span className="sahay-text">{k === 'star' ? '*' : k === 'hash' ? '#' : k}</span>
          </Tap>
        ))}
      </div>
      <div className="mt-5 flex justify-center">
        <Tap
          sid="phone.keypad.call"
          label="call"
          icon="handset"
          colour="green"
          className="flex h-[80px] w-[80px] items-center justify-center rounded-full bg-green-600 text-white shadow"
        >
          <HandsetIcon size={40} />
        </Tap>
      </div>
      <TabBar active="keypad" />
    </ScreenRoot>
  )
}

/** Fixed, fictional call log: who called / was called (newest first). */
const RECENTS: { contact: (typeof CONTACT_IDS)[number]; outgoing: boolean }[] = [
  { contact: 'chinna', outgoing: true },
  { contact: 'dr_rao', outgoing: false },
  { contact: 'lakshmi', outgoing: false },
  { contact: 'ravi', outgoing: true },
]

export function PhoneRecents() {
  const { on, lang } = useSmallNames()
  return (
    <ScreenRoot id="phone.recents" className="bg-white">
      <div className="flex items-center justify-center py-4 text-slate-400">
        <ClockIcon size={36} />
      </div>
      <div className="flex flex-col gap-2 px-4">
        {RECENTS.map(({ contact, outgoing }) => (
          <Tap
            key={contact}
            sid={`phone.recent.${contact}`}
            role="list_item"
            label={contact}
            icon="handset"
            className="flex h-[88px] w-full items-center gap-4 rounded-2xl bg-slate-50 px-4"
          >
            <PersonPhoto id={contact} size={64} />
            <CallDirectionIcon outgoing={outgoing} size={30} className={outgoing ? 'text-green-600' : 'text-blue-600'} />
            {on ? <SmallName text={personName(contact, lang)} place="inline" /> : null}
            <span className="flex-1" />
            <HandsetIcon size={32} className="text-green-600" />
          </Tap>
        ))}
      </div>
      <TabBar active="recents" />
    </ScreenRoot>
  )
}

export function PhoneFavourites() {
  return (
    <ScreenRoot id="phone.favourites" className="bg-white">
      <div className="flex items-center justify-center py-4 text-amber-400">
        <StarIcon size={40} />
      </div>
      <div className="mx-auto grid w-[330px] grid-cols-2 justify-items-center gap-y-12">
        {CONTACT_IDS.map((c) => (
          <Tap key={c} sid={`phone.fav.${c}`} role="photo" label={c} className="relative rounded-full shadow-md">
            <PersonPhoto id={c} size={140} />
            <PersonCaption id={c} />
          </Tap>
        ))}
      </div>
      <TabBar active="favourites" />
    </ScreenRoot>
  )
}

export function PhoneContact() {
  const contact = usePhoneStore((s) => s.params.contact_id ?? null)
  return (
    <ScreenRoot id="phone.contact" className="bg-linear-to-b from-sky-50 to-white">
      <div className="flex justify-center pt-12">
        <Info sid="phone.contact.photo" role="photo" label={contact ?? 'unknown'} className="rounded-full shadow-lg ring-8 ring-white">
          <PersonPhoto id={contact} size={200} />
        </Info>
      </div>
      {/* voice (left) and video (right) deliberately side by side: the second known slip */}
      <div className="mt-24 flex justify-center gap-6">
        <Tap
          sid="phone.contact.btn.voice"
          label="voice call"
          icon="handset"
          colour="green"
          className="relative flex h-[96px] w-[96px] items-center justify-center rounded-full bg-green-600 text-white shadow-md"
        >
          <HandsetIcon size={48} />
          <SmallName k="phone.voice" />
        </Tap>
        <Tap
          sid="phone.contact.btn.video"
          label="video call"
          icon="video_camera"
          colour="green"
          className="relative flex h-[96px] w-[96px] items-center justify-center rounded-full bg-green-600 text-white shadow-md"
        >
          <VideoCameraIcon size={50} />
          <SmallName k="phone.video" />
        </Tap>
      </div>
    </ScreenRoot>
  )
}
