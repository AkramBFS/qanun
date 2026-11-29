import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { LocaleProvider } from '../src/i18n/LocaleProvider'
import { buildCitationView } from '../src/api/adapters'
import {
  CitationTab,
  TimeMachineTab,
  ComparatifTab,
  PageSourceTab,
  PreuveTab,
} from '../src/components/pane/WorkbenchTabs'

const sampleArticleDetail = {
  ref: 'loi-90-11#39',
  versions: [
    {
      version_id: 1,
      article_id: 39,
      ref: 'loi-90-11#39',
      ref_key: 'loi-90-11',
      number: '39',
      language: 'fr',
      content: 'Version initiale de 1990.',
      paragraphs: ['Version initiale de 1990.'],
      heading_path: 'Chapitre IV > Congés',
      valid_from: '1990-04-25',
      valid_to: '1997-01-11',
      version_kind: 'original',
      page_start: 488,
      page_end: 488,
      is_abrogated_marker: false,
      norm_rank: 2,
    },
    {
      version_id: 2,
      article_id: 39,
      ref: 'loi-90-11#39',
      ref_key: 'loi-90-11',
      number: '39',
      language: 'fr',
      content: 'Tout travailleur a droit à un congé annuel rémunéré par l’employeur.',
      paragraphs: ['Tout travailleur a droit à un congé annuel rémunéré par l’employeur.'],
      heading_path: 'Chapitre IV > Congés',
      valid_from: '1997-01-11',
      valid_to: null,
      version_kind: 'amendment',
      page_start: 12,
      page_end: 12,
      is_abrogated_marker: false,
      norm_rank: 2,
      snapshot_not_before: '1997-01-11',
    },
  ],
  relations: [
    {
      id: 9,
      from_ref_key: 'ordonnance-97-03',
      to_ref_key: 'loi-90-11',
      to_article_ref: 'loi-90-11#39',
      relation_type: 'modifies',
      effective_date: '1997-01-11',
      status: 'verified',
    },
  ],
}

const sampleTextDetail = {
  text: {
    ref_key: 'loi-90-11',
    title: 'Loi n° 90-11 relative aux relations de travail',
    kind: 'loi',
    norm_rank: 2,
    jo_year: 1990,
    jo_number: 17,
  },
  source_url: 'https://www.joradp.dz/FTP/JO-FRANCAIS/1990/F1990017.pdf',
  sha256: 'abc123def456',
  extraction_method: 'pymupdf_text',
  page_count: 24,
  source_document_title: 'Journal officiel n° 17 de 1990',
}

