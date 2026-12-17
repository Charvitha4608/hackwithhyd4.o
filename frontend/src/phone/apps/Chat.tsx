/**
 * Chat (her "pachha app"): chat.list and chat.thread. Optional in the demo; kept simple.
 * Family chats show only pictures (a photo, a heart): no words on the phone.
 */
import { ChatBubbleIcon, HeartIcon, PhotoIcon, VideoCameraIcon } from '../../icons'
import { usePhoneStore } from '../../store'
import { CONTACT_IDS } from '../catalogue'
import { PersonPhoto, ScreenRoot, Tap } from '../Tap'

export function ChatList() {
  return (
    <ScreenRoot id="chat.list" className="bg-emerald-50">
      <div className="flex items-center justify-center py-4 text-emerald-500">
        <ChatBubbleIcon size={40} />
      </div>
      <div className="flex flex-col gap-2 px-4">
        {CONTACT_IDS.map((c) => (
          <Tap
            key={c}
            sid={`chat.item.${c}`}
            role="list_item"
            label={c}
            icon="chat_bubble"
            className="flex h-[88px] w-full items-center gap-4 rounded-3xl bg-white px-4 shadow-sm"
          >
            <PersonPhoto id={c} size={64} />
            <span className="flex-1" />
            <ChatBubbleIcon size={30} className="text-emerald-400" />
          </Tap>
        ))}
      </div>
    </ScreenRoot>
  )
}

export function ChatThread() {
  const contact = usePhoneStore((s) => s.params.contact_id ?? null)
  return (
    <ScreenRoot id="chat.thread" className="bg-emerald-50">
      <div className="flex h-[88px] items-center justify-between bg-emerald-600 px-4">
        <PersonPhoto id={contact} size={60} className="ring-2 ring-white" />
        <Tap
          sid="chat.thread.btn.video"
          label="video call"
          icon="video_camera"
          colour="green"
          className="flex h-[72px] w-[72px] items-center justify-center rounded-full bg-white text-emerald-700 shadow"
        >
          <VideoCameraIcon size={40} />
        </Tap>
      </div>
      <div className="flex flex-col gap-4 p-4" aria-hidden="true">
        <div className="flex w-[180px] items-center justify-center rounded-3xl rounded-tl-md bg-white p-4 text-emerald-600 shadow-sm">
          <PhotoIcon size={96} strokeWidth={1.5} />
        </div>
        <div className="ml-auto flex items-center justify-center rounded-3xl rounded-tr-md bg-emerald-200 p-4 text-rose-500 shadow-sm">
          <HeartIcon size={48} />
        </div>
      </div>
    </ScreenRoot>
  )
}
