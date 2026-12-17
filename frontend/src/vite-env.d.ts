/// <reference types="vite/client" />

// Feature flags mirrored from the backend (docs/CONTRACTS.md section 14).
// Values are strings ("1"/"0") or absent; src/config.ts parses them to booleans.
interface ImportMetaEnv {
  readonly VITE_FEATURE_COMMUNITY?: string
  readonly VITE_FEATURE_SOFT_LOCK_L0?: string
  readonly VITE_FEATURE_UNSEEN_APP?: string
  readonly VITE_FEATURE_APPROVAL?: string
  readonly VITE_FEATURE_PRACTICE?: string
  readonly VITE_FEATURE_PROMISES?: string
  readonly VITE_FEATURE_CLIPS?: string
  readonly VITE_FEATURE_NOTEBOOK?: string
  readonly VITE_FEATURE_RUSTY?: string
  readonly VITE_FEATURE_STOP_SWITCH?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
