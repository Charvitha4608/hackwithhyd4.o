/**
 * Learning chart (Beat 8): memory ON vs OFF per metric, from the replay simulator.
 *
 * Honesty rule (PLAN section 13): every simulated line and chart says "simulated"; the tiny real
 * pilot is drawn separately and labelled "real, n=<pilot_n>". One chart per metric (never a dual
 * axis). Memory OFF is also dashed, so the two series differ by more than colour.
 */
import { useState } from 'react'
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { ApiError, api } from '../api'
import type { ChartMetric, ChartResponse, MemoryMode } from '../contracts'
import { toRows } from './chartData'
import { Icon } from './icons'
import { ApiView, BUTTON_SECONDARY, Badge, Card, EmptyState, useApiData } from './shared'

/** Categorical slots 1 and 2 of the validated reference palette (dataviz skill). */
const SERIES_STYLE: Record<MemoryMode, { colour: string; dash?: string; name: string }> = {
  on: { colour: '#257de0', name: 'Memory ON' },
  off: { colour: '#f47230', dash: '8 5', name: 'Memory OFF' },
}
const PILOT_COLOUR = '#6a4ce2'
const TEXT_SECONDARY = '#475569'
const GRID = '#e2e8f0'

/** Load the chart; a 404 means replay has not produced chart.json yet (empty state, not an error). */
async function loadChart(): Promise<ChartResponse | null> {
  try {
    return await api.chart()
  } catch (err) {
    if (err instanceof ApiError && err.status === 404) return null
    throw err
  }
}

export function Chart() {
  const state = useApiData(loadChart, [])
  const [showTable, setShowTable] = useState(false)
  return (
    <ApiView state={{ ...state, data: state.loading ? null : (state.data ?? EMPTY) }} loadingLabel="Loading the learning chart…">
      {(chart) => {
        if (chart.metrics.length === 0) {
          return (
            <EmptyState title="No chart yet">
              Run <code className="font-mono">uv run --project backend python scripts/replay_simulator.py --dry-run</code> to
              build <code className="font-mono">data/metrics/chart.json</code>.
            </EmptyState>
          )
        }
        const simulated = chart.simulated !== false
        return (
          <div className="flex flex-col gap-6">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div className="flex flex-wrap items-center gap-3">
                <h2 className="text-3xl font-extrabold text-slate-900">Does memory help?{simulated ? ' (simulated)' : ''}</h2>
                {simulated ? (
                  <Badge tone="amber" title={chart.seed != null ? `replay seed ${chart.seed}` : undefined}>
                    simulated cohort
                  </Badge>
                ) : null}
                {chart.pilot && chart.pilot_n ? <Badge tone="violet">real pilot, n={chart.pilot_n}</Badge> : null}
              </div>
              <button
                type="button"
                className={BUTTON_SECONDARY}
                onClick={() => setShowTable((v) => !v)}
                aria-pressed={showTable}
                aria-label={showTable ? 'Show the charts' : 'Show the numbers as tables'}
              >
                <Icon name={showTable ? 'chart' : 'book'} /> {showTable ? 'Charts' : 'Table view'}
              </button>
            </div>
            <div className="grid gap-6 xl:grid-cols-2">
              {chart.metrics.map((m) => (
                <MetricChart
                  key={m.metric_id}
                  metric={m}
                  simulated={simulated}
                  pilotValue={chart.pilot?.[m.metric_id] ?? null}
                  pilotN={chart.pilot_n ?? null}
                  table={showTable}
                />
              ))}
            </div>
          </div>
        )
      }}
    </ApiView>
  )
}

const EMPTY: ChartResponse = { simulated: true, metrics: [] }

function seriesName(memory: MemoryMode, simulated: boolean): string {
  return `${SERIES_STYLE[memory].name}${simulated ? ' (simulated)' : ''}`
}

function MetricChart({
  metric,
  simulated,
  pilotValue,
  pilotN,
  table,
}: {
  metric: ChartMetric
  simulated: boolean
  pilotValue: number | null
  pilotN: number | null
  table: boolean
}) {
  const rows = toRows(metric)
  const present = (['on', 'off'] as const).filter((mem) => metric.series.some((s) => s.memory === mem))
  const title = `${metric.title_en}${simulated ? ' (simulated)' : ''}`
  const pilotLabel = `real, n=${pilotN ?? '?'}`

  return (
    <Card title={title} icon="chart">
      {table ? (
        <table className="w-full text-left text-lg">
          <caption className="sr-only">{title}</caption>
          <thead>
            <tr className="border-b-2 border-slate-200 text-slate-600">
              <th scope="col" className="py-2">Day</th>
              {present.map((mem) => (
                <th key={mem} scope="col" className="py-2">
                  {seriesName(mem, simulated)} ({metric.unit})
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.day} className="border-b border-slate-100">
                <th scope="row" className="py-1 font-semibold">{r.day}</th>
                {present.map((mem) => (
                  <td key={mem} className="py-1 tabular-nums">{r[mem] ?? '–'}</td>
                ))}
              </tr>
            ))}
            {pilotValue != null ? (
              <tr>
                <th scope="row" className="py-1 font-semibold text-violet-800">Pilot</th>
                <td colSpan={present.length} className="py-1 text-violet-800">
                  {pilotValue} {metric.unit} ({pilotLabel})
                </td>
              </tr>
            ) : null}
          </tbody>
        </table>
      ) : (
        <div className="h-80 w-full" role="img" aria-label={`${title}: line chart of ${present.map((m) => SERIES_STYLE[m].name).join(' and ')} by simulated day`}>
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={rows} margin={{ top: 16, right: 24, bottom: 8, left: 8 }}>
              <CartesianGrid stroke={GRID} vertical={false} />
              <XAxis
                dataKey="day"
                type="number"
                domain={['dataMin', 'dataMax']}
                allowDecimals={false}
                tick={{ fill: TEXT_SECONDARY, fontSize: 16 }}
                label={{ value: 'Simulated day', position: 'insideBottom', offset: -4, fill: TEXT_SECONDARY, fontSize: 14 }}
                height={48}
              />
              <YAxis
                tick={{ fill: TEXT_SECONDARY, fontSize: 16 }}
                width={56}
                label={{ value: metric.unit, angle: -90, position: 'insideLeft', fill: TEXT_SECONDARY, fontSize: 14 }}
              />
              <Tooltip
                contentStyle={{ fontSize: 16, borderRadius: 12 }}
                labelFormatter={(d) => `Day ${String(d)}`}
              />
              <Legend wrapperStyle={{ fontSize: 16, color: TEXT_SECONDARY }} />
              {present.map((mem) => (
                <Line
                  key={mem}
                  type="monotone"
                  dataKey={mem}
                  name={seriesName(mem, simulated)}
                  stroke={SERIES_STYLE[mem].colour}
                  strokeWidth={3}
                  strokeDasharray={SERIES_STYLE[mem].dash}
                  dot={{ r: 4, strokeWidth: 2, fill: '#ffffff' }}
                  activeDot={{ r: 7 }}
                  connectNulls
                  isAnimationActive={false}
                />
              ))}
              {pilotValue != null ? (
                <ReferenceLine
                  y={pilotValue}
                  stroke={PILOT_COLOUR}
                  strokeWidth={2}
                  strokeDasharray="2 4"
                  label={{ value: pilotLabel, position: 'insideTopRight', fill: PILOT_COLOUR, fontSize: 16, fontWeight: 700 }}
                />
              ) : null}
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </Card>
  )
}

export default Chart
