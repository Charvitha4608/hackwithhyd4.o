/** Pictures for tasks and places (no words): used by the confirm view and the picture tiles. */
import {
  ChatBubbleIcon,
  ClockIcon,
  DemoBankLogo,
  EnvelopeIcon,
  HandsetIcon,
  HouseIcon,
  KeypadIcon,
  PersonIcon,
  RupeeCoinIcon,
  ShieldIcon,
  StarIcon,
  VideoCameraIcon,
} from '../icons'
import type { TaskId } from '../contracts'
import type { PlaceIcon as PlaceIconName } from '../session/match'

export function PlaceIcon({ place, size }: { place: PlaceIconName; size: number }) {
  switch (place) {
    case 'star':
      return <StarIcon size={size} />
    case 'keypad':
      return <KeypadIcon size={size} />
    case 'clock':
      return <ClockIcon size={size} />
    case 'bank':
      return <DemoBankLogo size={size} />
    case 'envelope':
      return <EnvelopeIcon size={size} />
    case 'chat':
      return <ChatBubbleIcon size={size} />
    case 'person':
      return <PersonIcon size={size} />
    case 'handset':
      return <HandsetIcon size={size} />
    default:
      return <HouseIcon size={size} />
  }
}

/** Badge colours per task: green for calls (like the phone's call buttons), blue for money. */
export function TaskBadge({ task, size }: { task: TaskId | 'im_lost'; size: number }) {
  const inner = Math.round(size * 0.58)
  const cls =
    task === 'video_call'
      ? 'bg-emerald-600 text-white'
      : task === 'send_money'
        ? 'bg-sky-700 text-white'
        : task === 'stop_switch'
          ? 'bg-amber-500 text-white'
          : 'bg-slate-600 text-white'
  return (
    <span
      className={`inline-flex items-center justify-center rounded-full ring-4 ring-white ${cls}`}
      style={{ width: size, height: size }}
      aria-hidden="true"
    >
      {task === 'video_call' ? (
        <VideoCameraIcon size={inner} />
      ) : task === 'send_money' ? (
        <RupeeCoinIcon size={inner} />
      ) : task === 'stop_switch' ? (
        <ShieldIcon size={inner} />
      ) : (
        <HouseIcon size={inner} />
      )}
    </span>
  )
}
