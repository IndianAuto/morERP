import { createContext, useContext, useState, type ReactNode } from "react"

import { clearAuth, getAccessToken, setSession, type Session } from "@/lib/auth"

type AuthContextValue = {
  isAuthenticated: boolean
  signIn: (session: Session) => void
  signOut: () => void
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [isAuthenticated, setIsAuthenticated] = useState(() => !!getAccessToken())

  const signIn = (session: Session) => {
    setSession(session)
    setIsAuthenticated(true)
  }

  const signOut = () => {
    clearAuth()
    setIsAuthenticated(false)
  }

  return (
    <AuthContext.Provider value={{ isAuthenticated, signIn, signOut }}>
      {children}
    </AuthContext.Provider>
  )
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error("useAuth must be used within <AuthProvider>")
  return ctx
}
