import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { LocaleProvider } from '../src/i18n/LocaleProvider'
import { AskSurface } from '../src/components/ask/AskSurface'

describe('AskSurface (F6.1)', () => {
  it('renders empty state with starter questions and triggers selection', () => {
    const onSelectDemoQuestion = vi.fn()
    render(
      <LocaleProvider defaultLocale="en">
        <AskSurface
          activeTurns={[]}
          composerValue=""
          onComposerChange={vi.fn()}
          onSubmitQuestion={vi.fn()}
          retainedDate="today"
          onDateChange={vi.fn()}
          onScopeChange={vi.fn()}
          demoQuestions={[
            {
              id: 's1',
              label: 'Direct question',
              prompt: 'What are workers rights under Law 90-11?',
              primary: true,
            },
          ]}
          onSelectDemoQuestion={onSelectDemoQuestion}
        />
      </LocaleProvider>
    )
    expect(screen.getByText('“What do the texts say?”')).toBeInTheDocument()
    fireEvent.click(screen.getByText('What are workers rights under Law 90-11?'))
    expect(onSelectDemoQuestion).toHaveBeenCalledTimes(1)
  })

  it('renders maintenance (E24) and empty corpus states honestly', () => {
    const { rerender } = render(
      <LocaleProvider defaultLocale="en">
        <AskSurface
          maintenanceMode
          activeTurns={[]}
          composerValue=""
          onComposerChange={vi.fn()}
          onSubmitQuestion={vi.fn()}
          onDateChange={vi.fn()}
          onScopeChange={vi.fn()}
        />
      </LocaleProvider>
    )
    expect(screen.getByText('Maintenance in progress (E24)')).toBeInTheDocument()
    expect(screen.getByLabelText('Legal question composer')).toBeDisabled()

    const onOpenPage = vi.fn()
    rerender(
      <LocaleProvider defaultLocale="en">
        <AskSurface
          corpusEmptyMode
          activeTurns={[]}
          composerValue=""
          onComposerChange={vi.fn()}
          onSubmitQuestion={vi.fn()}
          onDateChange={vi.fn()}
          onScopeChange={vi.fn()}
          onOpenPage={onOpenPage}
        />
      </LocaleProvider>
    )
    expect(screen.getByText('The corpus is empty.')).toBeInTheDocument()
    fireEvent.click(screen.getByText('Open Collect workshop →'))
    expect(onOpenPage).toHaveBeenCalledWith('collecte')
  })

  it('shows pending question and loading indicator when isRunning is true', () => {
    render(
      <LocaleProvider defaultLocale="en">
        <AskSurface
          activeTurns={[]}
          isRunning
          pendingQuestion="Quelle est la durée du préavis ?"
          composerValue=""
          onComposerChange={vi.fn()}
          onSubmitQuestion={vi.fn()}
          onDateChange={vi.fn()}
          onScopeChange={vi.fn()}
          renderTurn={() => null}
        />
      </LocaleProvider>
    )
    expect(screen.getByText('Quelle est la durée du préavis ?')).toBeInTheDocument()
    expect(
      screen.getByText(/Analyzing question, retrieving articles in force/)
    ).toBeInTheDocument()
  })
})
