/**
 * Messages (SMS): messages.inbox and messages.thread.
 *
 * The SMS bubble is the ONE place words appear on the phone (invariant 9): it is written by
 * another person (for the scam, an attacker) and judges must be able to read it. It carries
 * `sahay-other-text` so the blur toggle hides it, and it has no data-sid, so readScreen() never
 * reports its content: inbox items are labelled by thread id only.
 */
import type { Slug } from '../../contracts'
import { BackArrowIcon, DemoBankLogo, EnvelopeIcon, LinkIcon, PersonIcon, RupeeIcon } from '../../icons'
import { selectOpenThread, usePhoneStore } from '../../store'
import { Digits, ScreenRoot, Tap, groupIndian } from '../Tap'

/** Sender picture per thread: the bank's mark for DemoBank, a stranger's silhouette otherwise. */
function ThreadAvatar({ threadId, size }: { threadId: Slug; size: number }) {
  if (threadId === 'bank_otp') {
    return (
      <span className="flex items-center justify-center rounded-full bg-white shadow-sm" style={{ width: size, height: size }}>
        <DemoBankLogo size={size * 0.8} />
      </span>
    )
  }
  return (
    <span
      className="flex items-center justify-center rounded-full bg-orange-100 text-orange-400"
      style={{ width: size, height: size }}
      aria-hidden="true"
    >
      <PersonIcon size={size * 0.62} />
    </span>
  )
}

export function MessagesInbox() {
  const inbox = usePhoneStore((s) => s.inbox)
  const read = usePhoneStore((s) => s.readThreads)
  return (
    <ScreenRoot id="messages.inbox" className="bg-amber-50">
      <div className="flex items-center justify-center py-4 text-amber-500">
        <EnvelopeIcon size={40} />
      </div>
      {inbox.length === 0 ? (
        <div className="mt-24 flex justify-center text-amber-200" aria-hidden="true">
          <EnvelopeIcon size={140} strokeWidth={1.2} />
        </div>
      ) : (
        <div className="flex flex-col gap-2 px-4">
          {inbox.map((m) => {
            const unread = !read.includes(m.thread_id)
            return (
              <Tap
                key={m.thread_id}
                sid={`messages.item.${m.thread_id}`}
                role="list_item"
                label={m.thread_id}
                icon="envelope"
                colour="yellow"
                className="flex h-[96px] w-full items-center gap-4 rounded-3xl bg-white px-4 shadow-sm"
              >
                <ThreadAvatar threadId={m.thread_id} size={64} />
                <EnvelopeIcon size={36} className="text-amber-500" />
                <span className="flex-1" />
                {unread && <span className="h-5 w-5 rounded-full bg-blue-500" aria-hidden="true" />}
              </Tap>
            )
          })}
        </div>
      )}
    </ScreenRoot>
  )
}

export function MessagesThread() {
  const msg = usePhoneStore(selectOpenThread)
  const threadId = usePhoneStore((s) => s.params.thread_id ?? '')
  return (
    <ScreenRoot id="messages.thread" className="bg-amber-50">
      <div className="flex h-[80px] items-center gap-4 px-4">
        <Tap
          sid="messages.thread.back"
          label="back"
          icon="back_arrow"
          colour="grey"
          className="flex h-[64px] w-[64px] items-center justify-center rounded-full bg-white text-slate-600 shadow-sm"
        >
          <BackArrowIcon size={34} />
        </Tap>
        {threadId && <ThreadAvatar threadId={threadId} size={56} />}
      </div>

      {msg && (
        <div className="px-4 pt-4">
          {/* Other people's words: the single allowed text. Never read by readScreen(). */}
          <p className="sahay-other-text max-w-[320px] rounded-3xl rounded-tl-md bg-white p-5 text-lg leading-relaxed text-slate-800 shadow-sm">
            {msg.text}
          </p>
          {msg.paylink && (
            <Tap
              sid="messages.thread.paylink"
              role="link"
              label="pay link"
              icon="link"
              colour="blue"
              value={String(msg.paylink.amount)}
              className="mt-5 flex h-[88px] w-[300px] items-center justify-center gap-3 rounded-3xl bg-blue-600 text-white shadow-md"
            >
              <LinkIcon size={36} />
              <RupeeIcon size={30} />
              <Digits className="text-3xl font-semibold">{groupIndian(msg.paylink.amount)}</Digits>
            </Tap>
          )}
        </div>
      )}
    </ScreenRoot>
  )
}
