/**
 * The simulated Android phone: a 390x844 CSS-px frame (status bar, current screen, system bar).
 *
 * Scaling: the frame is scaled with a CSS transform to fit its container, but everything inside
 * it is laid out in unscaled frame px. readScreen() divides by the scale, so every bbox the
 * backend sees is in the 390x844 space (CONTRACTS section 3) whatever the window size.
 *
 * `overlay` is rendered inside the frame, above the screen and outside [data-screen]: Sahay's
 * spotlight, finger and STOP screen live there and are never part of readScreen(). The overlay
 * layer ignores pointer events; overlay controls opt back in with `pointer-events: auto`.
 */
import { useId, useLayoutEffect, useRef, useState, type ReactNode } from 'react'
import { PHONE_HEIGHT, PHONE_WIDTH } from '../config'
import { BatteryIcon, CircleIcon, NavBackIcon, PlayMoneyIcon, SignalIcon, SquareIcon, WifiIcon } from '../icons'
import { SmallName } from '../i18n'
import { PhoneStoreProvider, usePhoneStore, type PhoneStoreApi } from '../store'
import { isPhoneScreen } from './catalogue'
import { SCREEN_COMPONENTS } from './screens'
import { NAV_BAR_PX, NAV_BTN_H_PX, NAV_BTN_W_PX, STATUS_BAR_PX, fitScale } from './sizes'
import { Digits, Tap } from './Tap'
import './phone.css'

// Re-exported for the overlay (the sizes live in ./sizes so the self-check can assert them).
export { NAV_BAR_PX, STATUS_BAR_PX }
/** Bezel around the frame (outside the 390x844 coordinate space). */
const BEZEL_PX = 14
const OUTER_W = PHONE_WIDTH + 2 * BEZEL_PX
const OUTER_H = PHONE_HEIGHT + 2 * BEZEL_PX

/** Screens with a dark background get a light status bar and system bar. */
function isDark(screen: string): boolean {
  return screen.startsWith('call.') || screen === 'bank.pin'
}

function StatusBar() {
  const time = usePhoneStore((s) => s.statusTime)
  const screen = usePhoneStore((s) => s.screen)
  const dark = isDark(screen)
  return (
    <div
      className={`pointer-events-none absolute inset-x-0 top-0 z-10 flex items-center justify-between px-6 text-sm font-medium ${
        dark ? 'text-white/90' : 'text-slate-700'
      }`}
      style={{ height: STATUS_BAR_PX }}
      aria-hidden="true"
    >
      <Digits>{time}</Digits>
      <span className="flex items-center gap-1.5">
        <SignalIcon size={15} />
        <WifiIcon size={15} />
        <BatteryIcon size={20} />
      </span>
    </div>
  )
}

/**
 * Android system bar: back (bottom LEFT), home (centre), recents (right). Each NAV_BTN_W_PX x
 * NAV_BTN_H_PX (88x72): nav.btn.back is a rescue target, so it meets the 72 px main-target floor.
 */
function NavBar() {
  const screen = usePhoneStore((s) => s.screen)
  const dark = isDark(screen)
  const btn = `flex items-center justify-center rounded-full ${dark ? 'text-white/80' : 'text-slate-600'}`
  const size = { height: NAV_BTN_H_PX, width: NAV_BTN_W_PX }
  return (
    <div
      data-phone-nav=""
      className={`absolute inset-x-0 bottom-0 flex items-center justify-between px-8 ${
        dark ? 'bg-slate-950' : 'bg-slate-100'
      }`}
      style={{ height: NAV_BAR_PX }}
    >
      <Tap sid="nav.btn.back" label="back" icon="back_arrow" colour="grey" className={btn} style={size}>
        <NavBackIcon size={26} />
      </Tap>
      <Tap sid="nav.btn.home" label="home" icon="circle" colour="grey" className={btn} style={size}>
        <CircleIcon size={28} />
      </Tap>
      <Tap sid="nav.btn.recents" label="recent apps" icon="square" colour="grey" className={btn} style={size}>
        <SquareIcon size={24} />
      </Tap>
    </div>
  )
}

/**
 * Practice mode marker: a tinted background and a diagonal pattern of play-money notes.
 * The pictogram is the sign; a small "Practice money" name in her language sits in one corner,
 * because the pattern alone can look like a glitch.
 */
