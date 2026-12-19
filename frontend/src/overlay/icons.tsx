/**
 * Icons only Sahay's overlay uses (the phone's own icons live in src/icons).
 * Decorative SVGs (aria-hidden): the accessible name is on the button around them.
 */
import type { ReactNode, SVGProps } from 'react'

interface P extends Omit<SVGProps<SVGSVGElement>, 'children'> {
  size?: number
}

function Svg({ size = 24, children, ...rest }: P & { children: ReactNode }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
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

/** Pointing hand, fingertip at (8, 1.5) of a 24 box (the Finger component aims that point). */
export function PointingHand({ size = 72 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden="true" focusable="false">
      <path
        d="M8 1.5c1 0 1.8.8 1.8 1.8v7.2l.3-.1V8.6c0-1 .8-1.7 1.7-1.7s1.7.8 1.7 1.7v1.6c.2-.8.9-1.3 1.7-1.3 1 0 1.7.8 1.7 1.7v1.4c.3-.6.9-.9 1.5-.9.9 0 1.6.7 1.6 1.6v4.4c0 3.6-2.9 6.4-6.4 6.4h-1.7c-1.9 0-3.6-.9-4.8-2.4l-3.9-5c-.6-.8-.5-1.9.3-2.5.8-.6 1.9-.5 2.5.2l1.2 1.4V3.3c0-1 .8-1.8 1.8-1.8z"
        fill="#fde7c8"
        stroke="#7c4a1e"
        strokeWidth="1.1"
        strokeLinejoin="round"
      />
    </svg>
  )
}

/** A speaker with a curved "again" arrow: say it again. (Two circling arrows read as "refresh".) */
export function RepeatIcon(p: P) {
  return (
    <Svg {...p}>
      <path d="M3 10v4h3l4 3.5v-11L6 10H3z" />
      <path d="M14.5 7.5a6 6 0 1 1-.8 9" />
      <path d="M14.5 3.8v3.9h3.9" />
    </Svg>
  )
}

/** A tortoise: say it slowly, in small pieces. (A row of dots read as nothing.) */
export function SlowerIcon(p: P) {
  return (
    <Svg {...p}>
      <path d="M2.5 15.5a7.5 7 0 0 1 15 0z" fill="currentColor" fillOpacity="0.2" />
      <path d="M2 15.5h16.5" />
      <path d="M6.5 10.5l1.5 5M13.5 10.5l-1.5 5M4.2 12.5h11.6" />
      <path d="M17.3 13.6l1.2-.7" />
      <circle cx="20.4" cy="12.2" r="2.1" />
      <path d="M5 15.5v3M15 15.5v3" />
    </Svg>
  )
}

/** The same pointing finger Sahay draws on the phone, as an outline: show me where. */
export function ShowMeIcon(p: P) {
  return (
    <Svg {...p}>
      <path d="M22 14a8 8 0 0 1-8 8" />
      <path d="M18 11v-1a2 2 0 0 0-2-2a2 2 0 0 0-2 2" />
      <path d="M14 10V9a2 2 0 0 0-2-2a2 2 0 0 0-2 2v1" />
      <path d="M10 9.5V4a2 2 0 0 0-2-2a2 2 0 0 0-2 2v10" />
      <path d="M18 11a2 2 0 1 1 4 0v3a8 8 0 0 1-8 8h-2c-2.8 0-4.5-.86-5.99-2.34l-3.6-3.6a2 2 0 0 1 2.83-2.82L7 15" />
    </Svg>
  )
}

/** Five-point star (celebration). */
export function StarFilled({ size = 48, className = '' }: { size?: number; className?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" className={className} aria-hidden="true" focusable="false">
      <path
        d="M12 2.5l2.9 6 6.6.8-4.9 4.6 1.3 6.5L12 17.2l-5.9 3.2 1.3-6.5L2.5 9.3l6.6-.8z"
        fill="#fbbf24"
        stroke="#b45309"
        strokeWidth="1"
        strokeLinejoin="round"
      />
    </svg>
  )
}

/** Hourglass (waiting for the family). */
export function HourglassIcon(p: P) {
  return (
    <Svg {...p}>
      <path d="M6 2h12M6 22h12M7 2c0 5 10 5 10 10S7 17 7 22M17 2c0 5-10 5-10 10s10 5 10 10" />
    </Svg>
  )
}
