/** Confetti and stars when the task is done (calm colours, no red; pointer events pass through). */
import { useMemo, type CSSProperties } from 'react'
import { StarFilled } from './icons'

const COLOURS = ['#38bdf8', '#34d399', '#fbbf24', '#a78bfa', '#f9a8d4', '#5eead4']
const PIECES = 36

/** Deterministic pseudo-random so the layout is stable across renders. */
function rand(i: number, salt: number): number {
  const x = Math.sin(i * 12.9898 + salt * 78.233) * 43758.5453
  return x - Math.floor(x)
}

export function Celebrate() {
  const pieces = useMemo(
    () =>
      Array.from({ length: PIECES }, (_, i) => ({
        left: Math.round(rand(i, 1) * 380),
        colour: COLOURS[i % COLOURS.length],
        fall: 2 + rand(i, 2) * 1.6,
        delay: rand(i, 3) * 1.4,
      })),
    [],
  )
  return (
    <div className="pointer-events-none absolute inset-0 z-[46] overflow-hidden" role="img" aria-label="Well done">
      {pieces.map((p, i) => (
        <span
          key={i}
          className="sahay-confetti"
          style={
            {
              left: p.left,
              background: p.colour,
              '--sahay-fall': `${p.fall}s`,
              '--sahay-delay': `${p.delay}s`,
            } as CSSProperties
          }
        />
      ))}
      <div className="absolute inset-x-0 top-[34%] flex items-end justify-center gap-3">
        <StarFilled size={72} className="sahay-star-pop" />
        <StarFilled size={110} className="sahay-star-pop [animation-delay:150ms]" />
        <StarFilled size={72} className="sahay-star-pop [animation-delay:300ms]" />
      </div>
    </div>
  )
}

export default Celebrate
