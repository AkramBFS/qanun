import { useState, useEffect, useCallback } from 'react'
import {
  LocaleContext,
  translate,
  pickLocalized,
  formatLocaleText,
  formatDateIntl,
  formatNumberIntl,
  formatPercentIntl,
} from './index'
import { LEGAL_GLOSSARY } from './glossary'

// @feature F6.1  LocaleProvider - provides instant English/French UI language switching and sets html lang
// @tests   frontend/tests/i18n.test.js
// @demo    npm run dev
export function LocaleProvider({ initialLocale = 'en', onStorageError, children }) {
  const [locale, setLocaleState] = useState(initialLocale)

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
  const pick = useCallback((val) => pickLocalized(val, locale), [locale])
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
        pick,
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
