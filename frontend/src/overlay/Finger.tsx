/**
 * Animated hand that slides to the target centre and taps gently (CSS animation only).
 * It never taps anything: pointer events pass straight through it (invariant 5).
 */
import { PointingHand } from './icons'
import type { Box } from './useElementBox'

const SIZE = 76
/** fingertip position inside the 24x24 PointingHand drawing */
const TIP_X = (8 / 24) * SIZE
const TIP_Y = (1.5 / 24) * SIZE

export function Finger({ box, animKey }: { box: Box; animKey: number }) {
  const [x1, y1, x2, y2] = box
  const cx = (x1 + x2) / 2
  const cy = (y1 + y2) / 2
  // Keep the hand inside the 390-wide frame when the target is at the right edge.
  const left = Math.min(390 - SIZE, cx - TIP_X)
  const top = cy - TIP_Y
  return (
    <div key={animKey} className="sahay-finger" style={{ left, top, width: SIZE, height: SIZE }} aria-hidden="true">
      <div>
        <PointingHand size={SIZE} />
      </div>
    </div>
  )
}

export default Finger