describe('WorkbenchTabs (Card 4: Citation, Source, Proof)', () => {
  it('renders CitationTab with real versions, quote highlight, introducing text, relations, and superseded banner', () => {
    const view = buildCitationView(
      sampleArticleDetail,
      sampleTextDetail,
      1,
      'Version initiale'
    )
    const onSelectVersion = vi.fn()
    const onOpenArticleRef = vi.fn()

    render(
      <LocaleProvider defaultLocale="en">
        <CitationTab
          article={view}
          selectedVersionId={1}
          onSelectVersion={onSelectVersion}
          onSwitchTab={vi.fn()}
          onOpenArticleRef={onOpenArticleRef}
        />
      </LocaleProvider>
    )

    expect(screen.getByText('Article 39')).toBeInTheDocument()
    expect(screen.getByText('Replaced or abrogated version')).toBeInTheDocument()
    expect(screen.getByText('Version initiale')).toBeInTheDocument()
    expect(
      screen.getAllByText(/Loi n° 90-11 relative aux relations de travail/).length
    ).toBeGreaterThanOrEqual(1)
    expect(screen.getByText('modifies')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Open JORADP PDF' })).toHaveAttribute(
      'href',
      sampleTextDetail.source_url
    )

    fireEvent.click(screen.getByText('v2 · 1997-01-11'))
    expect(onSelectVersion).toHaveBeenCalledWith(2)

    fireEvent.click(screen.getByText('Ordonnance 97-03'))
    expect(onOpenArticleRef).toHaveBeenCalledWith('loi-90-11#39')
  })

  it('renders PageSourceTab with real JORADP metadata, SHA-256, and honest facsimile note', () => {
    const view = buildCitationView(sampleArticleDetail, sampleTextDetail, 2, '')
    render(
      <LocaleProvider defaultLocale="en">
        <PageSourceTab article={view} />
      </LocaleProvider>
    )

    expect(screen.getByText('Journal officiel n° 17 de 1990')).toBeInTheDocument()
    expect(screen.getByText('pymupdf_text')).toBeInTheDocument()
    expect(screen.getByText('abc123def456')).toBeInTheDocument()
    expect(screen.getByText(/Inline scanned PDF page rendering is not served/)).toBeInTheDocument()
  })

  it('renders PreuveTab with real Q7 verification checks and claims', () => {
    const onOpenCitation = vi.fn()
    render(
      <LocaleProvider defaultLocale="en">
        <PreuveTab
          turn={{
            rawAnswer: {
              claims: [
                {
                  sentence: 'Tout travailleur a droit au congé.',
                  ref: 'loi-90-11#39',
                  quote: 'congé annuel rémunéré',
                  version_id: 2,
                  verified: true,
                  failed_checks: [],
                },
              ],
              verification: {
                passed: true,
                attempt: 1,
                failures: [],
                checks: [
                  { name: 'quote_in_source', passed: true, detail: 'Exact span matched', claim_index: 0 },
                ],
              },
            },
          }}
          activeClaimMarker={1}
          onSelectClaim={vi.fn()}
          onOpenCitation={onOpenCitation}
        />
      </LocaleProvider>
    )

    expect(screen.getByText(/1\/1 claims verified/)).toBeInTheDocument()
    expect(screen.getByText('quote_in_source')).toBeInTheDocument()
    fireEvent.click(screen.getByText('Loi 90-11 · art. 39'))
    expect(onOpenCitation).toHaveBeenCalledWith('loi-90-11#39', 2, 'congé annuel rémunéré')
  })
})

