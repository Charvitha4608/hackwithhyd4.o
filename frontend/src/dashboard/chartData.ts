/**
 * Pure data shaping for the learning chart, kept apart from Chart.tsx so importing it never pulls
 * in recharts (the Chart tab itself is code-split).
 */
import type { ChartMetric } from '../contracts'

export interface ChartRow {
  day: number
  on?: number
  off?: number
}

/** Merge a metric's ON/OFF series into one row per simulated day, sorted by day. */
export function toRows(metric: ChartMetric): ChartRow[] {
  const rows = new Map<number, ChartRow>()
  for (const series of metric.series) {
    for (const p of series.points) {
      const row = rows.get(p.day) ?? { day: p.day }
      row[series.memory] = p.value
      rows.set(p.day, row)
    }
  }
  return [...rows.values()].sort((a, b) => a.day - b.day)
}
