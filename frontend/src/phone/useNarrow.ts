/**
 * `useNarrow()`: true when the window is too narrow to put the 390 px phone beside anything.
 *
 * Judges open the link on their own phones, where the fixed 390 px frame used to overflow the
 * viewport and cut Sahay's dock off the right edge. On a narrow window the pages let the frame
 * fit the width instead and lay the dock out as a row underneath.
 */
import { useEffect, useState } from 'react'

/** Below this the phone can no longer sit beside the dock (390 frame + dock + padding). */
export const NARROW_PX = 640

const query = `(max-width: ${NARROW_PX - 1}px)`

function match(): boolean {
  return typeof window !== 'undefined' && typeof window.matchMedia === 'function' && window.matchMedia(query).matches
}

export function useNarrow(): boolean {
  const [narrow, setNarrow] = useState(match)
  useEffect(() => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return
    const mq = window.matchMedia(query)
    const onChange = () => setNarrow(mq.matches)
    onChange()
    mq.addEventListener('change', onChange)
    return () => mq.removeEventListener('change', onChange)
  }, [])
  return narrow
}
