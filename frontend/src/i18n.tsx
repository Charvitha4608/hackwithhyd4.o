/**
 * Small names under icons, in the elder's own language.
 *
 * Why: some elders read their own script, and every family member does. A short name under an
 * icon helps them without taking anything away from people who can't read, because the icon,
 * colour, position and the spoken line stay exactly as they were.
 *
 * Rules:
 * - Names are drawn from this one dictionary, keyed by the elder's language (ELDER_LANGUAGE),
 *   so adding Hindi or English for another elder needs no other code change.
 * - Every name has the `sahay-text` class, so the judges' "Blur all text" toggle still lets
 *   the team test the phone as someone who cannot read.
 * - Names are switched on per elder with the "Small names" toggle (phone store `smallNames`).
 * - The Telugu below is a DRAFT. Like data/voice_lines.csv, a native speaker approves every
 *   entry before the demo; change `status` to 'APPROVED' once they have.
 */
import { usePhoneStore } from './store'

export type Lang = 'te' | 'en'

/** Which language each elder reads. Add an elder here with their language. */
export const ELDER_LANGUAGE: Record<string, Lang> = {
  amma: 'te',
  nanna: 'te',
}

export function langFor(elderId: string | null | undefined): Lang {
  return (elderId && ELDER_LANGUAGE[elderId]) || 'te'
}

interface Entry {
  te: string
  en: string
  status: 'NEEDS_NATIVE_CHECK' | 'APPROVED'
}

const D = (te: string, en: string): Entry => ({ te, en, status: 'NEEDS_NATIVE_CHECK' })

export const NAMES = {
  // Sahay's dock
  'dock.mic': D('మాట్లాడండి', 'Speak'),
  'dock.mic.recording': D('వింటున్నాను', 'Listening'),
  'dock.repeat': D('మళ్ళీ చెప్పు', 'Say again'),
  'dock.slower': D('నెమ్మదిగా', 'Slowly'),
  'dock.show_me': D('చూపించు', 'Show me'),
  'dock.call_family': D('కాల్', 'Call'),
  'dock.take_me_back': D('మొదటికి', 'Start again'),
  // home screen
  'home.messages': D('సందేశాలు', 'Messages'),
  'home.bank': D('బ్యాంకు', 'Bank'),
  'home.phone': D('ఫోన్', 'Phone'),
  'home.chat': D('చాట్', 'Chat'),
  // DemoBank
  'bank.name': D('బ్యాంకు', 'Bank'),
  'bank.home': D('మొదటి పేజీ', 'First page'),
  'bank.send': D('డబ్బు పంపు', 'Send money'),
  'bank.safety': D('భద్రత', 'Safety'),
  'bank.new_payee': D('కొత్త వ్యక్తి', 'New person'),
  'bank.next': D('సరే', 'OK'),
  'bank.cancel': D('వద్దు', 'Cancel'),
  'bank.pay': D('చెల్లించు', 'Pay'),
  'bank.done': D('అయిపోయింది', 'Done'),
  'bank.stop_switch': D('డబ్బు ఆపు', 'Stop money'),
  // phone app
  'phone.favourites': D('కుటుంబం', 'Family'),
  'phone.recents': D('ఇటీవలి కాల్స్', 'Recent calls'),
  'phone.keypad': D('నంబర్లు', 'Numbers'),
  'phone.voice': D('కాల్', 'Call'),
  'phone.video': D('వీడియో కాల్', 'Video call'),
  'call.end': D('ముగించు', 'End'),
  'call.mute': D('మ్యూట్', 'Mute'),
  'call.camera': D('కెమెరా', 'Camera'),
  // Sahay's overlays
  'confirm.no': D('వద్దు', 'No'),
  'confirm.yes': D('అవును', 'Yes'),
  'stop.helpline': D('మోసం హెల్ప్‌లైన్', 'Fraud helpline'),
  'pin.blind': D('నేను చూడట్లేదు', "I'm not looking"),
  'practice.badge': D('ప్రాక్టీస్ డబ్బు', 'Practice money'),
} satisfies Record<string, Entry>

