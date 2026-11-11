import { useState, useEffect, useCallback } from 'react'
import {
  LocaleContext,
  translate,
  localized,
  formatLocaleText,
  formatDateIntl,
  formatNumberIntl,
  formatPercentIntl,
} from './index'
import { LEGAL_GLOSSARY } from './glossary'

// @feature F6.1  LocaleProvider - provides instant English/French UI language switching and sets html lang
// @tests   frontend/tests/i18n.test.js
// @demo    npm run dev
export function LocaleProvider({
  initialLocale = 'en',
  defaultLocale = 'en',
  onStorageError,
  children,
}) {
  /**
   * Provides active locale state (`en` default, `fr` selectable), persists choice in
   * `localStorage` under `juri_locale`, syncs `<html lang="...">`, and exposes
   * `t(key, params)`, `localize(value)`, and `pick(value)` helpers.
   *
   * @param {object} props - Component props ({ initialLocale, defaultLocale, onStorageError, children }).
   * @returns {JSX.Element} Context provider wrapping children.
   *
   * Example:
   *   <LocaleProvider defaultLocale="en"><App /></LocaleProvider>
   */
  const [locale, setLocaleState] = useState(() => {
    try {
      const saved = localStorage.getItem('juri_locale')
      if (saved === 'en' || saved === 'fr') return saved
    } catch {
      // Ignore storage access errors
    }
    return initialLocale || defaultLocale || 'en'
  })

  useEffect(() => {
    if (typeof document !== 'undefined') {
      document.documentElement.lang = locale
      document.title = translate(locale, 'app.title')
    }
  }, [locale])

  const setLocale = useCallback(
    (next) => {
      const normalized = next === 'fr' ? 'fr' : 'en'
      setLocaleState(normalized)
      try {
        localStorage.setItem('juri_locale', normalized)
      } catch {
        onStorageError?.()
      }
    },
    [onStorageError]
  )

  const t = useCallback((key, params) => translate(locale, key, params), [locale])
  const localize = useCallback((val) => localized(val, locale), [locale])
  const formatText = useCallback((txt) => formatLocaleText(txt, locale), [locale])
  const formatDate = useCallback((iso) => formatDateIntl(iso, locale), [locale])
  const formatNumber = useCallback(
    (num, opts) => formatNumberIntl(num, locale, opts),
    [locale]
  )
  const formatPercent = useCallback((pct) => formatPercentIntl(pct, locale), [locale])

  return (
    <LocaleContext.Provider
      value={{
        locale,
        setLocale,
        t,
        pick: localize,
        localize,
        formatText,
        formatDate,
        formatNumber,
        formatPercent,
        glossary: LEGAL_GLOSSARY,
      }}
    >
      {children}
    </LocaleContext.Provider>
  )
}
