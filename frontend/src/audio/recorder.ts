/**
 * Voice in: record her request with MediaRecorder (WebM/Opus in Chromium) for POST /voice/intent.
 *
 * Why 25 s: Sarvam's synchronous STT takes at most 30 s, and browser WebM usually has no duration
 * header, so the backend can only cap by size. We stop well before (phase-1 voice request).
 * Audio stays in memory only; nothing is stored or uploaded anywhere else.
 */

export const MAX_RECORD_MS = 25_000

const MIME_CANDIDATES = ['audio/webm;codecs=opus', 'audio/webm', 'audio/ogg;codecs=opus', 'audio/mp4']

/** The first recording format this browser supports ('' = let the browser choose). */
export function pickRecorderMime(): string {
  if (typeof MediaRecorder === 'undefined') return ''
  for (const m of MIME_CANDIDATES) {
    try {
      if (MediaRecorder.isTypeSupported(m)) return m
    } catch {
      /* older browsers */
    }
  }
  return ''
}

export class MicUnavailable extends Error {}

/** One recording at a time. start() asks for the mic; stop() resolves with the audio. */
export class MicRecorder {
  private rec: MediaRecorder | null = null
  private stream: MediaStream | null = null
  private chunks: Blob[] = []
  private timer = 0
  private stopped: Promise<Blob | null> | null = null
  /**
   * One per start() / cancel() / stop(): a start whose microphone opens after it was cancelled
   * (a second press during the permission prompt, a reset) closes that stream at once instead of
   * recording unobserved.
   */
  private generation = 0

  get active(): boolean {
    return this.rec !== null
  }

  /**
   * Start recording. Resolves true once recording, false if it was cancelled (or stopped) while
   * the microphone was still opening. `onAutoStop` fires when the 25 s cap is reached (the caller
   * then sends it, or cancels). Throws MicUnavailable when there is no mic or permission was denied.
   */
  async start(onAutoStop: () => void): Promise<boolean> {
    // A recorder left over from an earlier start is never reused (its audio would be minutes long).
    if (this.rec) this.cancel()
    const gen = ++this.generation
    if (typeof navigator === 'undefined' || !navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      throw new MicUnavailable('no microphone API')
    }
    let stream: MediaStream
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    } catch (err) {
      if (gen !== this.generation) return false
      throw new MicUnavailable(err instanceof Error ? err.message : 'microphone denied')
    }
    if (gen !== this.generation) {
      stream.getTracks().forEach((t) => t.stop())
      return false
    }
    const mime = pickRecorderMime()
    let rec: MediaRecorder
    try {
      rec = mime ? new MediaRecorder(stream, { mimeType: mime }) : new MediaRecorder(stream)
    } catch (err) {
      stream.getTracks().forEach((t) => t.stop())
      throw new MicUnavailable(err instanceof Error ? err.message : 'recorder failed')
    }
    this.stream = stream
    this.rec = rec
    this.chunks = []
    this.stopped = new Promise<Blob | null>((resolve) => {
      rec.ondataavailable = (e) => {
        if (e.data && e.data.size > 0) this.chunks.push(e.data)
      }
      rec.onstop = () => {
        const type = rec.mimeType || mime || 'audio/webm'
        const blob = this.chunks.length ? new Blob(this.chunks, { type }) : null
        this.cleanup()
        resolve(blob)
      }
      rec.onerror = () => {
        this.cleanup()
        resolve(null)
      }
    })
    rec.start()
    this.timer = window.setTimeout(() => onAutoStop(), MAX_RECORD_MS)
    return true
  }

  /** Stop and get the recording (null when nothing was captured, or it had not started yet). */
  async stop(): Promise<Blob | null> {
    const rec = this.rec
    const done = this.stopped
    if (!rec || !done) {
      this.generation++ // a start still opening the microphone must not record afterwards
      return null
    }
    window.clearTimeout(this.timer)
    try {
      if (rec.state !== 'inactive') rec.stop()
    } catch {
      this.cleanup()
      return null
    }
    return done
  }

  /** Throw the recording away (Director reset, leaving the page). */
  cancel(): void {
    this.generation++
    window.clearTimeout(this.timer)
    const rec = this.rec
    if (rec) {
      rec.ondataavailable = null
      try {
        if (rec.state !== 'inactive') rec.stop()
      } catch {
        /* ignore */
      }
    }
    this.cleanup()
  }

  private cleanup(): void {
    window.clearTimeout(this.timer)
    this.stream?.getTracks().forEach((t) => t.stop())
    this.stream = null
    this.rec = null
  }
}