describe('TimeMachineTab & ComparatifTab (F6.3, F3.4)', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
  })

  it('handles in_force with replaced-on banner, E10 not_yet_existing, E11 abrogated, and before_snapshot', async () => {
    const view = buildCitationView(sampleArticleDetail, sampleTextDetail, 2, '')
    const onCompareVersions = vi.fn()

    globalThis.fetch = vi.fn(async (url) => {
      const urlStr = String(url)
      if (urlStr.includes('as_of=1985-01-01')) {
        return {
          ok: true,
          status: 200,
          headers: new Headers(),
          json: async () => ({
            ref: 'loi-90-11#39',
            versions: sampleArticleDetail.versions,
            relations: [],
            lookup: {
              status: 'not_yet_existing',
              article_ref: 'loi-90-11#39',
              as_of_date: '1985-01-01',
              reliable: true,
              reason: 'Text was first enacted on 1990-04-25.',
              version: null,
            },
          }),
        }
      }
      if (urlStr.includes('as_of=2020-01-01')) {
        return {
          ok: true,
          status: 200,
          headers: new Headers(),
          json: async () => ({
            ref: 'loi-90-11#39',
            versions: sampleArticleDetail.versions,
            relations: [],
            lookup: {
              status: 'abrogated',
              article_ref: 'loi-90-11#39',
              as_of_date: '2020-01-01',
              reliable: true,
              abrogated_on: '2018-06-01',
              abrogated_by: 'Loi 18-01',
              reason: 'Abrogated by Loi 18-01.',
              version: null,
            },
          }),
        }
      }
      if (urlStr.includes('as_of=1993-03-12')) {
        return {
          ok: true,
          status: 200,
          headers: new Headers(),
          json: async () => ({
            ref: 'loi-90-11#39',
            versions: sampleArticleDetail.versions,
            relations: [],
            lookup: {
              status: 'before_snapshot',
              article_ref: 'loi-90-11#39',
              as_of_date: '1993-03-12',
              reliable: false,
              reason: 'Consolidated snapshot starts on 1997-01-11.',
              version: null,
            },
          }),
        }
      }
      return {
        ok: true,
        status: 200,
        headers: new Headers(),
        json: async () => ({
          ref: 'loi-90-11#39',
          versions: sampleArticleDetail.versions,
          relations: [],
          lookup: {
            status: 'in_force',
            article_ref: 'loi-90-11#39',
            as_of_date: '1991-01-01',
            reliable: true,
            superseded_by_version_id: 2,
            version: sampleArticleDetail.versions[0],
          },
        }),
      }
    })

    render(
      <LocaleProvider defaultLocale="en">
        <TimeMachineTab article={view} onCompareVersions={onCompareVersions} />
      </LocaleProvider>
    )

    await waitFor(() => {
      expect(screen.getByText('Version initiale de 1990.')).toBeInTheDocument()
    })
    expect(screen.getByText(/Replaced on 1997-01-11/)).toBeInTheDocument()
    fireEvent.click(screen.getByText("Compare with today's version →"))
    expect(onCompareVersions).toHaveBeenCalledWith({
      fromVersionId: 1,
      toVersionId: 2,
    })

    const dateInput = screen.getByLabelText('OBSERVATION DATE (AS_OF)')
    fireEvent.change(dateInput, { target: { value: '1985-01-01' } })
    await waitFor(() => {
      expect(screen.getByText('NOT YET IN FORCE (E10)')).toBeInTheDocument()
    })

    fireEvent.change(dateInput, { target: { value: '2020-01-01' } })
    await waitFor(() => {
      expect(screen.getByText('ABROGATED ON THIS DATE (E11)')).toBeInTheDocument()
    })
    expect(screen.getByText('Loi 18-01')).toBeInTheDocument()

    fireEvent.change(dateInput, { target: { value: '1993-03-12' } })
    await waitFor(() => {
      expect(screen.getByText('BEFORE CONSOLIDATED SNAPSHOT')).toBeInTheDocument()
    })
  })

  it('renders ComparatifTab real diff segments and single-version EmptyState', async () => {
    const viewTwo = buildCitationView(sampleArticleDetail, sampleTextDetail, 2, '')

    globalThis.fetch = vi.fn(async () => ({
      ok: true,
      status: 200,
      headers: new Headers(),
      json: async () => ({
        from_version_id: 1,
        to_version_id: 2,
        inserted_words: 3,
        deleted_words: 2,
        segments: [
          { op: 'delete', text: 'Version initiale' },
          { op: 'insert', text: 'Congé annuel rémunéré' },
          { op: 'equal', text: 'par employeur.' },
        ],
      }),
    }))

    const { rerender } = render(
      <LocaleProvider defaultLocale="en">
        <ComparatifTab article={viewTwo} />
      </LocaleProvider>
    )

    await waitFor(() => {
      expect(screen.getByText(/\+3 word\(s\) added · -2 word\(s\) removed/)).toBeInTheDocument()
    })
    expect(screen.getByText('Version initiale')).toBeInTheDocument()
    expect(screen.getByText('Congé annuel rémunéré')).toBeInTheDocument()

    const viewOne = buildCitationView(
      { ...sampleArticleDetail, versions: [sampleArticleDetail.versions[0]] },
      sampleTextDetail,
      1,
      ''
    )
    rerender(
      <LocaleProvider defaultLocale="en">
        <ComparatifTab article={viewOne} />
      </LocaleProvider>
    )
    expect(screen.getByText('Single version in corpus')).toBeInTheDocument()
  })
})
