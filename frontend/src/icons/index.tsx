/**
 * Inline SVG icons for the simulated phone and Sahay's overlay.
 *
 * Why inline SVG: the phone may show no words (AGENTS.md invariant 9), so every control is a
 * shape. Inline SVGs scale crisply at the large sizes elders need, inherit `currentColor`, and
 * add no dependency. Every icon is decorative (`aria-hidden`): the accessible name lives on the
 * button that wraps it (`aria-label` + `data-label`, which readScreen() reports).
 */
import type { ReactElement, SVGProps } from 'react'

export interface IconProps extends Omit<SVGProps<SVGSVGElement>, 'children'> {
  /** rendered width and height in CSS px (default 24) */
  size?: number
}

function Svg({ size = 24, viewBox = '0 0 24 24', children, ...rest }: IconProps & { children: ReactElement | ReactElement[] }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox={viewBox}
      fill="none"
      stroke="currentColor"
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
      {...rest}
    >
      {children}
    </svg>
  )
}

export function StarIcon(p: IconProps) {
  return (
    <Svg {...p}>
      <path
        fill="currentColor"
        d="M12 2.8l2.83 5.73 6.32.92-4.57 4.46 1.08 6.3L12 17.24l-5.66 2.97 1.08-6.3L2.85 9.45l6.32-.92z"
      />
    </Svg>
  )
}

export function ClockIcon(p: IconProps) {
  return (
    <Svg {...p}>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7v5l3.5 2" />
    </Svg>
  )
}

export function KeypadIcon(p: IconProps) {
  const dots: ReactElement[] = []
  for (let r = 0; r < 4; r++) {
    for (let c = 0; c < 3; c++) {
      if (r === 3 && c !== 1) continue
      dots.push(<circle key={`${r}-${c}`} cx={6 + c * 6} cy={3.5 + r * 5.5} r={1.7} fill="currentColor" stroke="none" />)
    }
  }
  return <Svg {...p}>{dots}</Svg>
}

export function HandsetIcon(p: IconProps) {
  return (
    <Svg {...p}>
      <path
        fill="currentColor"
        stroke="none"
        d="M6.6 10.8a15.1 15.1 0 006.6 6.6l2.2-2.2a1 1 0 011-.25 11.4 11.4 0 003.6.57 1 1 0 011 1V20a1 1 0 01-1 1A17 17 0 013 4a1 1 0 011-1h3.5a1 1 0 011 1c0 1.25.2 2.45.57 3.57a1 1 0 01-.25 1z"
      />
    </Svg>
  )
}

/** The handset turned down: the universal "end call" pictogram. */
export function HandsetDownIcon(p: IconProps) {
  return (
    <Svg {...p}>
      <path
        fill="currentColor"
        stroke="none"
        d="M12 9c-1.6 0-3.15.25-4.6.72v3.1c0 .4-.23.74-.56.9-.98.49-1.87 1.12-2.66 1.85a1 1 0 01-1.41-.02L.29 13.07a1 1 0 010-1.41C3.34 8.77 7.46 7 12 7s8.66 1.77 11.71 4.66a1 1 0 010 1.41l-2.48 2.48a1 1 0 01-1.41.02 11.3 11.3 0 00-2.66-1.85 1 1 0 01-.56-.9v-3.1A15 15 0 0012 9z"
      />
    </Svg>
  )
}

export function VideoCameraIcon(p: IconProps) {
  return (
    <Svg {...p}>
      <rect x="2" y="6" width="13" height="12" rx="2.5" fill="currentColor" stroke="none" />
      <path fill="currentColor" stroke="none" d="M16.5 10.2L22 7v10l-5.5-3.2z" />
    </Svg>
  )
}

export function VideoCameraOffIcon(p: IconProps) {
  return (
    <Svg {...p}>
      <rect x="2" y="6" width="13" height="12" rx="2.5" />
      <path d="M16.5 10.2L22 7v10l-5.5-3.2z" />
      <path d="M3 3l18 18" />
    </Svg>
  )
}

