/**
 * The two building blocks every phone screen uses:
 * - <Tap>  a tappable element: carries the CONTRACTS section 2 `data-sid` and the readScreen()
 *          attributes, and routes the press through the store (so the pure transition table,
 *          the soft-lock guard and the session controller's tap handler all see it).
 * - <Info> a non-tappable element the engine needs to read (photo label = contact id, typed
 *          amount, balance).
 * - <ScreenRoot> the screen root with `data-screen` (and `data-secure` on bank.pin).
 *
 * Why the label is an attribute and not the visible content: the phone shows no words, and
 * readScreen() must never read message text (labels only, TalkBack-style).
 */
import type { ButtonHTMLAttributes, CSSProperties, HTMLAttributes, ReactNode } from 'react'
import type { Colour, Role } from '../contracts'
import type { IconName } from '../icons'
import { usePhoneStore } from '../store'
import type { PhoneScreenId } from './catalogue'
import { isSecureScreen } from './secure'

interface A11yData {
  /** CONTRACTS section 2 id, e.g. phone.tab.favourites */
  sid: string
  /** English TalkBack-style name, <= 40 chars, never message text */
  label: string
  role?: Role
  icon?: IconName | null
  colour?: Colour | null
  /** digits only (amount, balance) */
  value?: string | null
}

function dataAttrs({ sid, label, role, icon, colour, value }: A11yData, tappable: boolean) {
  return {
    'data-sid': sid,
    'data-role': role,
    'data-label': label,
    'data-icon': icon ?? undefined,
    'data-colour': colour ?? undefined,
    'data-value': value ?? undefined,
    'data-tappable': tappable ? 'true' : 'false',
  }
}

export interface TapProps extends A11yData, Omit<ButtonHTMLAttributes<HTMLButtonElement>, 'onClick' | 'role' | 'value'> {
  children?: ReactNode
}

export function Tap({ sid, label, role = 'button', icon, colour, value, className = '', children, ...rest }: TapProps) {
  const tap = usePhoneStore((s) => s.tap)
  return (
    <button
      type="button"
      {...dataAttrs({ sid, label, role, icon, colour, value }, true)}
      aria-label={label}
      onClick={() => tap(sid)}
      className={`sahay-tap ${className}`}
      {...rest}
    >
      {children}
    </button>
  )
}

export interface InfoProps extends A11yData, Omit<HTMLAttributes<HTMLDivElement>, 'role'> {
  children?: ReactNode
}

export function Info({ sid, label, role = 'text', icon, colour, value, children, ...rest }: InfoProps) {
  return (
    <div {...dataAttrs({ sid, label, role, icon, colour, value }, false)} {...rest}>
      {children}
    </div>
  )
}

export interface ScreenRootProps {
  id: PhoneScreenId
  className?: string
  style?: CSSProperties
  children?: ReactNode
}

/** The element readScreen() looks for. Fills the phone's screen area, under the status bar. */
export function ScreenRoot({ id, className = '', style, children }: ScreenRootProps) {
  const secure = isSecureScreen(id)
  return (
    <div
      data-screen={id}
      data-secure={secure ? 'true' : undefined}
      className={`absolute inset-0 overflow-hidden pt-8 ${className}`}
      style={style}
    >
      {children}
    </div>
  )
}

/** Round person photo (decorative image; the label lives on the wrapping Tap/Info). */
export function PersonPhoto({ id, size, className = '' }: { id: string | null | undefined; size: number; className?: string }) {
  if (!id || id === 'new') {
    return (
      <span
        className={`flex items-center justify-center rounded-full bg-slate-300 text-slate-500 ${className}`}
        style={{ width: size, height: size }}
        aria-hidden="true"
      >
        <svg width={size * 0.62} height={size * 0.62} viewBox="0 0 24 24" aria-hidden="true">
          <circle cx="12" cy="8.5" r="4.2" fill="currentColor" />
          <path fill="currentColor" d="M3.5 21c.6-4.6 4-7.2 8.5-7.2s7.9 2.6 8.5 7.2z" />
        </svg>
      </span>
    )
  }
  return (
    <img
      src={`/photos/${id}.svg`}
      alt=""
      draggable={false}
      className={`block rounded-full object-cover select-none ${className}`}
      style={{ width: size, height: size }}
    />
  )
}

/** Digits rendered as phone text: blurred by the judge's "blur all text" toggle. */
export function Digits({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <span className={`sahay-text tabular-nums ${className}`}>{children}</span>
}

/** Indian digit grouping without words: 30000 -> 30,000; 1234567 -> 12,34,567. */
export function groupIndian(digits: string | number): string {
  const s = String(digits).replace(/[^0-9]/g, '')
  if (s.length <= 3) return s
  const last3 = s.slice(-3)
  const rest = s.slice(0, -3).replace(/\B(?=(\d{2})+(?!\d))/g, ',')
  return `${rest},${last3}`
}
