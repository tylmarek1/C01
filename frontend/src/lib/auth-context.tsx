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
  /** True when a stored token could not be checked because the server did not
   * answer (network error, timeout, 5xx). The session is kept — the user is
   * NOT signed out — and the check is retried; route guards show an error
   * screen instead of bouncing to /login (multi-agent browser simulation, 2026-12-07). */
  sessionUnavailable: boolean
  /** Re-runs the `/auth/me` check after `sessionUnavailable`. */
  retrySession: () => void
  login: (email: string, password: string) => Promise<void>
  register: (name: string, email: string, password: string) => Promise<void>
  /** Forgets the token and user locally (stateless JWT — nothing to revoke server-side). */
  logout: () => void
  /** Replaces the cached user after a profile edit, without refetching. */
  updateUser: (user: User) => void
}

const AuthContext = createContext<AuthContextValue | null>(null)

/** How often a stored session is re-checked while the server is unreachable. */
const SESSION_RETRY_MS = 5000

/** Provides {@link useAuth} to the tree.
 *
 * On mount with a stored token it validates it against `/auth/me`; only a
 * 401 clears the token. Any other failure keeps the session, sets
 * `sessionUnavailable` and retries every {@link SESSION_RETRY_MS} ms. Whenever the
 * token changes it (dis)connects the chat WebSocket. `login`/`register`
 * store the returned token and user. */
export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem(TOKEN_STORAGE_KEY))
  const [user, setUser] = useState<User | null>(null)
  const [isLoading, setIsLoading] = useState<boolean>(() => localStorage.getItem(TOKEN_STORAGE_KEY) !== null)
  const [sessionUnavailable, setSessionUnavailable] = useState(false)
  // Bumped to re-run the `/auth/me` check (manual retry or the retry timer).
  const [sessionCheck, setSessionCheck] = useState(0)

  useEffect(() => {
    if (!token) return

    let cancelled = false
    let retryTimer: ReturnType<typeof setTimeout> | null = null
    api
      .me(token)
      .then((fetchedUser) => {
        if (cancelled) return
        setUser(fetchedUser)
        setSessionUnavailable(false)
      })
      .catch((error: unknown) => {
        if (cancelled) return
        // Only an explicit rejection means the token is invalid. A network
        // error, a timeout or a 5xx means the server is unavailable: keep the
        // session and try again instead of silently signing the user out.
        if (error instanceof ApiError && error.status === 401) {
          setToken(null)
          setUser(null)
          setSessionUnavailable(false)
          localStorage.removeItem(TOKEN_STORAGE_KEY)
        } else {
          setSessionUnavailable(true)
          retryTimer = setTimeout(() => setSessionCheck((n) => n + 1), SESSION_RETRY_MS)
        }
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false)
      })

    return () => {
      cancelled = true
      if (retryTimer) clearTimeout(retryTimer)
    }
  }, [token, sessionCheck])

  const retrySession = useCallback(() => setSessionCheck((n) => n + 1), [])

  useEffect(() => {
    if (token) connectChatSocket(token)
    else disconnectChatSocket()
    return () => disconnectChatSocket()
  }, [token])

  const applySession = useCallback((accessToken: string, sessionUser: User) => {
    localStorage.setItem(TOKEN_STORAGE_KEY, accessToken)
    setToken(accessToken)
    setUser(sessionUser)
    setSessionUnavailable(false)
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
    setSessionUnavailable(false)
  }, [])

  const updateUser = useCallback((nextUser: User) => {
    setUser(nextUser)
  }, [])

  const value = useMemo(
    () => ({ user, token, isLoading, sessionUnavailable, retrySession, login, register, logout, updateUser }),
    [user, token, isLoading, sessionUnavailable, retrySession, login, register, logout, updateUser],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

/** The current auth state and actions. Throws when used outside {@link AuthProvider}. */
export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error("useAuth must be used within an AuthProvider")
  return context
}