export function EnvelopeIcon(p: IconProps) {
  return (
    <Svg {...p}>
      <rect x="2.5" y="5" width="19" height="14" rx="2.5" />
      <path d="M3.5 6.5l8.5 6.5 8.5-6.5" />
    </Svg>
  )
}

/** A coin with a rupee mark drawn as strokes (a shape, not a word). */
export function RupeeCoinIcon(p: IconProps) {
  return (
    <Svg {...p}>
      <circle cx="12" cy="12" r="9.5" />
      <path d="M8.5 7.5h7M8.5 10.5h7M10 7.5c3.6 0 3.6 6 0 6H8.5l6 4.5" />
    </Svg>
  )
}

/** Bare rupee sign used in front of digits. */
export function RupeeIcon(p: IconProps) {
  return (
    <Svg {...p}>
      <path d="M6 4h12M6 9h12M9 4c5 0 5 9 0 9H6l9 7" />
    </Svg>
  )
}

export function HouseIcon(p: IconProps) {
  return (
    <Svg {...p}>
      <path d="M3 11l9-7 9 7" />
      <path d="M5.5 9.5V20h13V9.5" />
      <path d="M10 20v-5h4v5" />
    </Svg>
  )
}

export function ShieldIcon(p: IconProps) {
  return (
    <Svg {...p}>
      <path d="M12 2.5l8 3v6c0 5-3.4 8.6-8 10-4.6-1.4-8-5-8-10v-6z" />
      <path d="M8.5 12l2.5 2.5 4.5-5" />
    </Svg>
  )
}

export function ArrowUpRightIcon(p: IconProps) {
  return (
    <Svg {...p}>
      <path d="M6 18L18 6" />
      <path d="M8 6h10v10" />
    </Svg>
  )
}

export function TickIcon(p: IconProps) {
  return (
    <Svg {...p}>
      <path d="M4.5 12.5l5 5 10-11" />
    </Svg>
  )
}

export function CrossIcon(p: IconProps) {
  return (
    <Svg {...p}>
      <path d="M6 6l12 12M18 6L6 18" />
    </Svg>
  )
}

/** In-app back arrow (left-pointing). */
export function BackArrowIcon(p: IconProps) {
  return (
    <Svg {...p}>
      <path d="M20 12H5" />
      <path d="M11 5l-7 7 7 7" />
    </Svg>
  )
}

/** Android system-bar back: a left-pointing triangle outline. */
export function NavBackIcon(p: IconProps) {
  return (
    <Svg {...p}>
      <path d="M17 5L7 12l10 7z" />
    </Svg>
  )
}

export function CircleIcon(p: IconProps) {
  return (
    <Svg {...p}>
      <circle cx="12" cy="12" r="7.5" />
    </Svg>
  )
}

export function SquareIcon(p: IconProps) {
  return (
    <Svg {...p}>
      <rect x="5" y="5" width="14" height="14" rx="2" />
    </Svg>
  )
}

export function MicIcon(p: IconProps) {
  return (
    <Svg {...p}>
      <rect x="9" y="2.5" width="6" height="11" rx="3" fill="currentColor" stroke="none" />
      <path d="M5.5 11a6.5 6.5 0 0013 0M12 17.5V21M8.5 21h7" />
    </Svg>
  )
}

export function MicOffIcon(p: IconProps) {
  return (
    <Svg {...p}>
      <rect x="9" y="2.5" width="6" height="11" rx="3" />
      <path d="M5.5 11a6.5 6.5 0 0013 0M12 17.5V21M8.5 21h7" />
      <path d="M3 3l18 18" />
    </Svg>
  )
}

/** Sahay's "closed eyes" (blind on a secure screen). */
export function EyeClosedIcon(p: IconProps) {
  return (
    <Svg {...p}>
      <path d="M2.5 10c2.5 3.2 5.7 4.8 9.5 4.8s7-1.6 9.5-4.8" />
      <path d="M6 13.4L4.3 16M12 14.8V18M18 13.4l1.7 2.6M9 14.4l-.8 3M15 14.4l.8 3" />
    </Svg>
  )
}

