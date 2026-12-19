/**
 * call.video.ringing and call.voice.ringing.
 *
 * The red round "end" button is the only red on the phone (red is reserved for ending a call and
 * for Sahay's STOP). It sits bottom centre so a rescue line can always say where it is.
 * `call.info.photo` carries the contact id as its label so the engine knows who is being called
 * (the wrong-person rule depends on it).
 */
import { HandsetDownIcon, HandsetIcon, MicIcon, MicOffIcon, VideoCameraIcon, VideoCameraOffIcon } from '../../icons'
import { usePhoneStore } from '../../store'
import { SmallName } from '../../i18n'
import { Digits, Info, PersonPhoto, ScreenRoot, Tap } from '../Tap'

function CallScreen({ video }: { video: boolean }) {
  const contact = usePhoneStore((s) => s.params.contact_id ?? null)
  const dialed = usePhoneStore((s) => s.params.dialed ?? '')
  const muted = usePhoneStore((s) => !!s.params.muted)
  const cameraOff = usePhoneStore((s) => !!s.params.camera_off)
  const elderId = usePhoneStore((s) => s.elderId)

  return (
    <ScreenRoot
      id={video ? 'call.video.ringing' : 'call.voice.ringing'}
      className={video ? 'bg-linear-to-b from-slate-800 to-teal-900' : 'bg-linear-to-b from-slate-700 to-slate-900'}
    >
      {/* call type badge: camera for video, handset for voice (decorative) */}
      <div className="flex justify-center pt-8 text-teal-200">
        {video ? <VideoCameraIcon size={40} /> : <HandsetIcon size={36} />}
      </div>

      <div className="relative mx-auto mt-12 flex h-[200px] w-[200px] items-center justify-center">
        <span className="sahay-ring absolute inset-0 rounded-full bg-teal-300" aria-hidden="true" />
        <span className="sahay-ring sahay-ring-delay absolute inset-0 rounded-full bg-teal-300" aria-hidden="true" />
        <Info sid="call.info.photo" role="photo" label={contact ?? 'unknown number'} className="relative rounded-full ring-4 ring-white/80">
          <PersonPhoto id={contact} size={180} />
        </Info>
      </div>
      {!contact && dialed && (
        <div className="mt-6 text-center">
          <Digits className="text-3xl tracking-widest text-white/90">{dialed}</Digits>
        </div>
      )}

      {/* her own camera preview on a video call (decorative) */}
      {video && elderId && !cameraOff && (
        <div className="absolute right-4 top-12 overflow-hidden rounded-2xl ring-2 ring-white/70">
          <img src={`/photos/${elderId}.svg`} alt="" className="block h-[128px] w-[96px] object-cover" draggable={false} />
        </div>
      )}

      <div className="absolute inset-x-0 bottom-[72px] flex items-center justify-center gap-10">
        <Tap
          sid="call.btn.mute"
          label={muted ? 'unmute' : 'mute'}
          icon="mic"
          colour={muted ? 'white' : 'grey'}
          className={`relative flex h-[72px] w-[72px] items-center justify-center rounded-full ${muted ? 'bg-white text-slate-800' : 'bg-white/20 text-white'}`}
        >
          {muted ? <MicOffIcon size={34} /> : <MicIcon size={34} />}
          <SmallName k="call.mute" tone="light" size="sm" />
        </Tap>
        <Tap
          sid="call.btn.end"
          label="end call"
          icon="handset_down"
          colour="red"
          className="relative flex h-[88px] w-[88px] items-center justify-center rounded-full bg-red-600 text-white shadow-lg"
        >
          <HandsetDownIcon size={48} />
          <SmallName k="call.end" tone="light" />
        </Tap>
        <Tap
          sid="call.btn.camera"
          label={cameraOff ? 'camera on' : 'camera off'}
          icon="video_camera"
          colour={cameraOff ? 'white' : 'grey'}
          className={`relative flex h-[72px] w-[72px] items-center justify-center rounded-full ${cameraOff ? 'bg-white text-slate-800' : 'bg-white/20 text-white'}`}
        >
          {cameraOff ? <VideoCameraOffIcon size={34} /> : <VideoCameraIcon size={34} />}
          <SmallName k="call.camera" tone="light" size="sm" />
        </Tap>
      </div>
    </ScreenRoot>
  )
}

export function VideoRinging() {
  return <CallScreen video />
}

export function VoiceRinging() {
  return <CallScreen video={false} />
}
