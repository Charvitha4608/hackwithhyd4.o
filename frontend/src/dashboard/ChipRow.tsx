/**
 * "Why?" chips: the memory (or rule) behind a hint, warning or STOP.
 *
 * Exported for the overlay to reuse on family/judge surfaces. On the phone itself a chip is an
 * icon plus digits only (AGENTS.md invariant 9), so the overlay should pass `iconOnly` there.
 * Source decides the icon so identity never rests on colour alone.
 */
import type { Chip, ChipSource } from '../contracts'
import { Icon, type IconName } from './icons'
import { formatSimDate } from './shared'

export interface ChipSourceMeta {
  icon: IconName
  label: string
  /** pill colours; calm tones, red is never used (red = STOP only) */
  className: string
}

export const CHIP_SOURCES: Record<ChipSource, ChipSourceMeta> = {
  own: { icon: 'user', label: 'Her own history', className: 'bg-sky-50 text-sky-900 ring-sky-300' },
  community: { icon: 'users', label: 'Other elders', className: 'bg-violet-50 text-violet-900 ring-violet-300' },
  rule: { icon: 'shield', label: 'Safety rule', className: 'bg-amber-50 text-amber-950 ring-amber-300' },
  family: { icon: 'home', label: 'Family', className: 'bg-emerald-50 text-emerald-900 ring-emerald-300' },
}

export interface ChipPillProps {
  chip: Chip
  size?: 'md' | 'lg'
  /** icon + digits only (for the simulated phone: no words there) */
  iconOnly?: boolean
}

/** One chip: source icon, text, "seen N times", last seen (simulated date). */
export function ChipPill({ chip, size = 'md', iconOnly = false }: ChipPillProps) {
  const meta = CHIP_SOURCES[chip.source] ?? CHIP_SOURCES.rule
  const text = size === 'lg' ? 'text-lg' : 'text-base'
  const proof = chip.proof_count != null && chip.proof_count > 0 ? chip.proof_count : null
  const describe = [
    meta.label,
    iconOnly ? null : chip.text,
    proof ? `seen ${proof} ${proof === 1 ? 'time' : 'times'}` : null,
    chip.last_seen ? `last seen ${formatSimDate(chip.last_seen)}` : null,
  ]
    .filter(Boolean)
    .join(', ')

  if (iconOnly) {
    return (
      <span
        className={`inline-flex items-center gap-1 rounded-full px-3 py-1 font-bold ring-1 ${meta.className} ${text}`}
        aria-label={describe}
        title={describe}
      >
        <Icon name={meta.icon} size={size === 'lg' ? 22 : 18} />
        {/* sahay-text: the "blur all text" QA toggle hides these digits on the phone too */}
        {proof ? <span className="sahay-text">{proof}</span> : null}
      </span>
    )
  }

  return (
    <li
      className={`flex flex-wrap items-center gap-x-2 gap-y-1 rounded-2xl px-3 py-2 ring-1 ${meta.className} ${text}`}
      title={chip.memory_ids?.length ? `memory ids: ${chip.memory_ids.join(', ')}` : undefined}
    >
      <Icon name={meta.icon} size={size === 'lg' ? 22 : 18} title={meta.label} />
      <span className="font-medium">{chip.text}</span>
      {proof ? (
        <span className="rounded-full bg-white/70 px-2 text-sm font-bold">
          seen {proof}×
        </span>
      ) : null}
      {chip.last_seen ? <span className="text-sm opacity-80">last {formatSimDate(chip.last_seen)}</span> : null}
    </li>
  )
}

export interface ChipRowProps {
  chips: Chip[] | null | undefined
  size?: 'md' | 'lg'
  iconOnly?: boolean
  /** shown when there are no chips; omit to render nothing */
  emptyText?: string
  /** visible heading, e.g. "Why?" */
  label?: string
}

/** A wrapped row of Why? chips. */
export function ChipRow({ chips, size = 'md', iconOnly = false, emptyText, label }: ChipRowProps) {
  const list = chips ?? []
  if (list.length === 0) {
    return emptyText ? <p className="text-base text-slate-500">{emptyText}</p> : null
  }
  if (iconOnly) {
    return (
      <div className="flex flex-wrap gap-2" aria-label={label ?? 'Why'}>
        {list.map((chip, i) => (
          <ChipPill key={`${chip.source}-${i}`} chip={chip} size={size} iconOnly />
        ))}
      </div>
    )
  }
  return (
    <div className="flex flex-wrap items-start gap-2">
      {label ? <span className="pt-2 text-sm font-bold uppercase tracking-wide text-slate-500">{label}</span> : null}
      <ul className="flex flex-wrap gap-2" aria-label={label ?? 'Why'}>
        {list.map((chip, i) => (
          <ChipPill key={`${chip.source}-${i}-${chip.text}`} chip={chip} size={size} />
        ))}
      </ul>
    </div>
  )
}

export default ChipRow
