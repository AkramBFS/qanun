import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { LocaleProvider } from '../src/i18n/LocaleProvider'
import { CommandPalette, TopBar } from '../src/components/shell/AppShell'

describe('AppShell CommandPalette & TopBar (F6.1)', () => {
  it('filters live corpus texts and opens the selected text in Library', () => {
    const onOpenText = vi.fn()
    const onClose = vi.fn()

    render(
      <LocaleProvider defaultLocale="en">
        <CommandPalette
          open
          onClose={onClose}
          questions={[{ id: 's1', label: 'Rights under Law 90-11', prompt: 'Rights?' }]}
          recents={[{ id: 'r1', title: 'Prior turn' }]}
          texts={[
            { ref_key: 'loi-90-11', title: 'Loi n° 90-11 relative aux relations de travail', kind: 'loi', norm_rank: 2 },
            { ref_key: 'decret-94-09', title: 'Décret exécutif 94-09', kind: 'decret', norm_rank: 3 },
          ]}
          onSelectTurn={vi.fn()}
          onSelectQuestion={vi.fn()}
          onOpenText={onOpenText}
          onSelectPage={vi.fn()}
          onToggleTheme={vi.fn()}
        />
      </LocaleProvider>
    )

    const input = screen.getByPlaceholderText(/Search history/)
    fireEvent.change(input, { target: { value: '94-09' } })
    expect(screen.getByText('Décret exécutif 94-09')).toBeInTheDocument()
    expect(screen.queryByText('Loi n° 90-11 relative aux relations de travail')).not.toBeInTheDocument()

    fireEvent.click(screen.getByText('Décret exécutif 94-09'))
    expect(onOpenText).toHaveBeenCalledWith('decret-94-09')
    expect(onClose).toHaveBeenCalledTimes(1)
  })

  it('displays live API health status inside TopBar more options menu', () => {
    const onRefreshHealth = vi.fn()
    render(
      <LocaleProvider defaultLocale="en">
        <TopBar
          breadcrumbGroup="Questions"
          questionTitle="New question"
          healthStatus="degraded"
          onRefreshHealth={onRefreshHealth}
          onTogglePane={vi.fn()}
        />
      </LocaleProvider>
    )

    fireEvent.click(screen.getByRole('button', { name: 'More options' }))
    expect(screen.getByText('Degraded')).toBeInTheDocument()
    fireEvent.click(screen.getByText('Refresh health check'))
    expect(onRefreshHealth).toHaveBeenCalledTimes(1)
  })
})
