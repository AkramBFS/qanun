import { createContext, useContext } from 'react'
import enDict from './en.json'
import frDict from './fr.json'
import { LEGAL_GLOSSARY } from './glossary'

const DICTIONARIES = {
  en: enDict,
  fr: frDict,
}

export const EN_DATE_LOCALE = 'en-GB'
export const FR_DATE_LOCALE = 'fr-FR'

// @feature F6.1  i18n - locale context, t(key, params) translator, Intl formatters, and French/English typography helpers (Sec. 3)
// @tests   frontend/tests/i18n.test.js
// @demo    npm run dev
export function translate(locale, key, params = {}) {
  const dict = DICTIONARIES[locale] || DICTIONARIES.en
  let str = dict[key] ?? DICTIONARIES.en[key] ?? key
  if (params && typeof str === 'string') {
    Object.entries(params).forEach(([k, v]) => {
      str = str.replaceAll(`{${k}}`, String(v ?? ''))
    })
  }
  return str
}

export function pickLocalized(obj, locale = 'en') {
  if (!obj) return ''
  if (typeof obj === 'string') return obj
  if (typeof obj === 'object' && ('en' in obj || 'fr' in obj)) {
    return obj[locale] ?? obj.en ?? obj.fr ?? ''
  }
  return String(obj)
}

export function formatLocaleText(text, locale = 'en') {
  if (!text || typeof text !== 'string') return text ?? ''
  if (locale === 'fr') {
    return text
      .replace(/\s+([:;!?%])/g, '\u00A0$1')
      .replace(/«\s+/g, '«\u00A0')
      .replace(/\s+»/g, '\u00A0»')
      .replace(/\b(art\.|Art\.|n°|N°|p\.)\s+/g, '$1\u00A0')
  }
  return text
    .replace(/\u00A0([:;!?%])/g, '$1')
    .replace(/\s+([:;!?%])/g, '$1')
    .replace(/\b(art\.|Art\.|No\.|p\.)\s+/g, '$1\u00A0')
}

export function formatDateIntl(isoDateStr, locale = 'en') {
  if (!isoDateStr) return ''
  const parsed = new Date(`${isoDateStr}T00:00:00Z`)
  if (Number.isNaN(parsed.getTime())) return isoDateStr
  const tag = locale === 'fr' ? FR_DATE_LOCALE : EN_DATE_LOCALE
  let formatted = new Intl.DateTimeFormat(tag, {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
    timeZone: 'UTC',
  }).format(parsed)
  if (locale === 'fr' && parsed.getUTCDate() === 1) {
    formatted = formatted.replace(/^1\s/, '1er\u00A0')
  }
  return formatted
}

export function formatNumberIntl(value, locale = 'en', options = {}) {
  if (value === null || value === undefined || value === '') return '—'
  const num = Number(value)
  if (Number.isNaN(num)) return String(value)
  const tag = locale === 'fr' ? FR_DATE_LOCALE : EN_DATE_LOCALE
  return new Intl.NumberFormat(tag, options).format(num)
}

export function formatPercentIntl(pctValue, locale = 'en') {
  const num = Number(pctValue)
  if (Number.isNaN(num)) return String(pctValue)
  return locale === 'fr' ? `${num}\u00A0%` : `${num}%`
}

export function detectPersonalData(input) {
  if (!input) return false
  const emailRegex = /\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b/
  const phoneRegex = /\b(?:0[567]\d{8}|\+213\s?\d{8,9})\b/
  const longIdRegex = /\b\d{12,18}\b/
  return emailRegex.test(input) || phoneRegex.test(input) || longIdRegex.test(input)
}

export function detectYearInQuestion(input) {
  if (!input) return null
  const match = input.match(/\b(19\d{2}|20\d{2})\b/)
  if (!match) return null
  const year = parseInt(match[1], 10)
  return {
    year,
    invalidFuture: year > 2026,
    before1962: year < 1962,
  }
}

export const LocaleContext = createContext({
  locale: 'en',
  setLocale: () => {},
  t: (key, params) => translate('en', key, params),
  pick: (val) => pickLocalized(val, 'en'),
  formatText: (txt) => formatLocaleText(txt, 'en'),
  formatDate: (iso) => formatDateIntl(iso, 'en'),
  formatNumber: (num, opts) => formatNumberIntl(num, 'en', opts),
  formatPercent: (pct) => formatPercentIntl(pct, 'en'),
  glossary: LEGAL_GLOSSARY,
})

export function useLocale() {
  return useContext(LocaleContext)
}
