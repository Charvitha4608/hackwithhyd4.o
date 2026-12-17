/**
 * Record your voice (feature A): the grandchild records the lines Amma hears.
 *
 * Why record in the browser but save by download: production has no writable disk (Render wipes
 * it) and the clip must be a consented, human-checked file. So the page records with MediaRecorder
 * (WebM/Opus where supported), lets you play it back locally, and downloads it. Committing it to
 * frontend/public/clips/ and mapping it in data/clip_map.json is a human step.
 */
import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import type { ClipSlot } from '../contracts'
import { Icon } from './icons'
import { useAudioPlayer } from './useAudioPlayer'
import { ApiView, BUTTON_PRIMARY, BUTTON_SECONDARY, Badge, Card, EmptyState, useApiData } from './shared'

interface Recording {
  url: string
  blob: Blob
  mime: string
}

/** Pick a recording format the browser supports, WebM first (what Sarvam and Chrome use). */
export function pickMimeType(): string | undefined {
  if (typeof MediaRecorder === 'undefined') return undefined
  const options = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/ogg;codecs=opus']
  return options.find((m) => MediaRecorder.isTypeSupported(m))
}

/** File extension for a recorded mime type. */
export function extensionFor(mime: string): string {
  if (mime.includes('webm')) return 'webm'
  if (mime.includes('mp4') || mime.includes('aac')) return 'm4a'
  if (mime.includes('ogg')) return 'ogg'
  return 'webm'
}

/**
 * Download name: the slot's clip_file, but with the extension of what was actually recorded,
 * so a WebM recording is never mislabelled as .m4a.
 */
export function downloadName(clipFile: string, mime: string): string {
  const base = clipFile.split('/').pop() ?? clipFile
  const stem = base.includes('.') ? base.slice(0, base.lastIndexOf('.')) : base
  return `${stem}.${extensionFor(mime)}`
}

export interface RecordVoiceProps {
  /** who hears the clips, e.g. "Amma" */
  elderName?: string
  /** whose recorded voice it is, e.g. "Arjun" (her grandson) */
  voiceName?: string
}

export function RecordVoice({ elderName = 'Amma', voiceName = 'Arjun' }: RecordVoiceProps) {
  const state = useApiData(() => api.clipSlots(), [])
  const supported = typeof window !== 'undefined' && typeof MediaRecorder !== 'undefined' && !!navigator.mediaDevices
  return (
    <div className="flex flex-col gap-6">
      <Card title={`Record your voice for ${elderName}`} icon="mic">
        <p className="text-lg text-slate-700">
          {elderName} responds best to a familiar voice. Record each line below in your own words, play it back, then save it.
        </p>
        <div className="mt-4 flex flex-wrap gap-3 text-base">
          <Badge tone="violet">
            <Icon name="user" size={18} /> {voiceName}'s voice = a recorded clip plays
          </Badge>
          <Badge tone="sky">
            <Icon name="speech" size={18} /> Sahay's voice = the pre-rendered line plays
          </Badge>
        </div>
        <p className="mt-4 rounded-xl bg-amber-50 p-4 text-base text-amber-950 ring-1 ring-amber-300">
          Human step: put the saved file in <code className="font-mono">frontend/public/clips/</code> and map the line in{' '}
          <code className="font-mono">data/clip_map.json</code>. Real recordings only, with consent; never voice cloning.
        </p>
        {!supported ? (
          <p role="alert" className="mt-4 text-lg text-amber-900">
            This browser cannot record audio here (it needs microphone access over https or localhost).
          </p>
        ) : null}
      </Card>
      <ApiView state={state} loadingLabel="Loading the lines to record…">
        {(d) =>
          d.slots.length === 0 ? (
            <EmptyState title="No lines to record">No voice line has a clip slot yet (voice_lines.csv, clip_file column).</EmptyState>
          ) : (
            <ul className="flex flex-col gap-4">
              {d.slots.map((slot) => (
                <ClipSlotRow key={slot.line_id} slot={slot} canRecord={supported} elderName={elderName} voiceName={voiceName} />
              ))}
            </ul>
          )
        }
      </ApiView>
    </div>
  )
}

