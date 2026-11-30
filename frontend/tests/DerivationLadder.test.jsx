import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { LocaleProvider } from '../src/i18n/LocaleProvider'
import { ResultTile, DerivationLadder } from '../src/components/turn/DerivationLadder'

describe('DerivationLadder & ResultTile (F5.4)', () => {
  it('renders backend DerivationStep[] across all four tiers and opens cited article', () => {
    const onOpenCitation = vi.fn()
    const steps = [
      {
        kind: 'fact',
        label: 'Declared seniority',
        detail: 'Extracted from question',
        inputs: { years: '3' },
      },
      {
        kind: 'rule',
        label: 'Trial period rule',
        detail: 'Applies to executive contracts',
        rule_id: 'R-90-11-18',
        article_ref: 'loi-90-11#18',
        output: 'eligible',
      },
      {
        kind: 'computation',
        label: 'Base duration calculation',
        detail: 'Months applied',
        output: '6 months',
      },
      {
        kind: 'result',
        label: 'Maximum trial period',
        detail: 'Computed deterministically',
        output: '6 months',
        article_ref: 'loi-90-11#18',
      },
    ]

    render(
      <LocaleProvider defaultLocale="en">
        <div>
          <ResultTile resultTile={steps[3]} onOpenCitation={onOpenCitation} />
          <DerivationLadder derivation={steps} onOpenCitation={onOpenCitation} />
        </div>
      </LocaleProvider>
    )

    expect(screen.getByText('1 · Facts used')).toBeInTheDocument()
    expect(screen.getByText('R-90-11-18')).toBeInTheDocument()
    expect(screen.getAllByText('6 months').length).toBeGreaterThanOrEqual(2)
    fireEvent.click(screen.getAllByText('Loi 90-11 · art. 18')[0])
    expect(onOpenCitation).toHaveBeenCalledWith('loi-90-11#18')
  })
})
