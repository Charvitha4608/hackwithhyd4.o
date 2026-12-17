/**
 * One-at-a-time audio playback for dashboard pages (Promises, Record voice).
 *
 * Why a hook: two clips must never overlap on stage, and audio must stop when the tab unmounts.
 * Playback failures (missing mp3, autoplay block) are reported, never thrown.
 */
import { useCallback, useEffect, useRef, useState } from 'react'

export interface AudioPlayer {
  /** key of the item currently playing, or null */
  playingKey: string | null
  /** last playback error message, or null */
  error: string | null
  play: (key: string, url: string) => void
  stop: () => void
}

export function useAudioPlayer(): AudioPlayer {
  const audio = useRef<HTMLAudioElement | null>(null)
  const [playingKey, setPlayingKey] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  const stop = useCallback(() => {
    if (audio.current) {
      audio.current.pause()
      audio.current.onended = null
      audio.current.onerror = null
      audio.current = null
    }
    setPlayingKey(null)
  }, [])

  const play = useCallback(
    (key: string, url: string) => {
      stop()
      setError(null)
      const el = new Audio(url)
      audio.current = el
      el.onended = () => {
        if (audio.current === el) setPlayingKey(null)
      }
      el.onerror = () => {
        if (audio.current === el) {
          setPlayingKey(null)
          setError(`Could not play ${url}`)
        }
      }
      setPlayingKey(key)
      el.play().catch((err: unknown) => {
        if (audio.current === el) {
          setPlayingKey(null)
          setError(err instanceof Error ? err.message : `Could not play ${url}`)
        }
      })
    },
    [stop],
  )

  useEffect(() => stop, [stop])
  return { playingKey, error, play, stop }
}
