import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { LocaleProvider } from '../src/i18n/LocaleProvider'
import { AnswerSheet } from '../src/components/turn/AnswerSheet'

const sampleTurn = {
  id: 'turn-1',
  user_prompt: 'Congé annuel payé ?',
  piiWarning: true,
  piiCategories: ['email'],
  hasSuperseded: true,
  work_log: { total_duration: '420 ms' },
  retrievedByRef: {
    'loi-90-11#39': { norm_rank: 2 },
  },
  rawAnswer: {
    question: 'Congé annuel payé ?',
    language: 'fr',
    status: 'answered',
    confidence: 'high',
    short_answer: 'Tout travailleur a droit à un congé annuel rémunéré.',
    explanation: 'Ce droit est posé par la loi 90-11.\n\nDes modalités s’appliquent.',
    claims: [
      {
        sentence: 'Tout travailleur a droit à un congé annuel rémunéré.',
        ref: 'loi-90-11#39',
        quote: 'Tout travailleur a droit à un congé annuel rémunéré par l’employeur.',
        version_id: 14,
        verified: true,
        failed_checks: [],
      },
    ],
    cited_articles: [
      {
        ref: 'loi-90-11#39',
        version_id: 14,
        language: 'fr',
        text: 'Tout travailleur a droit à un congé annuel rémunéré par l’employeur.',
        valid_from: '1990-04-25',
        valid_to: '1997-01-11',
        superseded: true,
        pdf_page: 488,
      },
    ],
    confidence_reasons: ['All claims passed deterministic verification'],
    limitations: ['Information only, does not replace a lawyer.'],
    derivation: [],
    verification: {
      passed: true,
      attempt: 1,
      failures: [],
      checks: [
        { name: 'claim_quote_in_text', passed: true, detail: 'ok', claim_index: 0 },
        { name: 'date_in_range', passed: true, detail: 'ok', claim_index: 0 },
      ],
    },
    retrieved: [{ ref: 'loi-90-11#39', norm_rank: 2 }],
  },
}

describe('AnswerSheet (F5.5)', () => {
  it('renders four-part answer, E22/superseded banners, and clickable claim/citation actions', () => {
    const onOpenPaneTab = vi.fn()
    render(
      <LocaleProvider defaultLocale="en">
        <AnswerSheet turn={sampleTurn} onOpenPaneTab={onOpenPaneTab} />
      </LocaleProvider>
    )

    expect(screen.getByText(/Personal data notice \(E22\)/)).toBeInTheDocument()
    expect(screen.getByText(/Superseded or historical text cited/)).toBeInTheDocument()
    expect(screen.getByText('Verified · 2/2')).toBeInTheDocument()
    expect(screen.getByText('High')).toBeInTheDocument()
    expect(screen.getByText(/Information only, does not replace a lawyer/)).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: /Claim 1:/ }))
    expect(onOpenPaneTab).toHaveBeenCalledWith('citation', {
      ref: 'loi-90-11#39',
      versionId: 14,
      highlightQuote: 'Tout travailleur a droit à un congé annuel rémunéré par l’employeur.',
      claimMarker: 1,
    })

    fireEvent.click(screen.getByText('Inspect timeline →'))
    expect(onOpenPaneTab).toHaveBeenCalledWith('timemachine', {
      ref: 'loi-90-11#39',
      versionId: 14,
    })
  })

  it.each([
    ['ar', 'للعامل الحق في عطلة سنوية مدفوعة الأجر.'],
    ['he', 'לעובד יש זכות לחופשה שנתית בתשלום.'],
    ['fa', 'کارگر حق مرخصی سالانه با حقوق دارد.'],
    ['ur', 'مزدور کو سالانہ تنخواہ کے ساتھ چھٹی کا حق حاصل ہے۔'],
  ])(
    'renders %s prose RTL even under an English UI while keeping French quotes LTR',
    (langCode, rtlText) => {
      const rtlTurn = {
        ...sampleTurn,
        id: `turn-${langCode}`,
        user_prompt: rtlText,
        rawAnswer: {
          ...sampleTurn.rawAnswer,
          language: langCode,
          short_answer: rtlText,
          explanation: rtlText,
          claims: [
            {
              ...sampleTurn.rawAnswer.claims[0],
              sentence: rtlText,
            },
          ],
          cited_articles: [
            {
              ...sampleTurn.rawAnswer.cited_articles[0],
              language: 'fr',
            },
          ],
        },
      }
      const { container } = render(
        <LocaleProvider defaultLocale="en">
          <AnswerSheet turn={rtlTurn} onOpenPaneTab={vi.fn()} />
        </LocaleProvider>
      )

      const shortProse = screen.getByTestId('answer-short-prose')
      expect(shortProse).toHaveAttribute('dir', 'rtl')
      expect(shortProse).toHaveAttribute('lang', langCode)

      const expProse = screen.getByTestId('answer-explanation-prose')
      expect(expProse).toHaveAttribute('dir', 'rtl')
      expect(expProse).toHaveAttribute('lang', langCode)

      const quoteBlock = screen.getByTestId('cited-article-quote')
      expect(quoteBlock).toHaveAttribute('dir', 'ltr')
      expect(quoteBlock).toHaveAttribute('lang', 'fr')

      // Claim marker and article references are isolated in <bdi dir="ltr">
      const ltrBdis = container.querySelectorAll('bdi[dir="ltr"]')
      expect(ltrBdis.length).toBeGreaterThanOrEqual(2)
    }
  )
})
