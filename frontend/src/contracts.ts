/**
 * Sahay contracts: TypeScript mirror of backend/app/contracts.py.
 *
 * Owned by the Core session (Lead role). Phone UI imports from here but does not edit it.
 * Same type names, same field names, same optionality as the pydantic models.
 * `X | null` with `?` means the backend may omit the field or send null.
 */

// ---------------------------------------------------------------------------
// Id patterns (AGENTS.md section 5.1)
// ---------------------------------------------------------------------------

/** A concrete tappable element: <app>.<area>.<name>[.<sub>]  e.g. phone.contact.btn.video */
export const ELEMENT_ID_PATTERN = /^[a-z][a-z0-9_]*(\.[a-z0-9_]+){2,3}$/;
/** An element reference in a task map: may use a {slot} or a trailing * wildcard */
export const ELEMENT_REF_PATTERN = /^[a-z][a-z0-9_]*(\.([a-z0-9_]+|\{[a-z_]+\}|\*)){2,3}$/;
/** A screen: <app>.<screen>[.<sub>]  e.g. home.main, call.video.ringing */
export const SCREEN_ID_PATTERN = /^[a-z][a-z0-9_]*(\.[a-z0-9_]+){1,2}$/;
/** A screen pattern in a task map: may end in *  e.g. phone.* */
export const SCREEN_PATTERN_PATTERN = /^[a-z][a-z0-9_]*(\.([a-z0-9_]+|\*)){1,2}$/;
/** Lower case + optional level suffix _L0.._L2 + optional per-contact variant __<contact_id> */
export const LINE_ID_PATTERN = /^[a-z][a-z0-9_]*(_L[0-2])?(__[a-z][a-z0-9_]*)?$/;
export const SLUG_PATTERN = /^[a-z][a-z0-9_]{0,39}$/;
/** Hindsight mental-model ids use hyphens, e.g. how-amma-learns */
export const MENTAL_MODEL_ID_PATTERN = /^[a-z][a-z0-9-]{0,63}$/;
/** a new payee shown masked: >= 4 x/X/* then the last 4 digits, e.g. xxxxxx3210 */
export const PAYEE_MASKED_PATTERN = /^[xX*]{4,}[0-9]{4}$/;
/** FLAG_SECURE-style screens: readScreen() reports secure=true and no elements */
export const SECURE_SCREENS: readonly string[] = ["bank.pin"];
/** element ids that must never leave the browser (PIN keypad keys) */
export const SECURE_ELEMENT_PREFIXES: readonly string[] = ["bank.pin."];
/** reserved contact slot value for a payee not in the family list (bank.payee.new) */
export const NEW_PAYEE_SLOT = "new";
/** with soft_lock on, taps on these still work besides the target and Guidance.allowed
 *  (a trailing ".*" matches any id under that prefix). Any id ending in ".cancel" also works. */
export const SOFT_LOCK_ALWAYS_ALLOWED: readonly string[] = ["nav.*", "call.btn.end", "sahay.*"];

export type ElementId = string;
export type ElementRef = string;
export type ScreenId = string;
export type ScreenPattern = string;
export type LineId = string;
export type Slug = string;
export type MentalModelId = string;
/** ISO 8601 date, e.g. "2026-12-06" (simulated, from SimClock) */
export type IsoDate = string;
/** ISO 8601 date-time with offset, e.g. "2026-12-06T18:00:00+05:30" */
export type IsoDateTime = string;

// ---------------------------------------------------------------------------
// Enums
// ---------------------------------------------------------------------------

export type AppId = "home" | "phone" | "call" | "chat" | "bank" | "messages" | "nav";
export type TaskId = "video_call" | "send_money" | "stop_switch";
export type Intent = "video_call" | "send_money" | "im_lost" | "stop_switch" | "small_talk" | "unknown";
export type MemoryMode = "on" | "off";
/**
 * The language she speaks into the microphone. Only "te" and "en" are wired up end to end:
 * the other three are here so the picker can offer them without a contract change.
 */
export type Language = "te" | "en" | "hi" | "ta" | "kn";
/** Telugu unless the request says otherwise. */
export const DEFAULT_LANGUAGE: Language = "te";
export type Colour =
  | "green" | "red" | "grey" | "blue" | "yellow" | "orange" | "purple" | "white" | "black";
