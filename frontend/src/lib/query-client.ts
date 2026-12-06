/** The app-wide TanStack Query client (provided in `main.tsx`). */
import { QueryClient } from "@tanstack/react-query"

/** Shared query cache. Defaults: one retry on failure, and no refetch on
 * window focus — pages that need fresh data set `refetchInterval` or
 * invalidate after a mutation instead. */
export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
})
