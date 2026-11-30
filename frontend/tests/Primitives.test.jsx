import { describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import { LocaleProvider } from '../src/i18n/LocaleProvider'
import {
  ConfidenceMeter,
  EmptyState,
  EntityChip,
  ErrorState,
  LoadingState,
  NotAvailableState,
  RankDot,
  StatusPill,
} from '../src/components/primitives/Primitives'

function wrap(ui, locale = 'en') {
  return render(<LocaleProvider initialLocale={locale}>{ui}</LocaleProvider>)
}

describe('Shared primitives and honest states', () => {
  it('renders LoadingState, EmptyState, ErrorState, and NotAvailableState', () => {
    const onRetry = vi.fn()
    const onAction = vi.fn()

    wrap(
      <div>
        <LoadingState label="Loading article..." lines={2} />
        <EmptyState
          title="Nothing here"
          body="Try clearing filters."
          actionLabel="Reset"
          onAction={onAction}
        />
        <ErrorState title="Request failed" body="Server error" onRetry={onRetry} />
        <NotAvailableState feature="F4.5" owner="Moundji" onRetry={onRetry} />
      </div>
    )

    expect(screen.getByText('Loading article...')).toBeInTheDocument()
    expect(screen.getByText('Nothing here')).toBeInTheDocument()
    expect(screen.getByText('Server error')).toBeInTheDocument()
    expect(screen.getByText('Waiting for F4.5 (Moundji)')).toBeInTheDocument()

    fireEvent.click(screen.getByText('Reset'))
    expect(onAction).toHaveBeenCalledTimes(1)
    fireEvent.click(screen.getByText('Retry'))
    expect(onRetry).toHaveBeenCalledTimes(1)
  })

  it('renders RankDot, EntityChip, StatusPill, and ConfidenceMeter', () => {
    wrap(
      <div>
        <RankDot rank={1} />
        <RankDot rank={5} />
        <EntityChip variant="article" label="Art. 33" />
        <StatusPill status="en_vigueur" />
        <ConfidenceMeter level={3} label="Medium" signals={[{ label: 'Margin', value: '0.12' }]} />
      </div>
    )

    expect(screen.getByText('Art. 33')).toBeInTheDocument()
    expect(screen.getByText('In force')).toBeInTheDocument()
    expect(screen.getByText('Medium')).toBeInTheDocument()
  })
})
