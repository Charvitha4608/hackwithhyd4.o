/**
 * Screen id -> component. Typed as a total record over the catalogue's screen ids, so a screen
 * added to CONTRACTS section 2 (catalogue.ts) without a component fails the typecheck.
 */
import type { ComponentType } from 'react'
import type { PhoneScreenId } from './catalogue'
import { ChatList, ChatThread } from './apps/Chat'
import { VideoRinging, VoiceRinging } from './apps/CallScreen'
import { BankAmount, BankHome, BankPayees, BankPin, BankReview, BankSafetyOff, BankSafetyOn, BankSuccess } from './apps/DemoBank'
import { Home } from './apps/Home'
import { MessagesInbox, MessagesThread } from './apps/Messages'
import { PhoneContact, PhoneFavourites, PhoneKeypad, PhoneRecents } from './apps/PhoneApp'

export const SCREEN_COMPONENTS: Readonly<Record<PhoneScreenId, ComponentType>> = {
  'home.main': Home,
  'phone.keypad': PhoneKeypad,
  'phone.recents': PhoneRecents,
  'phone.favourites': PhoneFavourites,
  'phone.contact': PhoneContact,
  'call.video.ringing': VideoRinging,
  'call.voice.ringing': VoiceRinging,
  'bank.home': BankHome,
  'bank.payees': BankPayees,
  'bank.amount': BankAmount,
  'bank.review': BankReview,
  'bank.pin': BankPin,
  'bank.success': BankSuccess,
  'bank.safety': BankSafetyOff,
  'bank.safety.on': BankSafetyOn,
  'messages.inbox': MessagesInbox,
  'messages.thread': MessagesThread,
  'chat.list': ChatList,
  'chat.thread': ChatThread,
}
