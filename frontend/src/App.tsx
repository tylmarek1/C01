/** Route table of the single-page app. */
import { lazy } from "react"
import { Route, Routes } from "react-router-dom"

import { AdaptiveLayout, AppLayout, AppShellLayout } from "@/components/shared/app-layout"
import { ProtectedRoute, RedirectIfAuthed } from "@/components/shared/protected-route"
import { LandingPage } from "@/pages/landing/LandingPage"
import { NotFoundPage } from "@/pages/NotFoundPage"

// Landing/404 stay eager (first thing an anonymous visitor sees); everything
// else is route-split so a player never downloads the admin panel and vice
// versa — this was the app's single >500kB bundle-size finding.
const AboutPage = lazy(() => import("@/pages/AboutPage").then((m) => ({ default: m.AboutPage })))
const ContactPage = lazy(() => import("@/pages/ContactPage").then((m) => ({ default: m.ContactPage })))
const HelpPage = lazy(() => import("@/pages/HelpPage").then((m) => ({ default: m.HelpPage })))
const CourtsPage = lazy(() => import("@/pages/courts/CourtsPage").then((m) => ({ default: m.CourtsPage })))
const CourtDetailPage = lazy(() => import("@/pages/courts/CourtDetailPage").then((m) => ({ default: m.CourtDetailPage })))
const LoginPage = lazy(() => import("@/pages/auth/LoginPage").then((m) => ({ default: m.LoginPage })))
const RegisterPage = lazy(() => import("@/pages/auth/RegisterPage").then((m) => ({ default: m.RegisterPage })))
const DashboardPage = lazy(() => import("@/pages/app/DashboardPage").then((m) => ({ default: m.DashboardPage })))
const BookCourtPage = lazy(() => import("@/pages/app/BookCourtPage").then((m) => ({ default: m.BookCourtPage })))
const ProfilePage = lazy(() => import("@/pages/app/ProfilePage").then((m) => ({ default: m.ProfilePage })))
const PlayerProfilePage = lazy(() => import("@/pages/app/PlayerProfilePage").then((m) => ({ default: m.PlayerProfilePage })))
const PlayersDirectoryPage = lazy(() =>
  import("@/pages/app/PlayersDirectoryPage").then((m) => ({ default: m.PlayersDirectoryPage })),
)
const ChatPage = lazy(() => import("@/pages/app/ChatPage").then((m) => ({ default: m.ChatPage })))
const TeamsPage = lazy(() => import("@/pages/app/TeamsPage").then((m) => ({ default: m.TeamsPage })))
const TeamDetailPage = lazy(() => import("@/pages/app/TeamDetailPage").then((m) => ({ default: m.TeamDetailPage })))
const OpenGamesPage = lazy(() => import("@/pages/app/OpenGamesPage").then((m) => ({ default: m.OpenGamesPage })))
const SettingsPage = lazy(() => import("@/pages/app/SettingsPage").then((m) => ({ default: m.SettingsPage })))
const AdminPage = lazy(() => import("@/pages/app/AdminPage").then((m) => ({ default: m.AdminPage })))

/** Top-level routes in three layout groups: public pages (`AppLayout`;
 * login/register redirect away when already signed in), the court catalogue
 * (`AdaptiveLayout`, readable signed in or out) and the signed-in app under
 * `/app` (`AppShellLayout`, each page behind `ProtectedRoute`; `/app/admin`
 * additionally requires VENUE_MANAGER or ADMIN). Unknown paths render the 404 page. */
function App() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route index element={<LandingPage />} />
        <Route
          path="login"
          element={
            <RedirectIfAuthed>
              <LoginPage />
            </RedirectIfAuthed>
          }
        />
        <Route
          path="register"
          element={
            <RedirectIfAuthed>
              <RegisterPage />
            </RedirectIfAuthed>
          }
        />
        <Route path="about" element={<AboutPage />} />
        <Route path="contact" element={<ContactPage />} />
        <Route path="help" element={<HelpPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
      <Route element={<AdaptiveLayout />}>
        <Route path="courts" element={<CourtsPage />} />
        <Route path="courts/:id" element={<CourtDetailPage />} />
      </Route>
      <Route element={<AppShellLayout />}>
        <Route
          path="app"
          element={
            <ProtectedRoute>
              <DashboardPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="app/book"
          element={
            <ProtectedRoute>
              <BookCourtPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="app/profile"
          element={
            <ProtectedRoute>
              <ProfilePage />
            </ProtectedRoute>
          }
        />
        <Route
          path="app/players"
          element={
            <ProtectedRoute>
              <PlayersDirectoryPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="app/players/:id"
          element={
            <ProtectedRoute>
              <PlayerProfilePage />
            </ProtectedRoute>
          }
        />
        <Route
          path="app/chat"
          element={
            <ProtectedRoute>
              <ChatPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="app/teams"
          element={
            <ProtectedRoute>
              <TeamsPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="app/teams/:id"
          element={
            <ProtectedRoute>
              <TeamDetailPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="app/games"
          element={
            <ProtectedRoute>
              <OpenGamesPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="app/settings"
          element={
            <ProtectedRoute>
              <SettingsPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="app/admin"
          element={
            <ProtectedRoute requireRole={["VENUE_MANAGER", "ADMIN"]}>
              <AdminPage />
            </ProtectedRoute>
          }
        />
      </Route>
    </Routes>
  )
}

export default App
