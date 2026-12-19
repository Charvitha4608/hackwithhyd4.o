/**
 * Typed client for every backend route (docs/CONTRACTS.md section 7).
 * One function per route; bodies and responses are the shapes in ./contracts.ts.
 * Throws ApiError on a non-2xx answer (FastAPI's {"detail": ...} is kept in `detail`).
 */
import { API_BASE } from './config'
import { DEFAULT_LANGUAGE } from './contracts'
import type {
  ApprovalRequest,
  ApprovalStatus,
  ChartResponse,
  ClipSlotsResponse,
  Consent,
  ConsentRequest,
  DashboardResponse,
  DemoResetResponse,
  DemoState,
  DemoStateRequest,
  FamilyFactRequest,
  FamilyFactResponse,
  ForgetRequest,
  ForgetResponse,
  GuidanceResponse,
  HealthResponse,
  IntentTextRequest,
  Language,
  MemorySummaryResponse,
  NotebookResponse,
  SafetyCheckRequest,
  SafetyCheckResponse,
  ScamSmsRequest,
  ScamSmsResponse,
  SessionEndRequest,
  SessionEndResponse,
  SessionEvent,
  SessionStartRequest,
  SessionStartResponse,
  Slug,
  VoiceIntentResponse,
  VoiceLinesResponse,
} from './contracts'

export class ApiError extends Error {
  readonly status: number
  readonly detail: unknown
  constructor(status: number, detail: unknown, path: string) {
    super(`${path}: HTTP ${status}`)
    this.status = status
    this.detail = detail
  }
}

async function request<T>(method: 'GET' | 'POST', path: string, body?: unknown): Promise<T> {
  const init: RequestInit = { method, headers: { Accept: 'application/json' } }
  if (body instanceof FormData) {
    init.body = body
  } else if (body !== undefined) {
    init.body = JSON.stringify(body)
    init.headers = { ...init.headers, 'Content-Type': 'application/json' }
  }
  const res = await fetch(`${API_BASE}${path}`, init)
  const text = await res.text()
  const data: unknown = text ? JSON.parse(text) : null
  if (!res.ok) {
    const detail = data && typeof data === 'object' && 'detail' in data ? (data as { detail: unknown }).detail : data
    throw new ApiError(res.status, detail, path)
  }
  return data as T
}

const get = <T>(path: string) => request<T>('GET', path)
const post = <T>(path: string, body?: unknown) => request<T>('POST', path, body ?? {})
const q = encodeURIComponent

export const api = {
  health: () => get<HealthResponse>('/health'),

  // guidance sessions
  sessionStart: (body: SessionStartRequest) => post<SessionStartResponse>('/session/start', body),
  sessionEvent: (body: SessionEvent) => post<GuidanceResponse>('/session/event', body),
  sessionEnd: (body: SessionEndRequest) => post<SessionEndResponse>('/session/end', body),

  // voice
  voiceIntent: (audio: Blob, elderId: Slug, language: Language = DEFAULT_LANGUAGE) => {
    const form = new FormData()
    form.append('audio', audio, 'request.webm')
    form.append('elder_id', elderId)
    form.append('language', language)
    return post<VoiceIntentResponse>('/voice/intent', form)
  },
  voiceIntentText: (body: IntentTextRequest) => post<VoiceIntentResponse>('/voice/intent_text', body),
  voiceLines: (elderId: Slug, ids: string[]) =>
    get<VoiceLinesResponse>(`/voice/lines?elder_id=${q(elderId)}&ids=${q(ids.join(','))}`),
  clipSlots: () => get<ClipSlotsResponse>('/voice/clip_slots'),

  // safety + family approval
  safetyCheck: (body: SafetyCheckRequest) => post<SafetyCheckResponse>('/safety/check', body),
  approvalRequest: (body: ApprovalRequest) => post<ApprovalStatus>('/approval/request', body),
  approvalStatus: (approvalId: string) => get<ApprovalStatus>(`/approval/${q(approvalId)}`),

  // memory views
  notebook: (elderId: Slug) => get<NotebookResponse>(`/notebook/${q(elderId)}`),
  memorySummary: (elderId: Slug) => get<MemorySummaryResponse>(`/memory/${q(elderId)}/summary`),
  forget: (elderId: Slug, body: ForgetRequest) => post<ForgetResponse>(`/memory/${q(elderId)}/forget`, body),
  consent: (elderId: Slug, body: ConsentRequest) => post<Consent>(`/memory/${q(elderId)}/consent`, body),
  familyFact: (familyId: Slug, body: FamilyFactRequest) =>
    post<FamilyFactResponse>(`/family/${q(familyId)}/fact`, body),
  dashboard: (elderId: Slug) => get<DashboardResponse>(`/dashboard/${q(elderId)}`),
  chart: () => get<ChartResponse>('/metrics/chart'),

  // demo controls (judge toggles + Director)
  demoState: () => get<DemoState>('/demo/state'),
  setDemoState: (body: DemoStateRequest) => post<DemoState>('/demo/state', body),
  demoReset: () => post<DemoResetResponse>('/demo/reset'),
  scamSms: (body: ScamSmsRequest = {}) => post<ScamSmsResponse>('/demo/scam_sms', body),
}

/** The fictional family id in data/personas/family.json. */
export const FAMILY_ID = 'reddy'