export type NameKey = keyof typeof NAMES

/** People: display name and relation. Keys are contact ids from data/personas/family.json. */
const PEOPLE: Record<string, { name: Entry; relation: Entry }> = {
  chinna: { name: D('చిన్న', 'Chinna'), relation: D('మనవడు', 'grandson') },
  ravi: { name: D('రవి', 'Ravi'), relation: D('కొడుకు', 'son') },
  lakshmi: { name: D('లక్ష్మి', 'Lakshmi'), relation: D('కూతురు', 'daughter') },
  dr_rao: { name: D('డా. రావు', 'Dr Rao'), relation: D('డాక్టర్', 'doctor') },
}

export function nameText(key: NameKey, lang: Lang): string {
  return NAMES[key][lang]
}

export function personName(contactId: string | null | undefined, lang: Lang): string | null {
  const p = contactId ? PEOPLE[contactId] : undefined
  return p ? p.name[lang] : null
}

export function personRelation(contactId: string | null | undefined, lang: Lang): string | null {
  const p = contactId ? PEOPLE[contactId] : undefined
  return p ? p.relation[lang] : null
}

/** "Call Chinna" in the elder's language (Telugu puts the name first: "చిన్నకి కాల్"). */
export function callPersonText(contactId: string | null | undefined, lang: Lang): string {
  const name = personName(contactId, lang)
  if (!name) return nameText('dock.call_family', lang)
  return lang === 'te' ? `${name}కి కాల్` : `Call ${name}`
}

/** Current elder's language and whether small names are on. */
export function useSmallNames(): { on: boolean; lang: Lang } {
  const on = usePhoneStore((s) => s.smallNames)
  const elderId = usePhoneStore((s) => s.elderId)
  return { on, lang: langFor(elderId) }
}

const TONE = {
  dark: 'text-slate-700',
  light: 'text-white',
  muted: 'text-slate-500',
} as const

export interface SmallNameProps {
  /** a dictionary key, or ready text (a person's name) */
  k?: NameKey
  text?: string | null
  tone?: keyof typeof TONE
  /**
   * below: absolutely placed under its (relative) parent, so the tap target and the bbox that
   * readScreen() reports keep their exact size and place · inline: a normal block in the flow
   */
  place?: 'below' | 'inline'
  size?: 'sm' | 'md'
  className?: string
}

/** One small name. Renders nothing when small names are off. aria-hidden: the button around it
 * already carries the accessible name. */
export function SmallName({ k, text, tone = 'dark', place = 'below', size = 'md', className = '' }: SmallNameProps) {
  const { on, lang } = useSmallNames()
  if (!on) return null
  const words = text ?? (k ? nameText(k, lang) : null)
  if (!words) return null
  const pos = place === 'below' ? 'pointer-events-none absolute left-1/2 top-full mt-1.5 -translate-x-1/2' : 'block'
  const fs = size === 'sm' ? 'text-[13px]' : 'text-[15px]'
  return (
    <span
      aria-hidden="true"
      lang={lang}
      className={`sahay-text sahay-name whitespace-nowrap text-center font-semibold leading-tight ${fs} ${TONE[tone]} ${pos} ${className}`}
    >
      {words}
    </span>
  )
}

/** A person's name and relation under their photo, so Chinna and Ravi are not mixed up. */
export function PersonCaption({ id, tone = 'dark' }: { id: string; tone?: 'dark' | 'light' }) {
  const { on, lang } = useSmallNames()
  if (!on) return null
  const name = personName(id, lang)
  const relation = personRelation(id, lang)
  if (!name) return null
  return (
    <span className="pointer-events-none absolute left-1/2 top-full mt-1.5 flex -translate-x-1/2 flex-col items-center" aria-hidden="true">
      <SmallName text={name} tone={tone === 'light' ? 'light' : 'dark'} place="inline" />
      {relation ? <SmallName text={relation} tone={tone === 'light' ? 'light' : 'muted'} place="inline" size="sm" /> : null}
    </span>
  )
}
