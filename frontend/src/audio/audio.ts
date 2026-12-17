/**
 * Sahay's audio out: one shared <audio> element, an unlock on the first user tap, a filler
 * chime made with WebAudio, and cancellable sleeps.
 *
 * Why one element: two lines must never overlap, and browsers only allow playback after a user
 * gesture. The face picker's tap calls unlockAudio(), which resumes the AudioContext and plays a
 * silent clip on the same element every later line uses (CONTRACTS section 13, AGENTS UX rules).
 * URLs always come from the backend (audio_url / clip_url); nothing here builds a path.
 */

export type PlayResult = 'ended' | 'error' | 'aborted'

let ctx: AudioContext | null = null
let media: HTMLAudioElement | null = null
let unlocked = false
let current: { finish: (r: PlayResult) => void } | null = null
let silentUrl: string | null = null

type AudioContextCtor = typeof AudioContext

function audioContext(): AudioContext | null {
  if (ctx) return ctx
  if (typeof window === 'undefined') return null
  const Ctor = (window.AudioContext ?? (window as unknown as { webkitAudioContext?: AudioContextCtor }).webkitAudioContext) as
    | AudioContextCtor
    | undefined
  if (!Ctor) return null
  try {
    ctx = new Ctor()
  } catch {
    ctx = null
  }
  return ctx
}

function mediaElement(): HTMLAudioElement {
  if (!media) {
    media = new Audio()
    media.preload = 'auto'
  }
  return media
}

/** A 50 ms silent WAV as a blob URL (no file in public/, no network). */
function silentWav(): string {
  if (silentUrl) return silentUrl
  const rate = 8000
  const samples = rate / 20
  const buf = new ArrayBuffer(44 + samples)
  const v = new DataView(buf)
  const str = (o: number, s: string) => [...s].forEach((c, i) => v.setUint8(o + i, c.charCodeAt(0)))
  str(0, 'RIFF')
  v.setUint32(4, 36 + samples, true)
  str(8, 'WAVE')
  str(12, 'fmt ')
  v.setUint32(16, 16, true)
  v.setUint16(20, 1, true) // PCM
  v.setUint16(22, 1, true) // mono
  v.setUint32(24, rate, true)
  v.setUint32(28, rate, true)
  v.setUint16(32, 1, true)
  v.setUint16(34, 8, true)
  str(36, 'data')
  v.setUint32(40, samples, true)
  for (let i = 0; i < samples; i++) v.setUint8(44 + i, 128) // 8-bit silence
  silentUrl = URL.createObjectURL(new Blob([buf], { type: 'audio/wav' }))
  return silentUrl
}

export function isAudioUnlocked(): boolean {
  return unlocked
}

/**
 * Call from a user gesture (the face picker tap). Resumes WebAudio and plays a silent clip on the
 * shared element so later lines may start without a gesture. Never throws.
 */
export async function unlockAudio(): Promise<void> {
  // Start both synchronously, inside the gesture: some browsers drop the user activation after
  // the first await.
  const a = mediaElement()
  let played: Promise<void> = Promise.resolve()
  try {
    a.src = silentWav()
    played = a.play().catch(() => undefined) // blocked: lines fall back to subtitles
  } catch {
    /* no media element support */
  }
  const c = audioContext()
  try {
    if (c) {
      const src = c.createBufferSource()
      src.buffer = c.createBuffer(1, 1, 22050)
      src.connect(c.destination)
      src.start(0)
      if (c.state !== 'running') await c.resume()
    }
  } catch {
    /* WebAudio is optional (it only makes the mic chime) */
  }
  await played
  unlocked = true
}

/** Stop whatever is playing (the pending play() resolves 'aborted'). */
export function stopAudio(): void {
  const c = current
  current = null
  c?.finish('aborted')
  if (media) media.pause()
}

/**
 * Play one URL to the end. Resolves 'ended', 'error' (missing file, autoplay blocked) or
 * 'aborted' (signal, or a newer play/stop). Never rejects.
 */
export function playUrl(url: string, signal?: AbortSignal): Promise<PlayResult> {
  stopAudio()
  return new Promise<PlayResult>((resolve) => {
    if (signal?.aborted) {
      resolve('aborted')
      return
    }
    const a = mediaElement()
    let done = false
    const onAbort = () => {
      a.pause()
      finish('aborted')
    }
    const finish = (r: PlayResult) => {
      if (done) return
      done = true
      a.onended = null
      a.onerror = null
      signal?.removeEventListener('abort', onAbort)
      if (current === me) current = null
      resolve(r)
    }
    const me = { finish }
    current = me
    signal?.addEventListener('abort', onAbort)
    a.onended = () => finish('ended')
    a.onerror = () => finish('error')
    a.src = url
    try {
      a.currentTime = 0
    } catch {
      /* not seekable yet */
    }
    a.play().catch(() => finish('error'))
  })
}

/** Wait `ms`; resolves true when the time passed, false if the signal aborted first. */
export function sleep(ms: number, signal?: AbortSignal): Promise<boolean> {
  return new Promise<boolean>((resolve) => {
    if (signal?.aborted) {
      resolve(false)
      return
    }
    const t = window.setTimeout(() => {
      signal?.removeEventListener('abort', onAbort)
      resolve(true)
    }, Math.max(0, ms))
    const onAbort = () => {
      window.clearTimeout(t)
      resolve(false)
    }
    signal?.addEventListener('abort', onAbort, { once: true })
  })
}

/**
 * The filler sound after a mic press: a soft rising two-tone chime, synthesised (no file), so it
 * starts within a few ms (AGENTS UX rule: a filler sound within 300 ms of every mic press).
 */
export function chime(kind: 'start' | 'stop' = 'start'): void {
  const c = audioContext()
  if (!c) return
  if (c.state !== 'running') void c.resume().catch(() => undefined)
  const tones = kind === 'start' ? [660, 880] : [880, 660]
  const t0 = c.currentTime + 0.01
  tones.forEach((freq, i) => {
    const osc = c.createOscillator()
    const gain = c.createGain()
    osc.type = 'sine'
    osc.frequency.value = freq
    const start = t0 + i * 0.13
    gain.gain.setValueAtTime(0.0001, start)
    gain.gain.exponentialRampToValueAtTime(0.12, start + 0.02)
    gain.gain.exponentialRampToValueAtTime(0.0001, start + 0.18)
    osc.connect(gain).connect(c.destination)
    osc.start(start)
    osc.stop(start + 0.2)
  })
}
