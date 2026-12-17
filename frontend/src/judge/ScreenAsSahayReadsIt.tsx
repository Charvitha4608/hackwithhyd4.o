/**
 * "The screen as Sahay reads it": the TalkBack-style tree the backend receives (readScreen()).
 *
 * Why show it: judges can see Sahay works from labels, roles and boxes (like Android's
 * accessibility tree), never from message content, and that on a secure screen (the PIN pad) it
 * receives nothing at all. A mini wireframe draws the same boxes; the current target is
 * highlighted in both views.
 */
import { PHONE_HEIGHT, PHONE_WIDTH } from '../config'
import type { ScreenElement, ScreenSnapshot } from '../contracts'
import { Icon } from '../dashboard/icons'

const WIRE_SCALE = 0.36

export interface ScreenAsSahayReadsItProps {
  snapshot: ScreenSnapshot | null
  /** element the current guidance points at (highlighted) */
  targetId?: string | null
}

function Wireframe({ elements, targetId }: { elements: ScreenElement[]; targetId?: string | null }) {
  return (
    <svg
      width={PHONE_WIDTH * WIRE_SCALE}
      height={PHONE_HEIGHT * WIRE_SCALE}
      viewBox={`0 0 ${PHONE_WIDTH} ${PHONE_HEIGHT}`}
      className="shrink-0 rounded-xl bg-slate-900"
      role="img"
      aria-label="Wireframe of the element boxes Sahay receives"
    >
      {elements.map((el) => {
        const [x1, y1, x2, y2] = el.bbox
        const isTarget = el.id === targetId
        return (
          <rect
            key={el.id}
            x={x1}
            y={y1}
            width={Math.max(2, x2 - x1)}
            height={Math.max(2, y2 - y1)}
            rx={8}
            fill={isTarget ? 'rgba(250, 204, 21, 0.45)' : el.tappable ? 'rgba(56, 189, 248, 0.18)' : 'rgba(148, 163, 184, 0.12)'}
            stroke={isTarget ? '#facc15' : el.tappable ? '#38bdf8' : '#64748b'}
            strokeWidth={isTarget ? 8 : 3}
          />
        )
      })}
    </svg>
  )
}

export function ScreenAsSahayReadsIt({ snapshot, targetId }: ScreenAsSahayReadsItProps) {
  if (!snapshot) {
    return (
      <section aria-label="Screen as Sahay reads it" className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
        <h2 className="text-2xl font-bold text-slate-900">Screen as Sahay reads it</h2>
        <p className="mt-2 text-lg text-slate-500">No screen yet.</p>
      </section>
    )
  }

  const elements = snapshot.elements ?? []
  const secure = snapshot.secure === true

  return (
    <section aria-label="Screen as Sahay reads it" className="flex flex-col gap-4 rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
      <header className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-2xl font-bold text-slate-900">Screen as Sahay reads it</h2>
        <code className="rounded-lg bg-slate-100 px-2 py-1 font-mono text-base text-slate-800">{snapshot.screen_id}</code>
      </header>

      {secure ? (
        <div className="flex items-center gap-4 rounded-xl bg-slate-900 p-6 text-white">
          <Icon name="eye-off" size={48} />
          <div>
            <p className="text-2xl font-bold">Secure screen: Sahay sees nothing</p>
            <p className="text-lg text-slate-300">Like Android's FLAG_SECURE: no elements, no taps are sent. She types her secret number herself.</p>
          </div>
        </div>
      ) : elements.length === 0 ? (
        <p className="text-lg text-slate-500">No elements reported on this screen.</p>
      ) : (
        <div className="flex flex-wrap gap-4">
          <Wireframe elements={elements} targetId={targetId} />
          <div className="min-w-0 flex-1 overflow-x-auto">
            <table className="w-full text-left text-base">
              <caption className="sr-only">Elements on {snapshot.screen_id}</caption>
              <thead>
                <tr className="border-b-2 border-slate-200 text-sm uppercase tracking-wide text-slate-500">
                  <th scope="col" className="py-1 pr-2">id</th>
                  <th scope="col" className="py-1 pr-2">role</th>
                  <th scope="col" className="py-1 pr-2">label</th>
                  <th scope="col" className="py-1 pr-2">icon</th>
                  <th scope="col" className="py-1 pr-2">colour</th>
                  <th scope="col" className="py-1">bbox</th>
                </tr>
              </thead>
              <tbody>
                {elements.map((el) => {
                  const isTarget = el.id === targetId
                  return (
                    <tr
                      key={el.id}
                      aria-current={isTarget ? 'true' : undefined}
                      className={`border-b border-slate-100 ${isTarget ? 'bg-yellow-100 font-bold' : ''} ${el.tappable ? '' : 'text-slate-500'}`}
                    >
                      <td className="py-1 pr-2 font-mono text-sm">
                        {isTarget ? <span className="mr-1" aria-label="target">▶</span> : null}
                        {el.id}
                      </td>
                      <td className="py-1 pr-2">{el.role}</td>
                      <td className="py-1 pr-2">
                        {el.label}
                        {el.value ? <span className="ml-1 font-mono text-sm">= {el.value}</span> : null}
                      </td>
                      <td className="py-1 pr-2">{el.icon ?? '–'}</td>
                      <td className="py-1 pr-2">{el.colour ?? '–'}</td>
                      <td className="py-1 font-mono text-sm tabular-nums">[{el.bbox.join(', ')}]</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}
      <p className="text-sm text-slate-500">Labels only. Message text written by other people is never part of this tree.</p>
    </section>
  )
}

export default ScreenAsSahayReadsIt
