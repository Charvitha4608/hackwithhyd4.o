/**
 * Practice progress (feature B): Practice -> Ready -> Doing it for real, per money task.
 *
 * Why a stepper: memory decides when she is ready for real money (3 clean practice runs, computed
 * by the deterministic scoreboard), and the family should see that decision and its reason.
 */
import { api } from '../api'
import type { PracticeStage, Slug } from '../contracts'
import { Icon } from './icons'
import { PRACTICE_STAGES, taskLabel } from './labels'
import { ApiView, Card, EmptyState, useApiData } from './shared'

export function PracticeStepper({ task, stage }: { task: string; stage: PracticeStage }) {
  const reached = PRACTICE_STAGES.findIndex((s) => s.stage === stage)
  const current = PRACTICE_STAGES[Math.max(0, reached)]
  return (
    <li className="flex flex-col gap-4 rounded-2xl bg-slate-50 p-5 ring-1 ring-slate-200">
      <h4 className="flex items-center gap-3 text-2xl font-bold text-slate-900">
        <Icon name="coin" size={28} className="text-sky-700" />
        {taskLabel(task)}
      </h4>
      <ol className="grid grid-cols-3 gap-2" aria-label={`${taskLabel(task)}: ${current.title}`}>
        {PRACTICE_STAGES.map((s, i) => {
          const done = i < reached
          const here = i === reached
          return (
            <li
              key={s.stage}
              aria-current={here ? 'step' : undefined}
              className={`flex min-h-16 items-center justify-center gap-2 rounded-xl px-3 text-center text-lg font-bold ${
                here
                  ? 'bg-sky-700 text-white'
                  : done
                    ? 'bg-sky-100 text-sky-900'
                    : 'bg-white text-slate-400 ring-1 ring-slate-200'
              }`}
            >
              {done ? <Icon name="check" size={22} /> : null}
              {s.title}
            </li>
          )
        })}
      </ol>
      <p className="text-lg text-slate-700">{current.explain}</p>
    </li>
  )
}

export function PracticeStages({ practice }: { practice: Record<string, PracticeStage> | null | undefined }) {
  const entries = Object.entries(practice ?? {})
  if (entries.length === 0) {
    return (
      <EmptyState title="No practice yet">
        Money tasks show Practice → Ready → Doing it for real once she starts practising with pretend money.
      </EmptyState>
    )
  }
  return (
    <ul className="flex flex-col gap-4">
      {entries.map(([task, stage]) => (
        <PracticeStepper key={task} task={task} stage={stage} />
      ))}
    </ul>
  )
}

export interface PracticeProps {
  elderId: Slug
  day?: number
  memory?: string
}

export function Practice({ elderId, day, memory }: PracticeProps) {
  const state = useApiData(() => api.dashboard(elderId), [elderId, day, memory])
  return (
    <ApiView state={state} loadingLabel="Loading practice progress…">
      {(d) => (
        <Card title="Practice with pretend money" icon="coin">
          <PracticeStages practice={d.practice} />
          <p className="mt-4 text-base text-slate-500">
            Ready after 3 clean practice runs in a row: no slip at the person, the amount or the Pay step, and no help
            needed. Sahay counts this from her own record.
          </p>
        </Card>
      )}
    </ApiView>
  )
}

export default Practice
