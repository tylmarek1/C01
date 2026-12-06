/** UI translations (EN/CS): language state, `t()` lookup with `{var}`
 * interpolation and ICU-style plurals. The language persists in
 * `localStorage` (`courtly.lang`); keys come from `locales/en.ts`. */
import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react"

import cs from "@/locales/cs"
import en, { type TranslationKey } from "@/locales/en"

export type { TranslationKey }

/** Supported UI languages. */
export type Lang = "en" | "cs"
/** Translation dictionaries per language; `en` is also the fallback. */
const DICTIONARIES: Record<Lang, Record<TranslationKey, string>> = { en, cs }
const STORAGE_KEY = "courtly.lang"

/** ICU-style plural subset: `{count, plural, one {# spot} few {# místa} other {# míst}}`.
 * Categories come from `Intl.PluralRules` for the active language (Czech needs
 * one/few/other, English one/other); `#` becomes the number. Branches can't nest. */
const PLURAL_PATTERN = /\{(\w+), plural,((?:\s*\w+ \{[^{}]*\})+)\s*\}/g
/** One `category {text}` branch inside a plural block. */
const PLURAL_BRANCH = /(\w+) \{([^{}]*)\}/g

/** Resolves every `{name, plural, ...}` block in `text` using `vars[name]`;
 * a block whose variable is missing/non-numeric, or with no matching nor
 * `other` branch, is left untouched. */
function formatPlurals(text: string, vars: Record<string, string | number>, rules: Intl.PluralRules) {
  return text.replace(PLURAL_PATTERN, (match, name: string, body: string) => {
    const value = Number(vars[name])
    if (!(name in vars) || Number.isNaN(value)) return match
    const branches = new Map(Array.from(body.matchAll(PLURAL_BRANCH), ([, category, branch]) => [category, branch]))
    const branch = branches.get(rules.select(value)) ?? branches.get("other")
    return branch === undefined ? match : branch.replaceAll("#", String(value))
  })
}

/** The saved language, else Czech when the browser language starts with `cs`, else English. */
function detectInitialLang(): Lang {
  try {
    const stored = localStorage.getItem(STORAGE_KEY)
    if (stored === "en" || stored === "cs") return stored
  } catch {
    // localStorage unavailable (private mode, etc.) — fall through to browser detection.
  }
  return navigator.language.toLowerCase().startsWith("cs") ? "cs" : "en"
}

/** What `useTranslation()` returns. */
interface I18nContextValue {
  lang: Lang
  setLang: (lang: Lang) => void
  /** Translates `key` (falling back to English, then to the key itself), then
   * resolves plurals and replaces `{name}` placeholders from `vars`. */
  t: (key: TranslationKey, vars?: Record<string, string | number>) => string
}

const I18nContext = createContext<I18nContextValue | null>(null)

/** Provides {@link useTranslation}; `setLang` persists the choice (best effort). */
export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(detectInitialLang)

  const setLang = useCallback((next: Lang) => {
    try {
      localStorage.setItem(STORAGE_KEY, next)
    } catch {
      // ignore — language just won't persist across reloads
    }
    setLangState(next)
  }, [])

  const pluralRules = useMemo(() => new Intl.PluralRules(lang), [lang])

  const t = useCallback(
    (key: TranslationKey, vars?: Record<string, string | number>) => {
      let text = DICTIONARIES[lang][key] ?? DICTIONARIES.en[key] ?? key
      if (vars) {
        text = formatPlurals(text, vars, pluralRules)
        for (const [name, value] of Object.entries(vars)) {
          text = text.replaceAll(`{${name}}`, String(value))
        }
      }
      return text
    },
    [lang, pluralRules],
  )

  const value = useMemo(() => ({ lang, setLang, t }), [lang, setLang, t])

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>
}

/** Current language, `setLang` and the `t()` translator. Throws outside {@link I18nProvider}. */
export function useTranslation() {
  const context = useContext(I18nContext)
  if (!context) throw new Error("useTranslation must be used within an I18nProvider")
  return context
}
