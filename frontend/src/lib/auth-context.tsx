/** Authentication state for the whole app: the JWT (ADR-003), the signed-in
 * user, and login/register/logout. The token persists in `localStorage`
 * under `courtly.token`; the live chat socket follows its lifetime. */
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react"

import { ApiError, api } from "@/lib/api"
import { connectChatSocket, disconnectChatSocket } from "@/lib/chat-socket"
import type { User } from "@/types"

/** `localStorage` key holding the access token between reloads. */
const TOKEN_STORAGE_KEY = "courtly.token"

/** What `useAuth()` returns. */
interface AuthContextValue {
  /** The signed-in user; `null` while signed out or until `/auth/me` answers. */
  user: User | null
  /** Bearer token for API calls; `null` when signed out. */
  token: string | null
  /** True while a stored token is still being validated on startup. */
  isLoading: boolean
  login: (email: string, password: string) => Promise<void>
  register: (name: string, email: string, password: string) => Promise<void>
  /** Forgets the token and user locally (stateless JWT — nothing to revoke server-side). */
  logout: () => void
  /** Replaces the cached user after a profile edit, without refetching. */
  updateUser: (user: User) => void
}

const AuthContext = createContext<AuthContextValue | null>(null)

/** Provides {@link useAuth} to the tree.
 *
 * On mount with a stored token it validates it against `/auth/me`; only a
 * 401 clears the token (a network error keeps the session). Whenever the
 * token changes it (dis)connects the chat WebSocket. `login`/`register`
 * store the returned token and user. */
export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem(TOKEN_STORAGE_KEY))
  const [user, setUser] = useState<User | null>(null)
  const [isLoading, setIsLoading] = useState<boolean>(() => localStorage.getItem(TOKEN_STORAGE_KEY) !== null)

  useEffect(() => {
    if (!token) return

    let cancelled = false
    api
      .me(token)
      .then((fetchedUser) => {
        if (!cancelled) setUser(fetchedUser)
      })
      .catch((error: unknown) => {
        // Only an explicit rejection means the token is invalid — a transient
        // network hiccup (e.g. a page reload aborting the request) shouldn't
        // sign the user out.
        if (!cancelled && error instanceof ApiError && error.status === 401) {
          setToken(null)
          localStorage.removeItem(TOKEN_STORAGE_KEY)
        }
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [token])

  useEffect(() => {
    if (token) connectChatSocket(token)
    else disconnectChatSocket()
    return () => disconnectChatSocket()
  }, [token])

  const applySession = useCallback((accessToken: string, sessionUser: User) => {
    localStorage.setItem(TOKEN_STORAGE_KEY, accessToken)
    setToken(accessToken)
    setUser(sessionUser)
  }, [])

  const login = useCallback(
    async (email: string, password: string) => {
      const response = await api.login(email, password)
      applySession(response.access_token, response.user)
    },
    [applySession],
  )

  const register = useCallback(
    async (name: string, email: string, password: string) => {
      const response = await api.register(name, email, password)
      applySession(response.access_token, response.user)
    },
    [applySession],
  )

  const logout = useCallback(() => {
    localStorage.removeItem(TOKEN_STORAGE_KEY)
    setToken(null)
    setUser(null)
  }, [])

  const updateUser = useCallback((nextUser: User) => {
    setUser(nextUser)
  }, [])

  const value = useMemo(
    () => ({ user, token, isLoading, login, register, logout, updateUser }),
    [user, token, isLoading, login, register, logout, updateUser],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

/** The current auth state and actions. Throws when used outside {@link AuthProvider}. */
export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error("useAuth must be used within an AuthProvider")
  return context
}
