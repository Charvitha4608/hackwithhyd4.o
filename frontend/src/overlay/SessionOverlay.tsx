/**
 * Everything Sahay draws INSIDE the phone frame (pass as <PhoneShell overlay={<SessionOverlay/>}>).
 * The layer ignores pointer events; only overlay buttons opt back in. Stacking (low -> high):
 * spotlight/pulse, finger, chips, subtitles, blind, celebrate, ask family, confirm/tiles, STOP.
 */
import { useRef } from 'react'
import { useSahay } from '../session/hooks'
import { AskFamily } from './AskFamily'
import { BlindEyes } from './BlindEyes'
import { Celebrate } from './Celebrate'
import { ConfirmIntent } from './ConfirmIntent'
import { Finger } from './Finger'
import { PhoneChips } from './PhoneChips'
import { PictureTiles } from './PictureTiles'
import { PulseRing } from './PulseRing'
import { Spotlight } from './Spotlight'
import { StopScreen } from './StopScreen'
import { Subtitles } from './Subtitles'
import { OverlayRootContext, useElementBox } from './useElementBox'
import './overlay.css'

function Pointer() {
  const visual = useSahay((s) => s.visual)
  const box = useElementBox(visual.kind === 'none' ? null : visual.target)
  if (visual.kind === 'none' || !box) return null
  if (visual.kind === 'pulse') return <PulseRing box={box} animKey={visual.key} />
  return (
    <>
      <Spotlight box={box} action={visual.action} light={visual.light} animKey={visual.key} />
      {visual.finger ? <Finger box={box} animKey={visual.key} /> : null}
    </>
  )
}

export function SessionOverlay() {
  const root = useRef<HTMLDivElement>(null)
  const blind = useSahay((s) => s.blind)
  const celebrate = useSahay((s) => s.celebrate)
  return (
    <OverlayRootContext.Provider value={root}>
      <div ref={root} className="pointer-events-none absolute inset-0" data-sahay-overlay="">
        <Pointer />
        <PhoneChips />
        {blind ? <BlindEyes /> : null}
        {celebrate ? <Celebrate /> : null}
        <AskFamily />
        <PictureTiles />
        <ConfirmIntent />
        <StopScreen />
        <Subtitles />
      </div>
    </OverlayRootContext.Provider>
  )
}

export default SessionOverlay
