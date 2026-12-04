import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { LocaleProvider } from '../src/i18n/LocaleProvider'
import { GraphePage } from '../src/components/pages/GraphePage'

describe('GraphePage (F6.4)', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
  })

  it('shows honest 501 NotAvailableState when GET /api/graph returns 501 (waiting for F4.5)', async () => {
    globalThis.fetch = vi.fn(async () => ({
      ok: false,
      status: 501,
      statusText: 'Not Implemented',
      headers: new Headers(),
      json: async () => ({
        detail: {
          status: 'not_available_yet',
          feature: 'F4.5',
          owner: 'Moundji',
          message: 'Graph endpoint awaits F4.5 graph module',
        },
      }),
    }))

    render(
      <LocaleProvider defaultLocale="en">
        <GraphePage onOpenBibliotheque={vi.fn()} />
      </LocaleProvider>
    )

    await waitFor(() => {
      expect(screen.getByText('Waiting for F4.5 (Moundji)')).toBeInTheDocument()
    })
    expect(screen.getByText('Not available yet')).toBeInTheDocument()
  })

  it('mounts Cytoscape graph on 200 GraphData, filters relations, and opens Library', async () => {
    const onOpenBibliotheque = vi.fn()
    globalThis.fetch = vi.fn(async () => ({
      ok: true,
      status: 200,
      headers: new Headers(),
      json: async () => ({
        nodes: [
          {
            id: 'loi-90-11',
            label: 'Loi 90-11',
            kind: 'loi',
            norm_rank: 2,
            is_stub: false,
          },
          {
            id: 'ordonnance-97-03',
            label: 'Ordonnance 97-03',
            kind: 'ordonnance',
            norm_rank: 2,
            is_stub: true,
          },
        ],
        edges: [
          {
            source: 'ordonnance-97-03',
            target: 'loi-90-11',
            relation_type: 'modifies',
            status: 'verified',
            effective_date: '1997-01-11',
          },
        ],
      }),
    }))

    render(
      <LocaleProvider defaultLocale="en">
        <GraphePage onOpenBibliotheque={onOpenBibliotheque} />
      </LocaleProvider>
    )

    await waitFor(() => {
      expect(screen.getByTestId('cytoscape-graph-canvas')).toBeInTheDocument()
    })
    expect(screen.getByText('CONNECTED RELATIONS (1)')).toBeInTheDocument()

    // Toggle off 'modifies' relation
    fireEvent.click(screen.getByRole('button', { name: 'modifies' }))
    expect(screen.getByText('CONNECTED RELATIONS (0)')).toBeInTheDocument()

    // Ensure at most 6 relation type filters are rendered (matches schema's 5 types)
    const relButtons = ['modifies', 'abrogates', 'completes', 'applies', 'cites'].map((name) =>
      screen.getByRole('button', { name })
    )
    expect(relButtons).toHaveLength(5)
    expect(screen.queryByRole('button', { name: 'refers_to' })).not.toBeInTheDocument()

    // Navigate to Library
    fireEvent.click(screen.getByText('Open in Library →'))
    expect(onOpenBibliotheque).toHaveBeenCalledWith('loi-90-11')
  })
})
