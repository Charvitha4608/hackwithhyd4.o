/** Gentle pulse around the target for an offer of help (no dimming, no finger: just "here"). */
import type { Box } from './useElementBox'

export function PulseRing({ box, animKey }: { box: Box; animKey: number }) {
  const [x1, y1, x2, y2] = box
  const size = Math.max(x2 - x1, y2 - y1) + 16
  const style = { left: (x1 + x2) / 2 - size / 2, top: (y1 + y2) / 2 - size / 2, width: size, height: size }
  return (
    <div key={animKey} aria-hidden="true">
      <div className="sahay-pulse" style={style} />
      <div className="sahay-pulse sahay-pulse-delay" style={style} />
    </div>
  )
}

export default PulseRing
