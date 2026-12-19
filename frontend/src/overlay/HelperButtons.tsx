/**
 * Helper buttons: repeat · slower · show me · call family · take me back. Big icons with a small
 * name under each in her language (src/i18n.tsx); the English name is in aria-label. 72 px each.
 * "Take me back" is hidden on the secure PIN screen (CONTRACTS section 10.3); it is otherwise
 * always visible.
 */
import type { ReactNode } from 'react'
import type { Helper } from '../contracts'
import { HandsetIcon, HouseIcon } from '../icons'
import { SmallName, callPersonText, useSmallNames, type NameKey } from '../i18n'
import { PersonPhoto } from '../phone/Tap'
import { isSecureScreen } from '../phone/secure'
import { useController, useSahay } from '../session/hooks'
import { trustedPersonFor } from '../session/match'
import { usePhoneStore } from '../store'
import { RepeatIcon, ShowMeIcon, SlowerIcon } from './icons'

function HelperButton({
  helper,
  label,
  name,
  nameText,
  className,
  children,
}: {
  helper: Helper
  label: string
  name?: NameKey
  nameText?: string
  className: string
  children: ReactNode
}) {
  const c = useController()
  return (
    <div className="flex flex-col items-center gap-1.5">
      <button
        type="button"
        data-sid={`sahay.helper.${helper}`}
        aria-label={label}
        title={label}
        onClick={() => void c.helper(helper)}
        className={`sahay-overlay-btn relative flex h-[72px] w-[72px] items-center justify-center rounded-full shadow-md ${className}`}
      >
        {children}
      </button>
      <SmallName k={name} text={nameText} place="inline" size="sm" />
    </div>
  )
}

export function HelperButtons({ direction = 'column' }: { direction?: 'column' | 'row' }) {
  const screen = usePhoneStore((s) => s.screen)
  const person = useSahay((s) => trustedPersonFor(s.demo))
  const { lang } = useSmallNames()
  const secure = isSecureScreen(screen)
  return (
    <div className={`flex gap-3 ${direction === 'column' ? 'flex-col' : 'flex-row flex-wrap'}`} role="group" aria-label="Sahay helpers">
      <HelperButton helper="repeat" label="Say it again" name="dock.repeat" className="bg-white text-sky-800 ring-2 ring-sky-200">
        <RepeatIcon size={36} />
      </HelperButton>
      <HelperButton helper="slower" label="Slower, in small pieces" name="dock.slower" className="bg-white text-sky-800 ring-2 ring-sky-200">
        <SlowerIcon size={38} />
      </HelperButton>
      <HelperButton helper="show_me" label="Show me" name="dock.show_me" className="bg-white text-sky-800 ring-2 ring-sky-200">
        <ShowMeIcon size={36} />
      </HelperButton>
      <HelperButton
        helper="call_family"
        label={person ? `Call ${person}` : 'Call family'}
        nameText={callPersonText(person, lang)}
        className="bg-white ring-2 ring-emerald-300"
      >
        <PersonPhoto id={person} size={60} />
        <span className="absolute -right-1 -bottom-1 flex h-7 w-7 items-center justify-center rounded-full bg-emerald-600 text-white ring-2 ring-white">
          <HandsetIcon size={16} />
        </span>
      </HelperButton>
      {secure ? null : (
        <HelperButton helper="take_me_back" label="Take me back" name="dock.take_me_back" className="bg-sky-700 text-white">
          <HouseIcon size={38} />
        </HelperButton>
      )}
    </div>
  )
}

export default HelperButtons
