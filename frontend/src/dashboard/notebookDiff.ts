/**
 * Line-level comparison of two Notebook snapshots (one mental model, two simulated days).
 *
 * Why this exists: Beat 4 is "judges watch the agent's beliefs rewrite themselves". The backend
 * sends `diffs` (added / removed lines between consecutive days); we trust those when present and
 * only use the `diff` package to keep a readable order (removed lines next to where they were) and
 * as a fallback when the backend did not send a diff.
 */
import { diffArrays } from 'diff'
import type { NotebookDiff, NotebookResponse } from '../contracts'

export type BeliefKind = 'same' | 'added' | 'removed'

export interface BeliefLine {
  text: string
  kind: BeliefKind
}

const BULLET = /^\s*(?:[-*•]|\d+[.)])\s+/

/** Split a mental model's content into belief lines (one per non-empty line, bullet stripped). */
export function splitBeliefs(content: string | null | undefined): string[] {
  if (!content) return []
  return content
    .split(/\r?\n/)
    .map((line) => line.replace(BULLET, '').trim())
    .filter((line) => line.length > 0 && !/^#+\s*$/.test(line))
}

/** Comparison key: case, bullets and whitespace never count as a change. */
export function normaliseBelief(line: string): string {
  return line.replace(BULLET, '').replace(/\s+/g, ' ').trim().toLowerCase()
}

/**
 * Merge the previous and current beliefs into one ordered list with kinds.
 * - `prev === null` (the first available day): everything is `same` (nothing to compare with).
 * - `server` given: a current line is `added` only if the backend listed it; removed lines are
 *   exactly the backend's `removed` (placed where the line diff found them, else at the end).
 * - no `server`: the client line diff decides.
 */
export function diffBeliefs(
  prev: string[] | null,
  cur: string[],
  server?: Pick<NotebookDiff, 'added' | 'removed'> | null,
): BeliefLine[] {
  if (prev === null) return cur.map((text) => ({ text, kind: 'same' }))

  const changes = diffArrays(prev, cur, {
    comparator: (a: string, b: string) => normaliseBelief(a) === normaliseBelief(b),
  })
  const addedSet = server ? new Set(server.added.map(normaliseBelief)) : null
  const removedSet = server ? new Set(server.removed.map(normaliseBelief)) : null
  const placedRemoved = new Set<string>()
  const out: BeliefLine[] = []

  for (const change of changes) {
    for (const text of change.value) {
      const key = normaliseBelief(text)
      if (change.removed) {
        if (!removedSet || removedSet.has(key)) {
          out.push({ text, kind: 'removed' })
          placedRemoved.add(key)
        }
      } else if (change.added) {
        out.push({ text, kind: !addedSet || addedSet.has(key) ? 'added' : 'same' })
      } else {
        out.push({ text, kind: addedSet?.has(key) ? 'added' : 'same' })
      }
    }
  }

  // Backend-reported removals the line diff did not place (e.g. different wording upstream).
  if (server) {
    for (const text of server.removed) {
      const key = normaliseBelief(text)
      if (!placedRemoved.has(key)) {
        out.push({ text: text.replace(BULLET, '').trim(), kind: 'removed' })
        placedRemoved.add(key)
      }
    }
  }
  return out
}

/** The backend's diff for one model between two specific days, if it sent one. */
export function findServerDiff(
  diffs: NotebookDiff[] | undefined,
  modelName: string,
  fromDay: number,
  toDay: number,
): NotebookDiff | null {
  return diffs?.find((d) => d.model_name === modelName && d.from_day === fromDay && d.to_day === toDay) ?? null
}

/** Canonical order of the four Notebook models (CONTRACTS section 9), by id suffix/prefix. */
const MODEL_ORDER: ((name: string) => boolean)[] = [
  (n) => n.startsWith('how-') && n.endsWith('-learns'),
  (n) => n.endsWith('-usual-slips'),
  (n) => n.startsWith('what-') && n.endsWith('-does-alone'),
  (n) => n.endsWith('-people-and-words'),
]

export function modelRank(name: string): number {
  const i = MODEL_ORDER.findIndex((match) => match(name))
  return i === -1 ? MODEL_ORDER.length : i
}

/** Days sorted ascending; models in canonical order. Pure (returns new arrays). */
export function sortNotebook(nb: NotebookResponse): NotebookResponse['days'] {
  return [...nb.days]
    .sort((a, b) => a.day - b.day)
    .map((d) => ({ ...d, models: [...d.models].sort((a, b) => modelRank(a.name) - modelRank(b.name)) }))
}

/** True when the snapshots are deterministic templates (Hindsight banks not built yet). */
export function isTemplateSnapshot(basedOn: string[] | undefined): boolean {
  return (basedOn ?? []).some((s) => s.toLowerCase().includes('simulated template'))
}
