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

  get active(): boolean {
    return this.rec !== null
  }

  /**
   * Start recording. `onAutoStop` fires when the 25 s cap stops it (the caller then sends it).
   * Throws MicUnavailable when there is no mic or permission was denied.
   */
  async start(onAutoStop: () => void): Promise<void> {
    if (this.rec) return
    if (typeof navigator === 'undefined' || !navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      throw new MicUnavailable('no microphone API')
    }
    let stream: MediaStream
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    } catch (err) {
      throw new MicUnavailable(err instanceof Error ? err.message : 'microphone denied')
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
  }

  /** Stop and get the recording (null when nothing was captured). */
  async stop(): Promise<Blob | null> {
    const rec = this.rec
    const done = this.stopped
    if (!rec || !done) return null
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