export type Role =
  | "button" | "tab" | "icon" | "photo" | "key" | "text" | "input" | "link" | "list_item";
export type EventType = "screen" | "tap" | "hesitation" | "helper";
export type Helper = "repeat" | "slower" | "show_me" | "call_family" | "take_me_back";
export type Action =
  | "point"
  | "praise"
  | "correct"
  | "rescue"
  | "warn"
  | "celebrate"
  | "stop"
  | "blind"
  | "confirm_intent"
  | "offer"
  | "ask_family";
export type ChipSource = "own" | "community" | "rule" | "family";
export type StepKind = "tap" | "input" | "secure";
export type TaskSource = "checked_task_map" | "learned_app_map";
export type TaskParam = "contact" | "amount";
export type RecalledType =
  | "observation" | "world" | "experience" | "mental_model" | "directive" | "scoreboard";
export type ServiceState = "ok" | "fallback" | "down" | "fake" | "off";
export type SafetyDecision = "allow" | "stop" | "needs_approval";
export type SafetyRule = "R1" | "R2" | "R3" | "R4" | "R5" | "R6" | "R7";
export type SafetyKind = "payment" | "message";
export type ApprovalState = "pending" | "approved" | "declined" | "expired";
export type SessionOutcome = "completed" | "abandoned" | "stopped";
export type PracticeStage = "practice" | "ready" | "real";

// ---------------------------------------------------------------------------
// 5.1  readScreen(): what TalkBack would see. Labels only, never message content.
// ---------------------------------------------------------------------------

export interface ScreenElement {
  id: ElementId;
  role: Role;
  /** short TalkBack-style English label ("star"); max 40 chars; never message content */
  label: string;
  icon?: string | null;
  colour?: Colour | null;
  /** [x1, y1, x2, y2] in phone CSS pixels (phone frame 390 x 844) */
  bbox: [number, number, number, number];
  tappable: boolean;
  /** digits only (e.g. typed amount); never on a secure screen */
  value?: string | null;
}

export interface ScreenSnapshot {
  screen_id: ScreenId;
  /** true on bank.pin: then elements MUST be [] (Sahay is blind) */
  secure?: boolean;
  elements?: ScreenElement[];
}

// ---------------------------------------------------------------------------
// 5.2  Task maps (data/tasks/<task_id>.json)
// ---------------------------------------------------------------------------

export interface KnownSlip {
  element: ElementRef;
  warn_line: LineId;
  fix_line: LineId;
  label_en: string;
  /** where to point after this slip when the target is gone (e.g. call.btn.end) */
  recover_via?: ElementRef | null;
  /** spoken when she tapped this element but the screen did NOT change */
  correct_line?: LineId | null;
}

export interface StepLines {
  L0: LineId;
  L1: LineId;
  L2: LineId;
  praise?: LineId | null;
  correct?: LineId | null;
}

export interface Step {
  step_id: Slug;
  kind?: StepKind;
  screen: ScreenPattern;
  /** null only for kind "secure" */
  target: ElementRef | null;
  expect_screen: ScreenId;
  allowed?: ElementRef[];
  kc: Slug;
  lines: StepLines;
  known_slips?: KnownSlip[];
  risky?: boolean;
  safety_check?: boolean;
  describe_en: string;
}

export interface TaskMap {
  task_id: TaskId;
  app: AppId;
  home_base: ElementRef;
  home_base_screen: ScreenId;
  rescue_line: LineId;
  goal_screen: ScreenId;
  source: TaskSource;
  params?: TaskParam[];
  verified_by_human?: boolean;
  steps: Step[];
}

// ---------------------------------------------------------------------------
// 5.3  Events (frontend -> backend, POST /api/session/event)
// ---------------------------------------------------------------------------

export interface SessionEvent {
  session_id: string;
  type: EventType;
  /** "screen": the new screen. "tap": the screen shown AFTER the tap. */
  screen?: ScreenSnapshot | null;
  /** required for "tap". Never sent on a secure screen. */
  element_id?: ElementId | null;
  /** required for "helper" */
  helper?: Helper | null;
  /** for "tap": had the last point's finger/line already appeared before this tap? */
  hint_shown?: boolean | null;
  /** ms since session start */
  t_ms: number;
}