function ClipSlotRow({
  slot,
  canRecord,
  elderName,
  voiceName,
}: {
  slot: ClipSlot
  canRecord: boolean
  elderName: string
  voiceName: string
}) {
  const [recording, setRecording] = useState<Recording | null>(null)
  const [isRecording, setIsRecording] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const recorder = useRef<MediaRecorder | null>(null)
  const stream = useRef<MediaStream | null>(null)
  const player = useAudioPlayer()

  // Release the microphone and the object URL when the row goes away.
  useEffect(
    () => () => {
      stream.current?.getTracks().forEach((t) => t.stop())
      if (recorder.current && recorder.current.state !== 'inactive') recorder.current.stop()
    },
    [],
  )
  useEffect(() => () => {
    if (recording) URL.revokeObjectURL(recording.url)
  }, [recording])

  async function start() {
    setError(null)
    try {
      const media = await navigator.mediaDevices.getUserMedia({ audio: true })
      stream.current = media
      const mime = pickMimeType()
      const rec = mime ? new MediaRecorder(media, { mimeType: mime }) : new MediaRecorder(media)
      const chunks: Blob[] = []
      rec.ondataavailable = (e) => {
        if (e.data.size > 0) chunks.push(e.data)
      }
      rec.onstop = () => {
        media.getTracks().forEach((t) => t.stop())
        stream.current = null
        const type = rec.mimeType || mime || 'audio/webm'
        const blob = new Blob(chunks, { type })
        setRecording({ blob, mime: type, url: URL.createObjectURL(blob) })
        setIsRecording(false)
      }
      recorder.current = rec
      rec.start()
      setIsRecording(true)
    } catch (err) {
      setError(err instanceof Error ? `Microphone: ${err.message}` : 'Microphone not available')
      setIsRecording(false)
    }
  }

  function stop() {
    if (recorder.current && recorder.current.state !== 'inactive') recorder.current.stop()
  }

  function save() {
    if (!recording) return
    const a = document.createElement('a')
    a.href = recording.url
    a.download = downloadName(slot.clip_file, recording.mime)
    document.body.appendChild(a)
    a.click()
    a.remove()
  }

  const playingExisting = player.playingKey === `existing:${slot.line_id}`
  const playingMine = player.playingKey === `mine:${slot.line_id}`

  return (
    <li className="flex flex-col gap-4 rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-2xl font-semibold text-slate-900">{slot.subtitle_en ?? slot.line_id}</p>
          <p className="font-mono text-sm text-slate-500">
            {slot.line_id} → {slot.clip_file}
          </p>
        </div>
        {slot.has_clip ? (
          <Badge tone="violet" title={`A recorded clip is mapped: ${elderName} hears ${voiceName}'s voice`}>
            <Icon name="check" size={16} /> {voiceName}'s voice
          </Badge>
        ) : (
          <Badge tone="sky" title={`No clip yet: ${elderName} hears Sahay's pre-rendered voice`}>
            Sahay's voice
          </Badge>
        )}
      </div>
      <div className="flex flex-wrap items-center gap-3">
        {isRecording ? (
          <button type="button" className={`${BUTTON_PRIMARY} animate-pulse`} onClick={stop} aria-label={`Stop recording: ${slot.subtitle_en ?? slot.line_id}`}>
            <Icon name="pause" /> Stop recording
          </button>
        ) : (
          <button
            type="button"
            className={BUTTON_PRIMARY}
            onClick={start}
            disabled={!canRecord}
            aria-label={`${recording ? 'Record again' : 'Record'}: ${slot.subtitle_en ?? slot.line_id}`}
          >
            <Icon name="mic" /> {recording ? 'Record again' : 'Record'}
          </button>
        )}
        {recording ? (
          <>
            <button
              type="button"
              className={BUTTON_SECONDARY}
              onClick={() => (playingMine ? player.stop() : player.play(`mine:${slot.line_id}`, recording.url))}
              aria-label={playingMine ? 'Stop playback' : 'Play back my recording'}
            >
              <Icon name={playingMine ? 'pause' : 'play'} /> {playingMine ? 'Stop' : 'Play back'}
            </button>
            <button type="button" className={BUTTON_SECONDARY} onClick={save} aria-label={`Save recording as ${downloadName(slot.clip_file, recording.mime)}`}>
              <Icon name="download" /> Save {downloadName(slot.clip_file, recording.mime)}
            </button>
          </>
        ) : null}
        {slot.has_clip && slot.clip_url ? (
          <button
            type="button"
            className={BUTTON_SECONDARY}
            onClick={() => (playingExisting ? player.stop() : player.play(`existing:${slot.line_id}`, slot.clip_url as string))}
            aria-label={playingExisting ? 'Stop playback' : `Play the clip ${elderName} hears now`}
          >
            <Icon name={playingExisting ? 'pause' : 'play'} /> {playingExisting ? 'Stop' : 'Current clip'}
          </button>
        ) : null}
      </div>
      {error || player.error ? (
        <p role="alert" className="text-base text-amber-900">
          {error ?? player.error}
        </p>
      ) : null}
    </li>
  )
}

export default RecordVoice
