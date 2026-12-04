import { createContext, useContext } from 'react'
import enDict from './en.json'
import frDict from './fr.json'
import { LEGAL_GLOSSARY } from './glossary'

export const CATALOGUES = {
  en: enDict,
  fr: frDict,
}

export const SUPPORTED_LOCALES = ['en', 'fr']
export const DEFAULT_LOCALE = 'en'
export const LOCALE_STORAGE_KEY = 'juri_locale'
export const EN_DATE_LOCALE = 'en-GB'
export const FR_DATE_LOCALE = 'fr-FR'
export const RTL_LANGUAGE_CODES = new Set(['ar', 'he', 'fa', 'ur'])

// @feature F6.1  isRtlLanguage - checks whether an ISO language code uses right-to-left script
// @tests   frontend/tests/i18n.test.js
// @demo    npm run dev
export function isRtlLanguage(lang) {
  /**
   * Return true for right-to-left language codes (Arabic, Hebrew, Persian, Urdu), else false.
   *
   * @param {string|null|undefined} lang - ISO-639 / BCP-47 language code.
   * @returns {boolean} True when the language is right-to-left.
   *
   * Example:
   *   isRtlLanguage('ar') // => true
   */
  if (!lang || typeof lang !== 'string') return false
  const base = lang.trim().toLowerCase().split(/[-_]/)[0]
  return RTL_LANGUAGE_CODES.has(base)
}

// @feature F6.1  textDirection - maps an ISO language code to 'rtl' or 'ltr'
// @tests   frontend/tests/i18n.test.js
// @demo    npm run dev
export function textDirection(lang) {
  /**
   * Return 'rtl' for Arabic, Hebrew, Persian, and Urdu, and 'ltr' for all other languages.
   *
   * @param {string|null|undefined} lang - ISO-639 / BCP-47 language code.
   * @returns {'rtl'|'ltr'} HTML dir attribute value.
   *
   * Example:
   *   textDirection('fa') // => 'rtl'
   */
  return isRtlLanguage(lang) ? 'rtl' : 'ltr'
}

// @feature F6.1  formatLocaleText - applies locale-specific punctuation and guillemet spacing
// @tests   tools/tests/test_ui_revision.py
// @demo    npm run dev
export function formatLocaleText(text, locale = 'en') {
  /**
   * Formats a text string according to locale typography conventions:
   * French uses non-breaking spaces before `: ; ? ! %` and inside `« … »`,
   * while English uses tight punctuation without spaces before `: ; ? ! %`.
   *
   * @param {string} text - Input string to format.
   * @param {string} locale - Active locale ('en' or 'fr').
   * @returns {string} Typographically formatted string.
   *
   * Example:
   *   formatLocaleText("Status: active", "en") // => "Status: active"
   */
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

// @feature F6.1  localized - resolves a bilingual fixture value {en, fr} or plain string
// @tests   tools/tests/test_ui_revision.py
// @demo    npm run dev
export function localized(value, locale = 'en') {
  /**
   * Resolves a bilingual fixture field (either a plain string, array, or `{ en, fr }` object)
   * into the active locale value, falling back to English (`en`) when needed.
   * Never returns an `{ en, fr }` object so React children never crash.
   *
   * @param {string|object|null|undefined} value - Plain string or bilingual `{ en, fr }` object.
   * @param {string} locale - Active locale ('en' or 'fr').
   * @returns {string|Array} Localised string or array safe for React rendering.
   *
   * Example:
   *   localized({ en: "Law ‹n›", fr: "Loi ‹n›" }, "en") // => "Law ‹n›"
   */
  if (value === null || value === undefined) return ''
  if (typeof value === 'string') return formatLocaleText(value, locale)
  if (typeof value === 'number' || typeof value === 'boolean') return String(value)
  if (Array.isArray(value)) return value
  if (typeof value === 'object') {
    const picked = value[locale] ?? value.en ?? value.fr ?? ''
    if (Array.isArray(picked)) {
      return picked
    }
    if (typeof picked === 'string') {
      return formatLocaleText(picked, locale)
    }
    return String(picked)
  }
  return String(value)
}

export const pickLocalized = localized

// @feature F6.1  i18n - locale context, t(key, params) translator, Intl formatters, and French/English typography helpers (Sec. 3)
// @tests   frontend/tests/i18n.test.js
// @demo    npm run dev
export function translate(locale, key, params = {}) {
  /**
   * Resolves a translation key in the active locale catalogue (`en` or `fr`),
   * falling back to `en` if a key is missing in `fr`, and interpolating `{param}` tokens.
   *
   * @param {string} locale - Active locale ('en' or 'fr').
   * @param {string} key - Dot-separated translation key.
   * @param {Record<string, string|number>} params - Optional interpolation parameters.
   * @returns {string} Translated string.
   *
   * Example:
   *   translate("en", "composer.placeholder") // => "Ask a question on Algerian labour law…"
   */
  if (!key || typeof key !== 'string') return ''
  const dict = CATALOGUES[locale] || CATALOGUES.en
  let str = dict[key] ?? CATALOGUES.en[key]
  if (str === undefined || typeof str !== 'string') {
    if (import.meta.env?.DEV) {
      console.error(`[i18n] Missing translation key: ${key}`)
    }
    const lastSegment = key.split('.').pop() || key
    str = lastSegment
      .replace(/([A-Z])/g, ' $1')
      .replace(/_/g, ' ')
      .trim()
  }
  if (params && typeof str === 'string') {
    Object.entries(params).forEach(([k, v]) => {
      str = str.replaceAll(`{${k}}`, String(localized(v, locale) ?? ''))
    })
  }
  return str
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
  pick: (val) => localized(val, 'en'),
  localize: (val) => localized(val, 'en'),
  formatText: (txt) => formatLocaleText(txt, 'en'),
  formatDate: (iso) => formatDateIntl(iso, 'en'),
  formatNumber: (num, opts) => formatNumberIntl(num, 'en', opts),
  formatPercent: (pct) => formatPercentIntl(pct, 'en'),
  glossary: LEGAL_GLOSSARY,
})

export function useLocale() {
  return useContext(LocaleContext)
}