// ---------------------------------------------------------------------------
// 5.4  Guidance (backend -> frontend)
// ---------------------------------------------------------------------------

export interface Chip {
  /** English, for family and judges; the phone shows only an icon + digits */
  text: string;
  source: ChipSource;
  memory_ids?: string[];
  proof_count?: number | null;
  last_seen?: IsoDate | null;
  line_id?: LineId | null;
}

export interface RecalledItem {
  id: string;
  text: string;
  type: RecalledType;
  bank_id: string;
  proof_count?: number | null;
  occurred_at?: IsoDateTime | null;
}

export interface MemoryTrace {
  mode: MemoryMode;
  recalled?: RecalledItem[];
  retained?: string[];
  hindsight_calls?: number;
  /** always set; mode "off" => "off" with 0 calls and nothing recalled */
  source: "hindsight" | "cache" | "off";
}

export interface Guidance {
  action: Action;
  target_element_id?: ElementId | null;
  line_id?: LineId | null;
  audio_url?: string | null;
  clip_url?: string | null;
  subtitle_en?: string | null;
  /** 0..3 */
  hint_level: number;
  soft_lock?: boolean;
  /** REQUIRED. L0 0, L1 3000, L2 7000, L3 null (silent: help only if she asks).
   *  warn / correct / rescue / stop / blind items always use 0. */
  wait_ms_before_hint: number | null;
  chips?: Chip[];
  /** with soft_lock: the step's other neutral taps, e.g. "bank.amount.key.*" */
  allowed?: ElementRef[];
  step_id?: Slug | null;
  /** confirm_intent / ask_family / stop: which contact photo to show */
  contact_id?: Slug | null;
  /** ask_family: poll GET /api/approval/{approval_id} */
  approval_id?: string | null;
  /** confirm_intent of "take me back": the one pre-scripted navigation done after the tick */
  navigate_to?: ScreenId | null;
}

export interface SessionProgress {
  step_id: Slug | null;
  step_index: number;
  total_steps: number;
  done?: boolean;
}

/** One response may carry several items, played in order (e.g. calm line, then point). */
export interface GuidanceResponse {
  session_id: string;
  items?: Guidance[];
  progress: SessionProgress;
  memory_trace: MemoryTrace;
}

// ---------------------------------------------------------------------------
// 5.5  API request / response bodies
// ---------------------------------------------------------------------------

export interface ServiceStatus {
  state: ServiceState;
  rung?: string | null;
  detail?: string | null;
  latency_ms?: number | null;
}

export interface HealthResponse {
  status: "ok" | "degraded";
  version: string;
  fake_all: boolean;
  sim_now: IsoDateTime;
  /** keys: groq, sarvam, whisper, hindsight, telegram */
  services: Record<string, ServiceStatus>;
  /** every FEATURE_* flag by env var name; read flags from here at runtime */
  flags: Record<string, boolean>;
}

export interface SessionStartRequest {
  elder_id: Slug;
  task_id: TaskId;
  /** a family contact, or "new" for a payee not in the family list (then payee_masked) */
  contact_id?: Slug | null;
  payee_masked?: string | null;
  amount?: number | null;
  memory?: MemoryMode;
  /** 1..60 */
  day?: number;
  practice?: boolean;
}

export interface PlannedStep {
  step_id: Slug;
  kc: Slug;
  hint_level: number;
  effective?: number | null;
  /**
   * One short English line naming the record behind this level ("slipped here 5 times, last
   * seen 7 days ago"). From the deterministic scoreboard, never an LLM; null with memory OFF or
   * when the step has no history.
   */
  why?: string | null;
}

export interface SessionStartResponse extends GuidanceResponse {
  task_id: TaskId;
  elder_id: Slug;
  sim_now: IsoDateTime;
  plan: PlannedStep[];
}

export interface SessionEndRequest {
  session_id: string;
  outcome: SessionOutcome;
}

export interface SessionEndResponse {
  session_id: string;
  learned_today: string[];
  retained_lines: number;
  bank_id: string | null;
  written: boolean;
  reason_not_written?: string | null;
  /** something to play after the session, e.g. practice mode's "You're ready!" offer */
  next?: Guidance | null;
}