export function ChatBubbleIcon(p: IconProps) {
  return (
    <Svg {...p}>
      <path
        fill="currentColor"
        stroke="none"
        d="M12 3c5.25 0 9.5 3.7 9.5 8.25S17.25 19.5 12 19.5c-1.2 0-2.35-.2-3.4-.55L3.5 21l1.55-4.1C3.75 15.45 2.5 13.45 2.5 11.25 2.5 6.7 6.75 3 12 3z"
      />
    </Svg>
  )
}

export function BackspaceIcon(p: IconProps) {
  return (
    <Svg {...p}>
      <path d="M8.5 5H20a1.5 1.5 0 011.5 1.5v11A1.5 1.5 0 0120 19H8.5L2.5 12z" />
      <path d="M11.5 9.5l5 5M16.5 9.5l-5 5" />
    </Svg>
  )
}

/** Grey head-and-shoulders: an unknown person / new payee. */
export function PersonIcon(p: IconProps) {
  return (
    <Svg {...p}>
      <circle cx="12" cy="8.5" r="4.2" fill="currentColor" stroke="none" />
      <path fill="currentColor" stroke="none" d="M3.5 21c.6-4.6 4-7.2 8.5-7.2s7.9 2.6 8.5 7.2z" />
    </Svg>
  )
}

export function LinkIcon(p: IconProps) {
  return (
    <Svg {...p}>
      <path d="M10 14a4.5 4.5 0 006.4 0l3.3-3.3a4.5 4.5 0 00-6.4-6.4L12 5.6" />
      <path d="M14 10a4.5 4.5 0 00-6.4 0l-3.3 3.3a4.5 4.5 0 006.4 6.4L12 18.4" />
    </Svg>
  )
}

export function SignalIcon(p: IconProps) {
  return (
    <Svg {...p}>
      <path fill="currentColor" stroke="none" d="M3 20h3v-4H3zM8.5 20h3v-8h-3zM14 20h3V8h-3zM19.5 20h3V4h-3z" />
    </Svg>
  )
}

export function WifiIcon(p: IconProps) {
  return (
    <Svg {...p}>
      <path d="M2 9a15 15 0 0120 0M5.5 12.5a10 10 0 0113 0M9 16a5 5 0 016 0" />
      <circle cx="12" cy="19.2" r="1.3" fill="currentColor" stroke="none" />
    </Svg>
  )
}

export function BatteryIcon(p: IconProps) {
  return (
    <Svg {...p}>
      <rect x="2" y="7" width="18" height="10" rx="2.5" />
      <rect x="4" y="9" width="12" height="6" rx="1" fill="currentColor" stroke="none" />
      <path d="M22 10.5v3" />
    </Svg>
  )
}

export function LockIcon(p: IconProps) {
  return (
    <Svg {...p}>
      <rect x="4.5" y="10.5" width="15" height="10.5" rx="2.5" fill="currentColor" stroke="none" />
      <path d="M8 10.5V7.5a4 4 0 018 0v3" />
    </Svg>
  )
}

/** Raised open hand (STOP). */
export function HandIcon(p: IconProps) {
  return (
    <Svg {...p}>
      <path d="M7 12.5V6a1.5 1.5 0 013 0v5M10 10.5V4.5a1.5 1.5 0 013 0v6M13 10.5V5.5a1.5 1.5 0 013 0v6M16 11.5V8.5a1.5 1.5 0 013 0V15a7 7 0 01-7 7h-.5a7 7 0 01-5.6-2.8L3 15.3a1.6 1.6 0 012.4-2.1L7 14.8" />
    </Svg>
  )
}

export function PlusIcon(p: IconProps) {
  return (
    <Svg {...p}>
      <path d="M12 5v14M5 12h14" />
    </Svg>
  )
}

