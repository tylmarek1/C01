/** Browser entry point: mounts <App> into `#root` inside the global providers.
 * Order matters — i18n sits inside the router, auth inside i18n and the query
 * client, so every page can use routing, `t()`, `useAuth()` and queries. */
import { StrictMode } from "react"
import { createRoot } from "react-dom/client"
import { QueryClientProvider } from "@tanstack/react-query"
import { BrowserRouter } from "react-router-dom"

import App from "@/App.tsx"
import { Toaster } from "@/components/ui/sonner"
import { TooltipProvider } from "@/components/ui/tooltip"
import { AuthProvider } from "@/lib/auth-context"
import { I18nProvider } from "@/lib/i18n"
import { queryClient } from "@/lib/query-client"
import { ThemeProvider } from "@/lib/theme"
import "@/index.css"

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <ThemeProvider>
      <QueryClientProvider client={queryClient}>
        <BrowserRouter>
          <I18nProvider>
            <AuthProvider>
              <TooltipProvider>
                <App />
                <Toaster position="bottom-right" />
              </TooltipProvider>
            </AuthProvider>
          </I18nProvider>
        </BrowserRouter>
      </QueryClientProvider>
    </ThemeProvider>
  </StrictMode>,
)
