import React from 'react'
import { describe, it, expect, beforeEach } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import {
  CATALOGUES,
  translate,
  localized,
  formatLocaleText,
  formatDateIntl,
  formatNumberIntl,
  formatPercentIntl,
  detectPersonalData,
  detectYearInQuestion,
  isRtlLanguage,
  textDirection,
  useLocale,
} from '../src/i18n'
import { LEGAL_GLOSSARY } from '../src/i18n/glossary'
import { LocaleProvider } from '../src/i18n/LocaleProvider'

function LocaleProbe() {
  const { locale, setLocale, t } = useLocale()
  return React.createElement(
    'div',
    null,
    React.createElement('span', { 'data-testid': 'locale-val' }, locale),
    React.createElement('span', { 'data-testid': 'ask-title' }, t('nav.newQuestion')),
    React.createElement(
      'button',
      { type: 'button', onClick: () => setLocale('fr') },
      'Switch FR'
    )
  )
}

describe('i18n catalogues, formatters, glossary, and LocaleProvider (F6.1)', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it('keeps EN and FR catalogues with identical keys and non-empty strings', () => {
    const enKeys = Object.keys(CATALOGUES.en).sort()
    const frKeys = Object.keys(CATALOGUES.fr).sort()
    expect(enKeys).toEqual(frKeys)
    for (const k of enKeys) {
      expect(typeof CATALOGUES.en[k]).toBe('string')
      expect(CATALOGUES.en[k].trim().length).toBeGreaterThan(0)
      expect(typeof CATALOGUES.fr[k]).toBe('string')
      expect(CATALOGUES.fr[k].trim().length).toBeGreaterThan(0)
    }
  })

  it('interpolates parameters and formats FR/EN punctuation cleanly', () => {
    expect(translate('en', 'review.itemIdLabel', { id: 42 })).toBe('Item #42')
    expect(translate('fr', 'review.itemIdLabel', { id: 42 })).toBe('Élément #42')
    expect(formatLocaleText('Status : ok', 'fr')).toBe('Status\u00A0: ok')
    expect(formatLocaleText('Status : ok', 'en')).toBe('Status: ok')
    expect(localized({ en: 'English label', fr: 'Libellé français' }, 'fr')).toBe(
      'Libellé français'
    )
    expect(formatDateIntl('1990-04-21', 'en')).toContain('1990')
    expect(formatNumberIntl(1234, 'en')).toBe('1,234')
    expect(formatPercentIntl(85, 'en')).toBe('85%')
  })

  it('detects personal data (E22) and out-of-range years without false positives', () => {
    expect(detectPersonalData('Please check user@example.com for details')).toBe(true)
    expect(detectPersonalData('Call me on 0551234567')).toBe(true)
    expect(detectPersonalData('NIN 12345678901234')).toBe(true)
    expect(detectPersonalData('Quelle est la durée légale de la période d’essai ?')).toBe(false)

    expect(detectYearInQuestion('According to the 1955 decree')).toEqual({
      year: 1955,
      invalidFuture: false,
      before1962: true,
    })
    expect(detectYearInQuestion('In 2030 will rules change?')).toEqual({
      year: 2030,
      invalidFuture: true,
      before1962: false,
    })
    expect(detectYearInQuestion('Loi 90-11 of 1990')).toEqual({
      year: 1990,
      invalidFuture: false,
      before1962: false,
    })
  })

  it('exposes core Algerian legal hierarchy terms in LEGAL_GLOSSARY and switches locale live', () => {
    expect(LEGAL_GLOSSARY.loi).toBeTruthy()
    expect(LEGAL_GLOSSARY.decret).toBeTruthy()
    expect(LEGAL_GLOSSARY.circulaire).toBeTruthy()

    render(
      React.createElement(
        LocaleProvider,
        { defaultLocale: 'en' },
        React.createElement(LocaleProbe)
      )
    )

    expect(screen.getByTestId('locale-val')).toHaveTextContent('en')
    expect(screen.getByTestId('ask-title')).toHaveTextContent('New question')
    expect(document.documentElement.lang).toBe('en')

    fireEvent.click(screen.getByRole('button', { name: 'Switch FR' }))
    expect(screen.getByTestId('locale-val')).toHaveTextContent('fr')
    expect(screen.getByTestId('ask-title')).toHaveTextContent('Nouvelle question')
    expect(document.documentElement.lang).toBe('fr')
  })

  it('classifies RTL and LTR language codes independently of UI locale', () => {
    for (const code of ['ar', 'he', 'fa', 'ur', 'ar-DZ', 'AR_dz']) {
      expect(isRtlLanguage(code)).toBe(true)
      expect(textDirection(code)).toBe('rtl')
    }
    for (const code of ['fr', 'en', 'es', 'de', 'zh', 'fr-FR', '', null, undefined]) {
      expect(isRtlLanguage(code)).toBe(false)
      expect(textDirection(code)).toBe('ltr')
    }
  })
})
