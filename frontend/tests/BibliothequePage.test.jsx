import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { LocaleProvider } from '../src/i18n/LocaleProvider'
import { BibliothequePage } from '../src/components/pages/BibliothequePage'

describe('BibliothequePage (F3.3)', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
  })

  it('loads real texts from GET /api/texts, filters, and opens the 3-column reader', async () => {
    const onOpenPaneTab = vi.fn()
    globalThis.fetch = vi.fn(async (url) => {
      const s = String(url)
      if (s.startsWith('/api/texts?')) {
        return {
          ok: true,
          status: 200,
          headers: new Headers(),
          json: async () => ({
            items: [
              {
                ref_key: 'loi-90-11',
                title: 'Loi n° 90-11 relative aux relations de travail',
                kind: 'loi',
                number: '90-11',
                date_signed: '1990-04-21',
                jo_year: 1990,
                jo_number: 17,
                language: 'fr',
                norm_rank: 2,
                is_consolidated: true,
                snapshot_not_before: '1997-01-11',
                article_count: 157,
                in_force_count: 155,
              },
              {
                ref_key: 'constitution-1996-extract',
                title: 'Constitution de 1996 (extrait)',
                kind: 'constitution',
                number: '1996',
                date_signed: '1996-11-28',
                jo_year: 1996,
                jo_number: 76,
                language: 'fr',
                norm_rank: 1,
                is_consolidated: false,
                article_count: 10,
                in_force_count: 10,
              },
            ],
            total: 2,
          }),
        }
      }
      if (s === '/api/texts/loi-90-11') {
        return {
          ok: true,
          status: 200,
          headers: new Headers(),
          json: async () => ({
            text: {
              ref_key: 'loi-90-11',
              title: 'Loi n° 90-11 relative aux relations de travail',
              kind: 'loi',
              norm_rank: 2,
              jo_year: 1990,
              jo_number: 17,
            },
            source_url: 'https://www.joradp.dz/FTP/JO-FRANCAIS/1990/F1990017.pdf',
            extraction_method: 'pymupdf_text',
            source_document_title: 'Journal officiel n° 17 de 1990',
            structural_units: [{ id: 1, label: 'Titre I — Principes généraux', level: 'titre', order_idx: 1 }],
            articles: [
              { id: 10, ref: 'loi-90-11#1', number: '1', version_count: 1, is_abrogated: false, heading_path: 'Titre I' },
            ],
            relations: [],
          }),
        }
      }
      if (s.startsWith('/api/article/loi-90-11/1')) {
        return {
          ok: true,
          status: 200,
          headers: new Headers(),
          json: async () => ({
            ref: 'loi-90-11#1',
            versions: [
              {
                version_id: 101,
                article_id: 10,
                ref: 'loi-90-11#1',
                ref_key: 'loi-90-11',
                number: '1',
                language: 'fr',
                content: 'La présente loi a pour objet de régir les relations individuelles et collectives de travail.',
                paragraphs: ['La présente loi a pour objet de régir les relations individuelles et collectives de travail.'],
                valid_from: '1990-04-25',
                valid_to: null,
                version_kind: 'original',
                norm_rank: 2,
              },
            ],
            relations: [],
            lookup: {
              status: 'in_force',
              article_ref: 'loi-90-11#1',
              as_of_date: '2026-01-01',
              reliable: true,
              version: {
                version_id: 101,
                language: 'fr',
                content: 'La présente loi a pour objet de régir les relations individuelles et collectives de travail.',
                paragraphs: ['La présente loi a pour objet de régir les relations individuelles et collectives de travail.'],
                valid_from: '1990-04-25',
                valid_to: null,
                version_kind: 'original',
              },
            },
          }),
        }
      }
      return { ok: true, status: 200, headers: new Headers(), json: async () => ({}) }
    })

    render(
      <LocaleProvider defaultLocale="en">
        <BibliothequePage onOpenPaneTab={onOpenPaneTab} />
      </LocaleProvider>
    )

    await waitFor(() => {
      expect(screen.getByText('Loi n° 90-11 relative aux relations de travail')).toBeInTheDocument()
    })
    expect(screen.getByText('Constitution de 1996 (extrait)')).toBeInTheDocument()

    // Filter by rank 2
    fireEvent.click(screen.getByRole('button', { name: 'Rank 2 · Law / Ordinance' }))
    expect(screen.queryByText('Constitution de 1996 (extrait)')).not.toBeInTheDocument()

    // Click Loi 90-11 to enter 3-column reader
    fireEvent.click(screen.getByText('Loi n° 90-11 relative aux relations de travail'))
    await waitFor(() => {
      expect(screen.getByText(/La présente loi a pour objet/)).toBeInTheDocument()
    })
    expect(screen.getByText('Titre I — Principes généraux')).toBeInTheDocument()

    fireEvent.click(screen.getByText('Open in side panel →'))
    expect(onOpenPaneTab).toHaveBeenCalledWith('citation', { ref: 'loi-90-11#1' })
  })
})