export function HeartIcon(p: IconProps) {
  return (
    <Svg {...p}>
      <path
        fill="currentColor"
        stroke="none"
        d="M12 20.5s-8.5-5.1-8.5-11A4.75 4.75 0 0112 6.6a4.75 4.75 0 018.5 2.9c0 5.9-8.5 11-8.5 11z"
      />
    </Svg>
  )
}

/** A landscape photo thumbnail (pictures shared in chat). */
export function PhotoIcon(p: IconProps) {
  return (
    <Svg {...p}>
      <rect x="3" y="4.5" width="18" height="15" rx="2.5" />
      <circle cx="9" cy="10" r="1.8" fill="currentColor" stroke="none" />
      <path d="M4 18l5.5-5.5 4 4 2.5-2.5 4.5 4.5" />
    </Svg>
  )
}

/** Arrow showing a call came in (down-left) or went out (up-right), for Recents rows. */
export function CallDirectionIcon({ outgoing = false, ...p }: IconProps & { outgoing?: boolean }) {
  return (
    <Svg {...p}>
      {outgoing ? <path d="M7 17L17 7M9 7h8v8" /> : <path d="M17 7L7 17M15 17H7V9" />}
    </Svg>
  )
}

/**
 * Play money pictogram for practice mode: a banknote with a toy coin. Drawn as shapes only:
 * the word "PRACTICE" is not allowed on the phone (invariant 9), so this pattern is the marker.
 */
export function PlayMoneyIcon(p: IconProps) {
  return (
    <Svg viewBox="0 0 48 32" {...p}>
      <rect x="2" y="5" width="34" height="20" rx="3" />
      <circle cx="19" cy="15" r="5" />
      <path d="M6 9h4M28 21h4" />
      <circle cx="38" cy="22" r="8" fill="currentColor" stroke="none" opacity="0.5" />
      <circle cx="38" cy="22" r="4" />
    </Svg>
  )
}

/**
 * DemoBank's made-up mark: three stacked rounded bars rising inside a soft circle.
 * Deliberately abstract so it cannot be mistaken for any real bank (invariant 10).
 */
export function DemoBankLogo({ size = 40, ...rest }: IconProps) {
  // A bank building (made up, no real bank's mark). The old bar chart read as "signal" or "stats".
  return (
    <svg width={size} height={size} viewBox="0 0 40 40" aria-hidden="true" focusable="false" {...rest}>
      <circle cx="20" cy="20" r="19" fill="#e0f2fe" />
      <path d="M9 17 20 10l11 7z" fill="#0369a1" />
      <rect x="11" y="18.5" width="3" height="9" rx="1" fill="#0ea5e9" />
      <rect x="18.5" y="18.5" width="3" height="9" rx="1" fill="#0ea5e9" />
      <rect x="26" y="18.5" width="3" height="9" rx="1" fill="#0ea5e9" />
      <rect x="9" y="28.5" width="22" height="3" rx="1.5" fill="#0369a1" />
    </svg>
  )
}

/** Toggle knob used by the Stop Switch. */
export function ToggleIcon({ on = false, ...p }: IconProps & { on?: boolean }) {
  return (
    <Svg viewBox="0 0 40 24" {...p}>
      <rect x="1" y="2" width="38" height="20" rx="10" fill={on ? 'currentColor' : 'none'} />
      <circle cx={on ? 29 : 11} cy="12" r="7" fill={on ? '#fff' : 'currentColor'} stroke="none" />
    </Svg>
  )
}

/** Icon names used in readScreen() `icon` fields. Keep these stable: the engine may log them. */
export type IconName =
  | 'star' | 'clock' | 'keypad' | 'handset' | 'handset_down' | 'video_camera' | 'envelope'
  | 'rupee_coin' | 'house' | 'shield' | 'arrow_up_right' | 'tick' | 'cross' | 'back_arrow'
  | 'circle' | 'square' | 'mic' | 'chat_bubble' | 'backspace' | 'person' | 'link' | 'toggle'
