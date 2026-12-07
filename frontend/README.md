# Frontend — Courtly

React + TypeScript SPA for the Sports Court Reservations project. See the
[repository root README](../README.md) for the full project overview and the
[backend README](../backend/README.md) for the API it talks to.

## Stack

Vite · React 19 · TypeScript · Tailwind CSS 4 · shadcn/ui components (Radix
primitives, pulled via the shadcn CLI and adapted to the project's own design
tokens) · React Router · TanStack Query · Sonner

## Run

```bash
cp .env.example .env      # optional — VITE_API_URL defaults to http://localhost:8000
npm ci                     # exactly package-lock.json (Node 20.19+ or 22.12+)
npm run dev                # http://localhost:5173
```

The backend must be running (see `backend/README.md`) with at least one court
seeded (`uv run python -m reservations.seed`) for the landing and booking
pages to show data.

```bash
npm run build     # type-checks (tsc -b) and builds to dist/
npm run preview   # serve the production build locally
```

## Design system

"Clubhouse programme": a sports club's printed match-day programme and
court schedule board — warm paper, forest ink, a single clay-court accent
reserved for the primary booking action and live state, Big Shoulders
Display for condensed headlines and figures, Schibsted Grotesk for UI and
IBM Plex Mono for times and numbers, hairline rules instead of cards and
shadows, courts drawn as painted plans in their real surface colours, and a
full light/dark theme. The rules, component
inventory and patterns live in the repo-root [`DESIGN.md`](../DESIGN.md);
the tokens themselves are CSS custom properties in `src/index.css`, consumed
through Tailwind's `@theme inline`. Read both before adding a colour, a
shadow, or a new component.

The signed-in app runs in a masthead shell (`components/shared/app-layout.tsx`
+ `app-nav.tsx`: venue strip, top navigation, bottom tab bar on mobile)
with a ⌘K command menu; public pages (landing, help, about, contact) use the
marketing navbar and footer, and court browsing adapts to whichever applies.

## Layout

```
src/
  components/ui/       shadcn/ui registry primitives (button, card, input,
                        select, dialog, ...), pulled via the shadcn CLI and
                        adapted onto this app's design tokens/variants.
  components/shared/   composite, app-specific pieces built from ui/
                        (app shell + masthead nav, command menu, page header,
                        empty/error states, court-card, reservation-card,
                        slot picker, charts, ...). Barrel-exported from
                        index.ts alongside ui/.
  pages/
    landing/             marketing home page
    auth/                login, register
    app/                 dashboard, booking flow, open games, chat, teams,
                          community, profile, settings, and the admin panel
                          (app/admin/, one file per tab; venue manager or
                          admin, behind ProtectedRoute)
    courts/               court listing + detail
  lib/
    api.ts               fetch wrapper for the backend, throws ApiError
    auth-context.tsx     AuthProvider / useAuth (JWT in localStorage)
    i18n.tsx              t() + the EN/CS language switcher
    theme.tsx              ThemeProvider / useTheme (light/dark, persisted)
    query-client.ts       TanStack Query client
    format.ts             locale-aware date/time/number formatting (useFormatters)
    queries.ts            shared query hooks (conversations, admin stats, ...)
    slots.ts              booking slot generation (mirrors backend rules, UI hint only)
  locales/                en.ts (source of truth for TranslationKey), cs.ts
  types/                  TypeScript types mirroring the backend's Pydantic schemas
```

For the current, exact file list — this README intentionally doesn't
duplicate it, see [`docs/codebase-map.md`](../docs/codebase-map.md) instead.

Every page is composed from `@/components/shared` — if a page needs a new
piece of UI, add it there first rather than writing one-off markup inline.
Every user-facing string goes through `t()`, with a key in both
`locales/en.ts` and `locales/cs.ts` — see `frontend/CLAUDE.md`'s i18n
section and the `i18n-check` skill.
