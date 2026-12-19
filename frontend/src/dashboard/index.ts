/** Family dashboard: public surface. Import from 'src/dashboard', not from the individual files. */
export { DashboardApp, ChartTab, DASHBOARD_TABS, visibleTabs, audienceOf } from './DashboardApp'
export type { DashboardAppProps, DashboardTabId, DashboardAudience } from './DashboardApp'
export { Overview, summarise } from './Overview'
export type { OverviewProps } from './Overview'
export { Notebook, NotebookView } from './Notebook'
export type { NotebookProps } from './Notebook'
export { diffBeliefs, splitBeliefs, normaliseBelief, findServerDiff, sortNotebook, isTemplateSnapshot } from './notebookDiff'
export type { BeliefLine, BeliefKind } from './notebookDiff'
export { Skills, SkillBar, SkillBars, SlipList, LevelLegend } from './Skills'
export type { SkillsProps } from './Skills'
export { Alerts, AlertItem, AlertList, sortAlerts } from './Alerts'
export type { AlertsProps } from './Alerts'
export { Practice, PracticeStages, PracticeStepper } from './Practice'
export type { PracticeProps } from './Practice'
export { TeachSahay } from './TeachSahay'
export type { TeachSahayProps } from './TeachSahay'
export { RecordVoice, downloadName, extensionFor, pickMimeType } from './RecordVoice'
export type { RecordVoiceProps } from './RecordVoice'
export { Promises, PROMISES } from './Promises'
export type { PromisesProps, PromiseDef } from './Promises'
export { Remembers } from './Remembers'
export type { RemembersProps } from './Remembers'
// Chart.tsx (recharts) is deliberately NOT re-exported: use ChartTab (code-split, own Suspense).
export { toRows } from './chartData'
export type { ChartRow } from './chartData'
export { ChipRow, ChipPill, CHIP_SOURCES } from './ChipRow'
export type { ChipRowProps, ChipPillProps, ChipSourceMeta } from './ChipRow'
export { Icon } from './icons'
export type { IconName, IconProps } from './icons'
export { KC_LABELS, TASK_LABELS, LEVELS, PRACTICE_STAGES, kcLabel, taskLabel, levelMeta, humanise } from './labels'
export {
  ApiView,
  Badge,
  Card,
  EmptyState,
  ErrorState,
  LoadingState,
  Photo,
  errorMessage,
  formatSimDate,
  formatSimDateLong,
  formatSimDateTime,
  useApiData,
  BUTTON_BASE,
  BUTTON_PRIMARY,
  BUTTON_SECONDARY,
  FOCUS_RING,
} from './shared'
export type { ApiData } from './shared'
export { useAudioPlayer } from './useAudioPlayer'
export type { AudioPlayer } from './useAudioPlayer'