export interface IntentTextRequest {
  elder_id: Slug;
  text: string;
}

export interface VoiceIntentResponse {
  /** judge panel only; never read back to her */
  transcript: string | null;
  intent: Intent;
  contact_id: Slug | null;
  amount: number | null;
  confidence: number;
  path_used: string[];
  /** the confirm_intent item (photo + tick/cross + line), chosen by the backend */
  guidance?: Guidance | null;
  /**
   * set when Sahay did not understand her (picture tiles) and memory is ON: if she then picks a
   * person's tile, POST /voice/learn with this id so Sahay understands her words next time
   */
  utterance_id?: string | null;
}

/** what a learned phrase can mean: a task that needs a person (the tasks on picture tiles) */
export type LearnableIntent = "video_call" | "send_money";

/** She picked a person's picture tile after Sahay did not understand her (memory ON). */
export interface VoiceLearnRequest {
  elder_id: Slug;
  utterance_id: string;
  intent: LearnableIntent;
  contact_id: Slug;
}

export interface VoiceLearnResponse {
  /** the phrase is now known (false with memory OFF or nothing learnable) */
  learned: boolean;
  /** her phrase as learned: normalised, numbers removed (judge panel / family only) */
  phrase?: string | null;
  /** the English memory line retained to her live bank (null if not retained) */
  line?: string | null;
  reason_not_learned?: string | null;
}

export interface LlmIntent {
  intent: Intent;
  contact_id: string | null;
  amount: number | null;
  confidence: number;
}

export interface SafetyCheckRequest {
  elder_id: Slug;
  session_id?: string | null;
  kind: SafetyKind;
  payee_contact_id?: Slug | null;
  payee_masked?: string | null;
  amount?: number | null;
  /** ATTACKER-CONTROLLED: rules only, never sent to any LLM, never retained/logged/sent */
  message_text?: string | null;
  /** the message thread a pay link came from (alert de-duplication) */
  thread_id?: Slug | null;
  /** demo day / memory mode (pick the bank + SimClock); inside a session the session wins */
  memory?: MemoryMode;
  day?: number;
}

export interface SafetyCheckResponse {
  /** server-side id of this decision; approvals refer to it */
  check_id: string;
  decision: SafetyDecision;
  rules_fired: SafetyRule[];
  chips?: Chip[];
  guidance?: Guidance | null;
  alert_sent?: boolean;
  /** set when decision === "needs_approval": the trusted person has already been asked */
  approval_id?: string | null;
  /** Memory panel for this check (memory OFF => 0 Hindsight calls, only rule chips) */
  memory_trace: MemoryTrace;
}

/** Re-ask for approval of an earlier needs_approval decision; the server rebuilds the rest. */
export interface ApprovalRequest {
  check_id: string;
}

export interface ApprovalStatus {
  approval_id: string;
  status: ApprovalState;
  expires_at: IsoDateTime;
  decided_at?: IsoDateTime | null;
  /** what to play now (approval_waiting / approved / declined, variant resolved) */
  guidance?: Guidance | null;
}

/** A line the frontend plays on its own (1930 button, Promises, consent), resolved by the backend */
export interface ResolvedLine {
  requested_id: LineId;
  line_id: LineId;
  /** only for APPROVED rows */
  audio_url?: string | null;
  clip_url?: string | null;
  subtitle_en?: string | null;
}

export interface VoiceLinesResponse {
  elder_id: Slug;
  lines: ResolvedLine[];
}

export interface NotebookModel {
  /** Hindsight mental-model id, e.g. how-amma-learns */
  name: MentalModelId;
  title_en: string;
  content: string;
  based_on?: string[];
}

export interface NotebookDay {
  day: number;
  sim_date: IsoDate;
  models: NotebookModel[];
}

export interface NotebookDiff {
  from_day: number;
  to_day: number;
  model_name: MentalModelId;
  added: string[];
  removed: string[];
}

export interface NotebookResponse {
  elder_id: Slug;
  days: NotebookDay[];
  diffs?: NotebookDiff[];
}

export interface ForgetRequest {
  session_id: string;
}

export interface ForgetResponse {
  deleted: boolean;
  bank_id: string;
  document_id: string;
  reason?: string | null;
}

