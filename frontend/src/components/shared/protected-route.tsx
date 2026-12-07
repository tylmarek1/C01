import { useEffect, type ReactNode } from "react"
import { Navigate, useLocation } from "react-router-dom"
import { toast } from "sonner"

import { RouteLoadingFallback } from "@/components/shared/app-layout"
import { ErrorState } from "@/components/shared/error-state"
import { useAuth } from "@/lib/auth-context"
import { useTranslation } from "@/lib/i18n"
import type { UserRole } from "@/types"

/** Shown while the initial auth check is in flight — avoids a blank-page
 * flash on every hard refresh of an authenticated route. */
const AuthCheckFallback = RouteLoadingFallback

/** Shown instead of a redirect to /login when a stored session could not be
 * checked because the server did not answer: the user is still signed in,
 * the check retries on its own, and the button retries at once. */
function SessionUnavailable() {
  const { retrySession } = useAuth()
  const { t } = useTranslation()
  return (
    <div className="mx-auto w-full max-w-xl px-4 py-16 sm:px-6">
      <ErrorState
        title={t("auth.sessionUnavailable.title")}
        description={t("auth.sessionUnavailable.description")}
        onRetry={retrySession}
      />
    </div>
  )
}

/** Route guard for `/app/*`. While the auth check runs it shows a loading fallback; a signed-out visitor is
 * redirected to `/login` with the original location in `state.from` (so login can send them back); a signed-in
 * user whose role is not in `requireRole` gets a "forbidden" toast and is redirected to `/app`.
 * This is UX only — the backend enforces roles on every endpoint. */
function ProtectedRoute({
  children,
  requireRole,
}: {
  children: ReactNode
  requireRole?: UserRole | UserRole[]
}) {
  const { user, isLoading, sessionUnavailable } = useAuth()
  const location = useLocation()
  const { t } = useTranslation()

  const allowedRoles = requireRole ? (Array.isArray(requireRole) ? requireRole : [requireRole]) : null
  const isForbidden = Boolean(user && allowedRoles && !allowedRoles.includes(user.role))

  useEffect(() => {
    if (isForbidden) toast.error(t("protectedRoute.forbidden"))
  }, [isForbidden, t])

  if (isLoading) return <AuthCheckFallback />
  if (!user && sessionUnavailable) return <SessionUnavailable />
  if (!user) return <Navigate to="/login" replace state={{ from: location }} />
  if (isForbidden) return <Navigate to="/app" replace />

  return children
}

/** The inverse of ProtectedRoute — for /login and /register, which a
 * signed-in user shouldn't be able to land back on and resubmit. */
function RedirectIfAuthed({ children }: { children: ReactNode }) {
  const { user, isLoading, sessionUnavailable } = useAuth()

  if (isLoading) return <AuthCheckFallback />
  if (!user && sessionUnavailable) return <SessionUnavailable />
  if (user) return <Navigate to="/app" replace />

  return children
}

export { ProtectedRoute, RedirectIfAuthed }
