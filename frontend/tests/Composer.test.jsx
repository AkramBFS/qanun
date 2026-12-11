import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { LocaleProvider } from '../src/i18n/LocaleProvider'
import { Composer } from '../src/components/ask/AskSurface'

function renderComposer(props = {}) {
  const defaults = {
    value: '',
    onChange: vi.fn(),
    onSubmit: vi.fn(),
    isRunning: false,
    onStop: vi.fn(),
    retainedDate: 'today',
    onDateChange: vi.fn(),
    scopeText: null,
    onScopeChange: vi.fn(),
    corpusTexts: [
      { ref_key: 'loi-90-11', title: 'Loi 90-11', kind: 'loi', norm_rank: 2 },
    ],
  }
  const merged = { ...defaults, ...props }
  render(
    <LocaleProvider defaultLocale="en">
      <Composer {...merged} />
    </LocaleProvider>
  )
  return merged
}

describe('Composer (F6.1)', () => {
  it('supports up to 2000 characters and blocks submission above 2000', () => {
    const long1900 = 'a'.repeat(1900)
    const { onSubmit } = renderComposer({ value: long1900 })
    expect(screen.getByText('1900/2000')).toBeInTheDocument()
    const sendBtn = screen.getByRole('button', { name: 'Send question' })
    expect(sendBtn).not.toBeDisabled()
    fireEvent.click(sendBtn)
    expect(onSubmit).toHaveBeenCalledTimes(1)

    const tooLong = 'a'.repeat(2005)
    renderComposer({ value: tooLong })
    const sendBtns = screen.getAllByRole('button', { name: 'Send question' })
    expect(sendBtns[1]).toBeDisabled()
    expect(screen.getByText(/Question too long/)).toBeInTheDocument()
  })

  it('shows non-blocking E22 personal data warning when email is typed', () => {
    renderComposer({ value: 'Contact me at user@example.com about leave' })
    expect(screen.getByText(/Avoid entering personal data/)).toBeInTheDocument()
    const sendBtn = screen.getByRole('button', { name: 'Send question' })
    expect(sendBtn).not.toBeDisabled()
  })

  it('renders inline E23 validation error banner and dismisses it on request', () => {
    const onClearValidationError = vi.fn()
    renderComposer({
      value: '?',
      validationError: 'Question too short',
      onClearValidationError,
    })
    expect(screen.getByRole('alert')).toHaveTextContent('Question too short')
    fireEvent.click(screen.getByText('Dismiss warning'))
    expect(onClearValidationError).toHaveBeenCalledTimes(1)
  })

  it('accepts any language or script without client-side warning or blocking', () => {
    const { onSubmit } = renderComposer({
      value: '労働契約の年次有給休暇について教えてください',
    })
    expect(screen.queryByText(/Unsupported language/i)).not.toBeInTheDocument()
    const sendBtn = screen.getByRole('button', { name: 'Send question' })
    expect(sendBtn).not.toBeDisabled()
    fireEvent.click(sendBtn)
    expect(onSubmit).toHaveBeenCalledTimes(1)
  })

  it('validates YYYY and YYYY-MM-DD in Date popover (E18)', () => {
    const { onDateChange } = renderComposer({ value: 'Rights' })
    fireEvent.click(screen.getByRole('button', { name: /Date:/ }))
    const input = screen.getByPlaceholderText('1993-03-12')

    fireEvent.change(input, { target: { value: '1950' } })
    fireEvent.click(screen.getByText('Apply'))
    expect(screen.getByText(/earlier than corpus texts/i)).toBeInTheDocument()

    fireEvent.change(input, { target: { value: '2099' } })
    fireEvent.click(screen.getByText('Apply'))
    expect(screen.getByText(/Future dates are not supported/i)).toBeInTheDocument()

    fireEvent.change(input, { target: { value: '1993-03-12' } })
    fireEvent.click(screen.getByText('Apply'))
    expect(onDateChange).toHaveBeenCalledWith('1993-03-12')
  })

  it('populates @ mention menu from live corpus texts', () => {
    const onChange = vi.fn()
    const onScopeChange = vi.fn()
    renderComposer({ value: '@', onChange, onScopeChange })
    fireEvent.change(screen.getByLabelText('Legal question composer'), {
      target: { value: 'Check @' },
    })
    expect(screen.getByText('Loi 90-11')).toBeInTheDocument()
    fireEvent.click(screen.getByText('Loi 90-11'))
    expect(onScopeChange).toHaveBeenCalledWith('Loi 90-11')
  })

  it('exposes explicit reply language selector (Auto/FR/AR/EN)', () => {
    const onReplyLanguageChange = vi.fn()
    renderComposer({ replyLanguage: null, onReplyLanguageChange })
    const select = screen.getByLabelText('Reply language')
    fireEvent.change(select, { target: { value: 'ar' } })
    expect(onReplyLanguageChange).toHaveBeenCalledWith('ar')
    fireEvent.change(select, { target: { value: '' } })
    expect(onReplyLanguageChange).toHaveBeenCalledWith(null)
  })
})