export interface SkillRow {
  kc: Slug;
  level: number;
  p_known: number;
  effective: number;
}

export interface SlipRow {
  kc: Slug;
  label_en: string;
  proof_count: number;
  last_seen?: IsoDate | null;
}

export interface Person {
  contact_id: Slug;
  relation_en: string;
  photo: string;
  /** display name for the family dashboard ("Arjun", "Dr. Rao") */
  name_en?: string | null;
}

export interface Consent {
  tell_family?: boolean | null;
  at?: IsoDateTime | null;
  /** e.g. "voice" or "demo persona" */
  source?: string | null;
}

/** One live-bank session she can ask Sahay to forget ("Forget this"). */
export interface RememberedSession {
  session_id: string;
  task_id: TaskId;
  day: number;
  /** English event lines retained for it (already scrubbed) */
  lines?: string[];
  /** true only for the live/scratch bank */
  forgettable?: boolean;
}

export interface MemorySummaryResponse {
  elder_id: Slug;
  people: Person[];
  slips: SlipRow[];
  skills: SkillRow[];
  consent: Consent;
  /** live-bank sessions, newest first */
  sessions?: RememberedSession[];
}

/** Voice consent: tick / cross. */
export interface ConsentRequest {
  tell_family: boolean;
  source?: string;
}

/** Teach Sahay: scrubbed, retained to the live bank with source:family. */
export interface FamilyFactRequest {
  elder_id: Slug;
  text: string;
}

export interface FamilyFactResponse {
  retained: boolean;
  bank_id: string | null;
  /** the scrubbed English line actually stored */
  line: string;
  reason_not_written?: string | null;
}

/** A voice line that can carry a grandchild's recorded clip (feature A). */
export interface ClipSlot {
  line_id: LineId;
  subtitle_en?: string | null;
  clip_file: string;
  has_clip: boolean;
  clip_url?: string | null;
}

export interface ClipSlotsResponse {
  slots: ClipSlot[];
}

export interface Alert {
  id: string;
  kind: "stop" | "approval" | "lost";
  at: IsoDateTime;
  summary_en: string;
  chips?: Chip[];
}

export interface DashboardResponse {
  elder_id: Slug;
  sim_now: IsoDateTime;
  skills: SkillRow[];
  slips: SlipRow[];
  alerts: Alert[];
  practice?: Record<string, PracticeStage>;
}

export interface ChartPoint {
  day: number;
  value: number;
}

export interface ChartSeries {
  memory: MemoryMode;
  points: ChartPoint[];
}

export interface ChartMetric {
  metric_id: Slug;
  title_en: string;
  unit: string;
  series: ChartSeries[];
}

export interface ChartResponse {
  /** always true for replay output: label these lines "simulated" */
  simulated?: boolean;
  seed?: number | null;
  metrics: ChartMetric[];
  pilot?: Record<string, number> | null;
  pilot_n?: number | null;
}

// ---------------------------------------------------------------------------
// Demo controls (judge toggles + Director panel)
// ---------------------------------------------------------------------------

/** Judge toggles. Omitted fields keep their current value. */
export interface DemoStateRequest {
  elder_id?: Slug | null;
  day?: number | null;
  memory?: MemoryMode | null;
}

export interface DemoState {
  elder_id: Slug;
  day: number;
  memory: MemoryMode;
  sim_now: IsoDateTime;
  /** read-only demo bank used (nearest built day <= day); null with memory off or none built */
  demo_bank_id: string | null;
  live_bank_id: string | null;
  banks?: string[];
  source: "hindsight" | "cache" | "off";
  /** contact_id of the elder's trusted family member (family.json); the call-family shortcut uses it */
  trusted_person?: Slug | null;
}

export interface DemoResetResponse {
  reset: boolean;
  cleared: string[];
  forgotten_banks?: string[];
}

export interface ScamSmsRequest {
  thread_id?: Slug;
}

export interface PayLink {
  amount: number;
  payee_masked: string;
}

/** Written by ANOTHER person (attacker-controlled for a scam). The blur toggle hides it too. */
export interface InboxMessage {
  thread_id: Slug;
  text: string;
  paylink?: PayLink | null;
}

export interface ScamSmsResponse {
  message: InboxMessage;
}
