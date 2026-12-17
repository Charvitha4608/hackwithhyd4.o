/**
 * Spotlight: dims everything except the target (a glowing rounded window over it).
 * Purely visual: pointer events pass through; the soft lock is the controller's tap guard.
 * Warn glows amber, point/correct glow sky blue (never red: red is STOP only).
 */
import type { CSSProperties } from 'react'
import type { Action } from '../contracts'
import type { Box } from './useElementBox'

const PAD = 8

export function Spotlight({ box, action, light, animKey }: { box: Box; action: Action | null; light: boolean; animKey: number }) {
  const [x1, y1, x2, y2] = box
  const style = {
    left: x1 - PAD,
    top: y1 - PAD,
    width: x2 - x1 + 2 * PAD,
    height: y2 - y1 + 2 * PAD,
    '--sahay-glow': action === 'warn' ? '#f59e0b' : '#38bdf8',
  } as CSSProperties
  return <div key={animKey} className="sahay-spotlight" data-light={light ? 'true' : 'false'} style={style} aria-hidden="true" />
}

export default Spotlight
