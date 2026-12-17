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

/** Two curved arrows: say it again. */
export function RepeatIcon(p: P) {
  return (
    <Svg {...p}>
      <path d="M4 11a8 8 0 0 1 13.7-5.6L20 7.7" />
      <path d="M20 3v4.7h-4.7" />
      <path d="M20 13a8 8 0 0 1-13.7 5.6L4 16.3" />
      <path d="M4 21v-4.7h4.7" />
    </Svg>
  )
}

/** Three spaced dots on a line: say it in smaller pieces with pauses. */
export function SlowerIcon(p: P) {
  return (
    <Svg {...p}>
      <circle cx="4" cy="12" r="2" fill="currentColor" />
      <circle cx="12" cy="12" r="2" fill="currentColor" />
      <circle cx="20" cy="12" r="2" fill="currentColor" />
      <path d="M2 18h20" strokeDasharray="2 4" />
    </Svg>
  )
}

/** Eye with a pointing arrow: show me where. */
export function ShowMeIcon(p: P) {
  return (
    <Svg {...p}>
      <path d="M2 11s3.5-6 10-6 10 6 10 6-3.5 6-10 6S2 11 2 11z" />
      <circle cx="12" cy="11" r="2.6" />
      <path d="M12 19v3M9.5 20.5 12 23l2.5-2.5" />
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
