/**
 * Where a phone element is, in the overlay's 390x844 frame px.
 *
 * Why re-measure: screens mount after navigation and the frame may rescale, so the box is read
 * two animation frames after the target or screen changes and then every 400 ms while shown.
 */
import { createContext, useContext, useLayoutEffect, useState, type RefObject } from 'react'
import { FRAME_SELECTOR, elementBox } from '../phone/readScreen'
import { usePhoneStore } from '../store'

export type Box = [number, number, number, number]

/** The overlay's root element (inside the phone frame); set by SessionOverlay. */
export const OverlayRootContext = createContext<RefObject<HTMLDivElement | null> | null>(null)

function same(a: Box | null, b: Box | null): boolean {
  if (a === b) return true
  if (!a || !b) return false
  return a[0] === b[0] && a[1] === b[1] && a[2] === b[2] && a[3] === b[3]
}

export function useElementBox(sid: string | null | undefined): Box | null {
  const root = useContext(OverlayRootContext)
  const screen = usePhoneStore((s) => s.screen)
  const [box, setBox] = useState<Box | null>(null)

  useLayoutEffect(() => {
    if (!sid) {
      setBox(null)
      return
    }
    let alive = true
    const measure = () => {
      if (!alive) return
      const frame = root?.current?.closest<HTMLElement>(FRAME_SELECTOR) ?? null
      const b = elementBox(sid, frame)
      setBox((prev) => (same(prev, b) ? prev : b))
    }
    let raf2 = 0
    const raf1 = requestAnimationFrame(() => {
      raf2 = requestAnimationFrame(measure)
    })
    const timer = window.setInterval(measure, 400)
    return () => {
      alive = false
      cancelAnimationFrame(raf1)
      cancelAnimationFrame(raf2)
      window.clearInterval(timer)
    }
  }, [sid, screen, root])

  return box
}
