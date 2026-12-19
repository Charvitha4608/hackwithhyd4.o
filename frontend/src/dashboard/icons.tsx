/**
 * Tiny inline stroke-icon set for the family dashboard and judge tools.
 *
 * Why hand-drawn SVG instead of an icon package: AGENTS.md section 3 limits dependencies, and
 * emoji render differently on every projector/OS. These are 24x24 stroke paths that inherit
 * `currentColor`, so a calm text colour (or red, only for STOP) styles them.
 */
import type { SVGProps } from 'react'

export type IconName =
  | 'user'
  | 'users'
  | 'shield'
  | 'home'
  | 'stop'
  | 'book'
  | 'star'
  | 'clock'
  | 'lock'
  | 'play'
  | 'pause'
  | 'mic'
  | 'check'
  | 'cross'
  | 'bell'
  | 'chart'
  | 'compass'
  | 'pen'
  | 'download'
  | 'trash'
  | 'eye'
  | 'eye-off'
  | 'hand'
  | 'speech'
  | 'coin'
  | 'refresh'
  | 'steps'
  | 'tag'
  | 'bolt'

const PATHS: Record<IconName, string[]> = {
  // a lightning bolt: wake the sleeping services before presenting
  bolt: ['M13 2 4 14h6l-1 8 9-12h-6z'],
  // a staircase: a skill climbing from full guidance to doing it alone
  steps: ['M3 20h5v-5h5v-5h5V5h3', 'M3 20h18'],
  // a name tag: the small names under icons
  tag: ['M3 12V4h8l10 10-8 8z', 'M7.5 8.5h.01'],
  user: ['M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8z', 'M4 21a8 8 0 0 1 16 0'],
  users: [
    'M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z',
    'M2 21a7 7 0 0 1 14 0',
    'M16 3.5a4 4 0 0 1 0 7.5',
    'M18 14a6 6 0 0 1 4 7',
  ],
  shield: ['M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6l8-3z'],
  home: ['M3 11l9-8 9 8', 'M5 9.5V21h5v-6h4v6h5V9.5'],
  stop: ['M8 3h8l5 5v8l-5 5H8l-5-5V8z', 'M9 12h6'],
  book: ['M4 19V5a2 2 0 0 1 2-2h14v14H6a2 2 0 0 0-2 2z', 'M4 19a2 2 0 0 0 2 2h14v-4'],
  star: ['M12 3l2.8 5.7 6.2.9-4.5 4.4 1.1 6.2L12 17.3 6.4 20.2l1.1-6.2L3 9.6l6.2-.9z'],
  clock: ['M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z', 'M12 7v5l3 2'],
  lock: ['M6 11h12v10H6z', 'M8 11V7a4 4 0 0 1 8 0v4'],
  play: ['M7 4l13 8-13 8z'],
  pause: ['M7 4h3v16H7z', 'M14 4h3v16h-3z'],
  mic: ['M12 15a3 3 0 0 0 3-3V6a3 3 0 0 0-6 0v6a3 3 0 0 0 3 3z', 'M5 11a7 7 0 0 0 14 0', 'M12 18v3'],
  check: ['M4 12.5l5 5L20 6.5'],
  cross: ['M6 6l12 12', 'M18 6L6 18'],
  bell: ['M6 16V11a6 6 0 0 1 12 0v5l2 2H4z', 'M10 21h4'],
  chart: ['M4 4v16h16', 'M7 15l4-4 3 3 5-6'],
  compass: ['M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z', 'M15.5 8.5l-2 5-5 2 2-5z'],
  pen: ['M4 20l4-1 11-11-3-3L5 16z', 'M14 7l3 3'],
  download: ['M12 4v11', 'M7 10l5 5 5-5', 'M4 20h16'],
  trash: ['M4 7h16', 'M9 7V4h6v3', 'M6 7l1 14h10l1-14'],
  eye: ['M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z', 'M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z'],
  'eye-off': ['M3 3l18 18', 'M10.6 5.1A10 10 0 0 1 12 5c6.5 0 10 7 10 7a17 17 0 0 1-3.2 4.1', 'M6.6 6.6C3.8 8.4 2 12 2 12s3.5 7 10 7a9.7 9.7 0 0 0 5.4-1.6'],
  hand: [
    'M8 13V5.5a1.5 1.5 0 0 1 3 0V11',
    'M11 10.5V4a1.5 1.5 0 0 1 3 0v7',
    'M14 10.5V5.5a1.5 1.5 0 0 1 3 0V14a7 7 0 0 1-7 7h-.5a6 6 0 0 1-5-2.7L2.7 15a1.5 1.5 0 0 1 2.4-1.8L8 16',
  ],
  speech: ['M4 5h16v11H9l-5 4z'],
  coin: ['M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z', 'M9 8h6', 'M9 11h6', 'M10 8c3 0 3 6 0 6l4 3'],
  refresh: ['M20 11a8 8 0 0 0-14.9-3.5', 'M4 4v4h4', 'M4 13a8 8 0 0 0 14.9 3.5', 'M20 20v-4h-4'],
}

export interface IconProps extends Omit<SVGProps<SVGSVGElement>, 'name'> {
  name: IconName
  /** pixel size of the square icon (default 24) */
  size?: number
  /** accessible name; omit for decorative icons (then aria-hidden) */
  title?: string
}

/** One stroke icon. Decorative by default; pass `title` when the icon carries meaning alone. */
export function Icon({ name, size = 24, title, strokeWidth = 2, ...rest }: IconProps) {
  return (
    <svg
      viewBox="0 0 24 24"
      width={size}
      height={size}
      fill="none"
      stroke="currentColor"
      strokeWidth={strokeWidth}
      strokeLinecap="round"
      strokeLinejoin="round"
      role={title ? 'img' : undefined}
      aria-hidden={title ? undefined : true}
      aria-label={title}
      focusable="false"
      {...rest}
    >
      {title ? <title>{title}</title> : null}
      {PATHS[name].map((d) => (
        <path key={d} d={d} />
      ))}
    </svg>
  )
}
