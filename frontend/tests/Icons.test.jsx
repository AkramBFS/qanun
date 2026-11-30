import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { Icon } from '../src/components/primitives/Icons'

const ICON_NAMES = [
  'brand',
  'new-question',
  'search',
  'library',
  'graph',
  'collect',
  'review',
  'eval',
  'under-hood',
  'time-machine',
  'redline',
  'source-page',
  'seal-verified',
  'warning',
  'dots',
]

describe('Icons (F6.1)', () => {
  it('renders bespoke inline SVGs across all core icon names and sizes', () => {
    for (const name of ICON_NAMES) {
      const { container, unmount } = render(<Icon name={name} size={24} />)
      const svg = container.querySelector('svg')
      expect(svg).toBeInTheDocument()
      expect(svg).toHaveAttribute('width', '24')
      expect(svg).toHaveAttribute('height', '24')
      expect(svg).toHaveAttribute('aria-hidden', 'true')
      unmount()
    }
  })

  it('sets role="img" and title element when accessible title is provided', () => {
    render(<Icon name="seal-verified" filled title="Verified citation" />)
    const img = screen.getByRole('img', { name: 'Verified citation' })
    expect(img).toBeInTheDocument()
    expect(img).not.toHaveAttribute('aria-hidden')
  })

  it('falls back gracefully for an unknown icon name', () => {
    const { container } = render(<Icon name="non-existent-icon" />)
    expect(container.querySelector('svg')).toBeInTheDocument()
  })
})
