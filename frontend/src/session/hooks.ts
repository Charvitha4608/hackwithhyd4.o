/**
 * React access to the session controller and Sahay's UI state.
 *
 * Why a context with a default: the app has one phone (the global controller), but a second
 * phone (split screen) can scope its own controller with <SessionProvider>.
 */
import { createContext, createElement, useContext, useEffect, type ReactNode } from 'react'
import { useStore } from 'zustand'
import { controller as globalController, type SessionController } from './controller'
import type { SahayUi } from './uiStore'

const SessionContext = createContext<SessionController | null>(null)

export function SessionProvider({ controller, children }: { controller: SessionController; children?: ReactNode }) {
  return createElement(SessionContext.Provider, { value: controller }, children)
}

/** The controller for the current tree (the app's phone unless a provider says otherwise). */
export function useController(): SessionController {
  return useContext(SessionContext) ?? globalController
}

/** Select from Sahay's UI state (re-renders only when the selected value changes). */
export function useSahay<T>(selector: (s: SahayUi) => T): T {
  return useStore(useController().ui, selector)
}

/** Install the controller's phone hooks while the component is mounted. */
export function useAttachedController(): SessionController {
  const c = useController()
  useEffect(() => c.attach(), [c])
  return c
}
