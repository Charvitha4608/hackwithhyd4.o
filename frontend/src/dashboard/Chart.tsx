/**
 * Learning chart (Beat 8): memory ON vs OFF per metric, from the replay simulator.
 *
 * Honesty rule (PLAN section 13): every simulated line and chart says "simulated" (once per title,
 * plus the page badge); the tiny real pilot is drawn separately and labelled "real, n=<pilot_n>".
 * One chart per metric (never a dual axis). Memory OFF is also dashed, so the two series differ by
 * more than colour. Lines are straight segments between the real points (a curve would bulge past
 * them), and shares are shown as percentages.
 *
 * A headline above the charts states the main finding in one sentence, computed from the same
 * file: spoken help in her last week, memory ON vs OFF.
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
                <h2 className="text-3xl font-extrabold text-slate-900">Does memory help?</h2>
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
            <Headline metrics={chart.metrics} simulated={simulated} />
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

function seriesName(memory: MemoryMode, _simulated: boolean): string {
  // "simulated" is already on the page badge and in every title; once per chart is enough.
  return SERIES_STYLE[memory].name
}

/** A metric whose unit is a share (0..1) is drawn as a percentage. */
function isShare(metric: ChartMetric): boolean {
  return /share/i.test(metric.unit)
}

const pct = (v: number) => `${Math.round(v * 100)}%`

/** Average of the last `n` points of one series, or null. */
function lastAverage(metric: ChartMetric | undefined, memory: MemoryMode, n = 7): number | null {
  const pts = metric?.series.find((s) => s.memory === memory)?.points ?? []
  const tail = pts.slice(-n).map((p) => p.value).filter((v): v is number => typeof v === 'number')
  return tail.length ? tail.reduce((a, b) => a + b, 0) / tail.length : null
}

/** One sentence with the main number, from the "spoken direction" metric. */
function Headline({ metrics, simulated }: { metrics: ChartMetric[]; simulated: boolean }) {
  const m = metrics.find((x) => x.metric_id === 'assistance_per_step')
  const on = lastAverage(m, 'on')
  const off = lastAverage(m, 'off')
  if (on == null || off == null) return null
  return (
    <p className="rounded-2xl bg-white p-5 text-xl text-slate-800 shadow-sm ring-1 ring-slate-200">
      In her last week, Sahay had to speak a direction on <strong className="text-sky-800">{pct(on)}</strong> of steps with
      memory ON, against <strong className="text-orange-700">{pct(off)}</strong> with memory OFF
      {simulated ? ' (simulated persona)' : ''}.
    </p>
  )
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
  // The titles already end "(Amma, simulated)": add the word only when it is missing.
  const title = simulated && !/simulated/i.test(metric.title_en) ? `${metric.title_en} (simulated)` : metric.title_en
  const share = isShare(metric)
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
                  <td key={mem} className="py-1 tabular-nums">
                    {typeof r[mem] === 'number' ? (share ? pct(r[mem] as number) : r[mem]) : '–'}
                  </td>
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
                width={64}
                domain={share ? [0, 1] : ['auto', 'auto']}
                tickFormatter={share ? (v: number) => pct(v) : undefined}
                label={{ value: share ? '% of steps' : metric.unit, angle: -90, position: 'insideLeft', fill: TEXT_SECONDARY, fontSize: 14 }}
              />
              <Tooltip
                contentStyle={{ fontSize: 16, borderRadius: 12 }}
                labelFormatter={(d) => `Day ${String(d)}`}
                formatter={share ? (v) => (typeof v === 'number' ? pct(v) : String(v)) : undefined}
              />
              <Legend wrapperStyle={{ fontSize: 16, color: TEXT_SECONDARY }} />
              {present.map((mem) => (
                <Line
                  key={mem}
                  type="linear"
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
