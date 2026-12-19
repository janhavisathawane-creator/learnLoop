// What the onboarding flow has created so far. Kept in sessionStorage so a refresh
// on the topic review screen does not throw the student back to the start.

import { createContext, useCallback, useContext, useMemo, useState } from 'react'

const STORAGE_KEY = 'learnloop.onboarding'
const SessionContext = createContext(null)

function load() {
  try {
    return JSON.parse(sessionStorage.getItem(STORAGE_KEY)) || {}
  } catch {
    return {}
  }
}

export function SessionProvider({ children }) {
  const [state, setState] = useState(load)

  const update = useCallback((patch) => {
    setState((prev) => {
      const next = { ...prev, ...patch }
      sessionStorage.setItem(STORAGE_KEY, JSON.stringify(next))
      return next
    })
  }, [])

  const reset = useCallback(() => {
    sessionStorage.removeItem(STORAGE_KEY)
    setState({})
  }, [])

  const value = useMemo(() => ({ ...state, update, reset }), [state, update, reset])
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>
}

// eslint-disable-next-line react/only-export-components
export function useSession() {
  const ctx = useContext(SessionContext)
  if (!ctx) throw new Error('useSession must be used inside <SessionProvider>')
  return ctx
}
