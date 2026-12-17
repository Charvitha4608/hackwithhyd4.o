/**
 * home.main: four big app icons, no labels (she recognises shapes and colours, not words).
 * Positions are fixed by CONTRACTS section 2 because spoken directions name them
 * ("the green round button with the handset, bottom left").
 */
import { ChatBubbleIcon, EnvelopeIcon, HandsetIcon, RupeeCoinIcon } from '../../icons'
import { usePhoneStore } from '../../store'
import { Digits, PersonPhoto, ScreenRoot, Tap } from '../Tap'

const ICON_PX = 124

export function Home() {
  const elderId = usePhoneStore((s) => s.elderId)
  const time = usePhoneStore((s) => s.statusTime)
  return (
    <ScreenRoot id="home.main" className="bg-linear-to-b from-sky-100 via-teal-50 to-emerald-100">
      {/* calm wallpaper: two soft hills */}
      <svg className="pointer-events-none absolute inset-x-0 bottom-0" width="390" height="260" viewBox="0 0 390 260" aria-hidden="true">
        <path d="M0 150 Q 110 70 220 140 T 390 120 V260 H0z" fill="#bbf7d0" opacity="0.7" />
        <path d="M0 200 Q 140 140 260 200 T 390 190 V260 H0z" fill="#86efac" opacity="0.55" />
      </svg>

      <div className="relative flex flex-col items-center pt-10">
        <Digits className="text-6xl font-light text-slate-700">{time}</Digits>
        {elderId && <PersonPhoto id={elderId} size={72} className="mt-5 ring-4 ring-white shadow" />}
      </div>

      <div className="absolute inset-x-0 top-[300px] grid grid-cols-2 justify-items-center gap-y-16 px-10">
        <Tap
          sid="home.app.messages"
          label="messages"
          icon="envelope"
          colour="yellow"
          className="flex items-center justify-center rounded-[36px] bg-amber-300 text-amber-900 shadow-md"
          style={{ width: ICON_PX, height: ICON_PX }}
        >
          <EnvelopeIcon size={72} strokeWidth={2.2} />
        </Tap>
        <Tap
          sid="home.app.bank"
          label="DemoBank"
          icon="rupee_coin"
          colour="blue"
          className="flex items-center justify-center rounded-[36px] bg-blue-600 text-amber-200 shadow-md"
          style={{ width: ICON_PX, height: ICON_PX }}
        >
          <RupeeCoinIcon size={76} strokeWidth={2} />
        </Tap>
        <Tap
          sid="home.app.phone"
          label="phone"
          icon="handset"
          colour="green"
          className="flex items-center justify-center rounded-full bg-green-600 text-white shadow-md"
          style={{ width: ICON_PX, height: ICON_PX }}
        >
          <HandsetIcon size={66} />
        </Tap>
        <Tap
          sid="home.app.chat"
          label="chat"
          icon="chat_bubble"
          colour="green"
          className="flex items-center justify-center rounded-full bg-emerald-400 text-white shadow-md"
          style={{ width: ICON_PX, height: ICON_PX }}
        >
          <ChatBubbleIcon size={68} />
        </Tap>
      </div>
    </ScreenRoot>
  )
}