function PracticeWatermark() {
  const patternId = `sahay-play-money-${useId().replace(/[^a-zA-Z0-9_-]/g, '')}`
  return (
    <div className="pointer-events-none absolute inset-0 z-[5]" aria-hidden="true" data-practice-watermark="">
      <div className="absolute inset-0 bg-amber-200/40 mix-blend-multiply" />
      <svg className="absolute inset-0" width="100%" height="100%">
        <defs>
          <pattern id={patternId} width="132" height="96" patternUnits="userSpaceOnUse" patternTransform="rotate(-30)">
            <g transform="translate(14 18)" fill="none" stroke="#b45309" strokeWidth="2" opacity="0.15">
              <rect x="0" y="0" width="68" height="40" rx="6" />
              <circle cx="34" cy="20" r="10" />
              <path d="M8 8h8M52 32h8" />
              <circle cx="86" cy="40" r="14" fill="#f59e0b" fillOpacity="0.25" />
              <circle cx="86" cy="40" r="7" />
            </g>
          </pattern>
        </defs>
        <rect width="100%" height="100%" fill={`url(#${patternId})`} />
      </svg>
      <div className="absolute inset-0 flex items-center justify-center text-amber-700/10">
        <PlayMoneyIcon size={340} className="-rotate-30" strokeWidth={1.4} />
      </div>
      <span className="absolute left-4 top-9 rounded-full bg-amber-100/90 px-3 py-1 ring-1 ring-amber-300">
        <SmallName k="practice.badge" place="inline" size="sm" className="text-amber-800" />
      </span>
    </div>
  )
}

function CurrentScreen() {
  const screen = usePhoneStore((s) => s.screen)
  const Screen = isPhoneScreen(screen) ? SCREEN_COMPONENTS[screen] : SCREEN_COMPONENTS['home.main']
  // key = screen id: each screen mounts fresh (the PIN pad's local state can never carry over).
  return <Screen key={screen} />
}

export interface PhoneShellProps {
  /** Sahay's overlay, drawn inside the frame in unscaled frame px (outside readScreen()). */
  overlay?: ReactNode
  /**
   * Fixed scale; omit to fit the container. The #/phone page passes PHONE_PAGE_SCALE (1): a
   * scaled-down phone would shrink the 72 / 48 px targets below the UX floors on screen.
   */
  scale?: number
  /** Upper bound when fitting (default 1: never larger than real size). */
  maxScale?: number
  /** Lower bound when fitting (default 0.3). The grandparent page passes ~0.7 so targets stay big. */
  minScale?: number
  /** Another phone instance (split screen); defaults to the global phone store. */
  store?: PhoneStoreApi
  className?: string
}

/** Fit OUTER_W x OUTER_H into the container (or the rest of the viewport if it has no height). */
function useFitScale(fixed: number | undefined, maxScale: number, minScale: number) {
  const box = useRef<HTMLDivElement>(null)
  const [scale, setScale] = useState(fixed ?? 1)

  useLayoutEffect(() => {
    if (fixed !== undefined) {
      setScale(fixed)
      return
    }
    const el = box.current
    if (!el) return
    const measure = () => {
      const r = el.getBoundingClientRect()
      const availW = r.width
      const availH = r.height >= 120 ? r.height : window.innerHeight - Math.max(0, r.top) - 16
      setScale(fitScale(availW, availH, OUTER_W, OUTER_H, maxScale, minScale))
    }
    measure()
    const ro = new ResizeObserver(measure)
    ro.observe(el)
    window.addEventListener('resize', measure)
    return () => {
      ro.disconnect()
      window.removeEventListener('resize', measure)
    }
  }, [fixed, maxScale, minScale])

  return { box, scale }
}

function Frame({ overlay, scale }: { overlay?: ReactNode; scale: number }) {
  const practice = usePhoneStore((s) => s.practice)
  const blur = usePhoneStore((s) => s.blurText)
  const screen = usePhoneStore((s) => s.screen)
  return (
    <div style={{ width: OUTER_W * scale, height: OUTER_H * scale }} className="mx-auto">
      <div
        className={`rounded-[60px] shadow-2xl ${practice ? 'bg-amber-600' : 'bg-slate-900'}`}
        style={{ width: OUTER_W, height: OUTER_H, padding: BEZEL_PX, transform: `scale(${scale})`, transformOrigin: 'top left' }}
      >
        <div
          data-phone-frame=""
          data-blur-text={blur ? 'true' : 'false'}
          data-practice={practice ? 'true' : 'false'}
          data-current-screen={screen}
          className="relative overflow-hidden rounded-[46px] bg-white select-none"
          style={{ width: PHONE_WIDTH, height: PHONE_HEIGHT }}
        >
          <div className="absolute inset-x-0 top-0 overflow-hidden" style={{ height: PHONE_HEIGHT - NAV_BAR_PX }}>
            <CurrentScreen />
            {practice && <PracticeWatermark />}
            <StatusBar />
          </div>
          <NavBar />
          {overlay !== undefined && (
            <div className="pointer-events-none absolute inset-0 z-20" data-phone-overlay="">
              {overlay}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

export function PhoneShell({ overlay, scale, maxScale = 1, minScale = 0.3, store, className = '' }: PhoneShellProps) {
  const fit = useFitScale(scale, maxScale, minScale)
  const inner = (
    <div ref={fit.box} className={`h-full w-full ${className}`}>
      <Frame overlay={overlay} scale={fit.scale} />
    </div>
  )
  return store ? <PhoneStoreProvider store={store}>{inner}</PhoneStoreProvider> : inner
}

export default PhoneShell
