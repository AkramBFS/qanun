import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { LocaleProvider } from '../src/i18n/LocaleProvider'
import {
  ClarificationCard,
  RefusalCard,
  RetrievalOnlyTurn,
  UnsupportedLanguageCard,
  TurnErrorCard,
} from '../src/components/turn/TurnOutcomes'

describe('TurnOutcomes (F5.4, F5.6, F4.3, F6.1)', () => {
  it('renders RefusalCard (UC10) with backend reason and closest articles', () => {
    const onOpenCitation = vi.fn()
    render(
      <LocaleProvider defaultLocale="en">
        <RefusalCard
          answer={{
            short_answer: 'This corpus covers only Algerian labour law.',
            refusal_reason: 'out_of_scope_jurisdiction',
            closest_articles: [
              {
                ref: 'loi-90-11#1',
                version_id: 1,
                norm_rank: 2,
                score: 0.412,
                language: 'fr',
                snippet: 'La présente loi régit les relations de travail.',
              },
            ],
          }}
          onOpenCitation={onOpenCitation}
          onReformulate={vi.fn()}
        />
      </LocaleProvider>
    )
    expect(screen.getByText('VERIFIED ABSTENTION (UC10)')).toBeInTheDocument()
    expect(screen.getByText(/out_of_scope_jurisdiction/)).toBeInTheDocument()
    expect(screen.getByText(/0.412/)).toBeInTheDocument()
    fireEvent.click(screen.getByText('art. 1'))
    expect(onOpenCitation).toHaveBeenCalledWith('loi-90-11#1', 1)
  })

  it('renders RetrievalOnlyTurn (E12) and triggers retry and citation inspect', () => {
    const onOpenCitation = vi.fn()
    const onRetry = vi.fn()
    render(
      <LocaleProvider defaultLocale="en">
        <RetrievalOnlyTurn
          articles={[
            {
              ref: 'loi-90-11#15',
              version_id: 2,
              norm_rank: 2,
              found_by: ['bm25', 'dense'],
              snippet: 'Tout contrat de travail est conclu...',
            },
          ]}
          onOpenCitation={onOpenCitation}
          onRetry={onRetry}
        />
      </LocaleProvider>
    )
    expect(
      screen.getByText(/Drafting engine unavailable — showing retrieved texts only \(E12\)/)
    ).toBeInTheDocument()
    fireEvent.click(screen.getByText('Retry full pipeline'))
    expect(onRetry).toHaveBeenCalledTimes(1)
    fireEvent.click(screen.getByText('Open article'))
    expect(onOpenCitation).toHaveBeenCalledWith('loi-90-11#15', 2)
  })

  it('renders ClarificationCard (E17) and submits free-text clarification', () => {
    const onSubmitClarification = vi.fn()
    render(
      <LocaleProvider defaultLocale="en">
        <ClarificationCard
          clarificationQuestion="Quelle est la durée d'ancienneté du salarié ?"
          onSubmitClarification={onSubmitClarification}
        />
      </LocaleProvider>
    )
    const input = screen.getByPlaceholderText(/Type the requested detail/)
    fireEvent.change(input, { target: { value: '5 ans' } })
    fireEvent.click(screen.getByText('Continue'))
    expect(onSubmitClarification).toHaveBeenCalledWith({ freeText: '5 ans' })
  })

  it('renders UnsupportedLanguageCard (E19) and TurnErrorCard', () => {
    const onRetry = vi.fn()
    render(
      <LocaleProvider defaultLocale="en">
        <div>
          <UnsupportedLanguageCard detail="Unsupported language code" onReformulate={vi.fn()} />
          <TurnErrorCard message="Database busy" onRetry={onRetry} />
        </div>
      </LocaleProvider>
    )
    expect(screen.getByText('Unsupported language (E19)')).toBeInTheDocument()
    expect(screen.getByText('Database busy')).toBeInTheDocument()
    fireEvent.click(screen.getByText('Retry'))
    expect(onRetry).toHaveBeenCalledTimes(1)
  })
})
