/**
 * "What Sahay learned today" (judge / family side, English): the event lines retained after the
 * session ended, where they went (always the live scratch bank, never a demo bank), and the
 * practice offer if the backend sent one.
 */
import { Icon } from '../dashboard/icons'
import { Badge, FOCUS_RING } from '../dashboard/shared'
import { useController, useSahay } from '../session/hooks'

export function LearnedToday() {
  const c = useController()
  const learned = useSahay((s) => s.learned)
  if (!learned) return null
  return (
    <section className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-slate-200 sahay-fade-in" aria-label="What Sahay learned today">
      {/* Title and close on one line, the saved / not-saved badge on its own line under it: a long
          "not saved: memory offline ..." badge used to squeeze the title to one word per line. */}
      <header className="mb-2 flex flex-col gap-2">
        <div className="flex items-center gap-2">
          <span className="shrink-0">
            <Icon name="book" />
          </span>
          <h2 className="text-lg font-bold text-slate-800">What Sahay learned today</h2>
          <button
            type="button"
            onClick={() => c.dismissLearned()}
            aria-label="Close"
            className={`ml-auto inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-slate-500 hover:bg-slate-100 ${FOCUS_RING}`}
          >
            <Icon name="cross" size={18} />
          </button>
        </div>
        <div>
          {learned.written ? (
            <Badge tone="green" title="Retained to the live scratch bank">
              saved to {learned.bank_id ?? 'live bank'}
            </Badge>
          ) : (
            <Badge tone="slate" title={learned.reason_not_written ?? undefined}>
              not saved{learned.reason_not_written ? `: ${learned.reason_not_written}` : ''}
            </Badge>
          )}
        </div>
      </header>
      {learned.learned_today.length ? (
        <ul className="flex flex-col gap-1.5 text-base text-slate-700">
          {learned.learned_today.map((line, i) => (
            <li key={i} className="rounded-xl bg-slate-50 px-3 py-2">
              {line}
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-base text-slate-500">Nothing new this time.</p>
      )}
      {learned.next ? (
        <p className="mt-3 flex items-center gap-2 text-base text-emerald-800">
          <Icon name="star" size={18} /> Next: {learned.next.subtitle_en ?? learned.next.line_id ?? 'a practice offer'}
        </p>
      ) : null}
    </section>
  )
}

export default LearnedToday
