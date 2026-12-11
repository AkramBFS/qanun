import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { LocaleProvider } from '../src/i18n/LocaleProvider'
import enCatalog from '../src/i18n/en.json'
import frCatalog from '../src/i18n/fr.json'
import { buildCitationView, VERIFIER_CHECK_NAMES } from '../src/api/adapters'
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
    expect(screen.getByText(/Local PDF facsimile unavailable/i)).toBeInTheDocument()
  })

  it('renders PreuveTab with plain automatic checks by default, expandable raw detail, and raw Q7 log in developerMode', () => {
    const onOpenCitation = vi.fn()
    const turnProp = {
      rawAnswer: {
        claims: [
          {
            sentence: 'Fake sentence alpha.',
            ref: 'fake-law#39',
            quote: 'fake quote alpha',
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
            { name: 'ref_exists', passed: true, detail: '', claim_index: 0 },
            { name: 'in_force', passed: true, detail: 'fake-law#39: in force', claim_index: 0 },
            { name: 'quote_substring', passed: true, detail: 'Exact span matched', claim_index: 0 },
          ],
        },
      },
    }
    const { rerender } = render(
      <LocaleProvider defaultLocale="en">
        <PreuveTab
          turn={turnProp}
          developerMode={false}
          activeClaimMarker={1}
          onSelectClaim={vi.fn()}
          onOpenCitation={onOpenCitation}
        />
      </LocaleProvider>
    )

    expect(screen.getByText(/1\/1 claims verified/)).toBeInTheDocument()
    expect(screen.getByText('Automatic checks')).toBeInTheDocument()
    expect(screen.getByTestId('proof-checks-summary')).toHaveTextContent(
      'All 3 automatic checks passed'
    )
    expect(screen.queryByText(/DETERMINISTIC VERIFIER LOG/)).not.toBeInTheDocument()
    expect(screen.queryByText('quote_substring')).not.toBeInTheDocument()

    // Click plain-language check row to expand raw check name and detail
    fireEvent.click(screen.getByText('Quoted passage matches the official article verbatim'))
    expect(screen.getByText('quote_substring')).toBeInTheDocument()
    expect(screen.getByText('Exact span matched')).toBeInTheDocument()

    fireEvent.click(screen.getByText('Fake law · art. 39'))
    expect(onOpenCitation).toHaveBeenCalledWith('fake-law#39', 2, 'fake quote alpha')

    // Developer mode reveals the raw Q7 verifier log directly
    rerender(
      <LocaleProvider defaultLocale="en">
        <PreuveTab
          turn={turnProp}
          developerMode={true}
          activeClaimMarker={1}
          onSelectClaim={vi.fn()}
          onOpenCitation={onOpenCitation}
        />
      </LocaleProvider>
    )
    expect(screen.getByTestId('proof-developer-checks')).toBeInTheDocument()
    expect(screen.getByText(/DETERMINISTIC VERIFIER LOG \(Q7\)/)).toBeInTheDocument()
    expect(screen.getByText('quote_substring')).toBeInTheDocument()
  })

  it('provides EN and FR plain-language translations for every check name emitted by verifier.py', () => {
    expect(VERIFIER_CHECK_NAMES).toEqual([
      'ref_exists',
      'in_force',
      'quote_substring',
      'numbers_grounded',
      'sentences_mapped',
      'newer_version_stated',
    ])
    for (const name of VERIFIER_CHECK_NAMES) {
      const key = `proof.check.${name}`
      expect(typeof enCatalog[key]).toBe('string')
      expect(enCatalog[key].trim().length).toBeGreaterThan(5)
      expect(typeof frCatalog[key]).toBe('string')
      expect(frCatalog[key].trim().length).toBeGreaterThan(5)
    }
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
    expect(screen.getByText(/Replaced on 11 January 1997/)).toBeInTheDocument()
    fireEvent.click(screen.getByText("Compare with today's version →"))
    expect(onCompareVersions).toHaveBeenCalledWith({
      fromVersionId: 1,
      toVersionId: 2,
    })

    const dateInput = screen.getByLabelText('Observation date')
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

  it('wraps and truncates very long unbroken refs and version kinds in TimeMachineTab without overflow', async () => {
    const longKind = 'consolidated_snapshot_very_long_unbroken_identifier_9876543210'
    const longTitle = 'FakeText_VeryLongUnbrokenRefIdentifier_0123456789_ABCDEFGHIJKLMNOPQRSTUVWXYZ'
    const longArticle = buildCitationView(
      {
        ref: 'fake-long-ref#99',
        versions: [
          {
            version_id: 11,
            article_id: 99,
            ref: 'fake-long-ref#99',
            ref_key: 'fake-long-ref',
            number: '99',
            language: 'ar',
            content: 'مادة 99 نص طويل متصل بدون مسافات_1234567890_abcdefghijklmnopqrstuvwxyz',
            paragraphs: ['مادة 99 نص طويل متصل بدون مسافات_1234567890_abcdefghijklmnopqrstuvwxyz'],
            heading_path: [],
            valid_from: null,
            valid_to: null,
            version_kind: longKind,
            is_abrogated_marker: false,
            norm_rank: 2,
          },
        ],
        relations: [],
      },
      { text: { ref_key: 'fake-long-ref', title: longTitle, kind: 'loi', norm_rank: 2 } },
      11,
      ''
    )

    globalThis.fetch = vi.fn(async () => ({
      ok: true,
      status: 200,
      headers: new Headers(),
      json: async () => ({
        ref: 'fake-long-ref#99',
        versions: longArticle.versions,
        relations: [],
        lookup: {
          status: 'in_force',
          article_ref: 'fake-long-ref#99',
          as_of_date: '2026-01-01',
          reliable: true,
          version: longArticle.versions[0],
        },
      }),
    }))

    render(
      <LocaleProvider defaultLocale="en">
        <TimeMachineTab article={longArticle} />
      </LocaleProvider>
    )

    const card = screen.getByTestId('tm-version-card-11')
    expect(card.className).toContain('min-w-0')
    expect(card.className).toContain('overflow-hidden')
    const labelSpan = screen.getByTitle(`v1 · ${longKind.replace(/_/g, ' ')}`)
    expect(labelSpan.className).toContain('truncate')
    expect(labelSpan.className).toContain('min-w-0')

    const heading = screen.getByRole('heading', { level: 3 })
    expect(heading.className).toContain('[overflow-wrap:anywhere]')
    expect(heading.className).toContain('break-words')

    await waitFor(() => {
      expect(
        screen.getByText('مادة 99 نص طويل متصل بدون مسافات_1234567890_abcdefghijklmnopqrstuvwxyz')
      ).toBeInTheDocument()
    })
    const para = screen.getByText(
      'مادة 99 نص طويل متصل بدون مسافات_1234567890_abcdefghijklmnopqrstuvwxyz'
    )
    expect(para.className).toContain('[overflow-wrap:anywhere]')
    expect(para.closest('[dir="rtl"]')).toBeTruthy()
  })

  it('supports cross-article comparison from abrogated TimeMachineTab and ComparatifTab (Option B1)', async () => {
    const viewArt22 = buildCitationView(
      {
        ref: 'loi-90-11#22',
        versions: [
          {
            version_id: 29,
            article_id: 29,
            ref: 'loi-90-11#22',
            ref_key: 'loi-90-11',
            number: '22',
            language: 'fr',
            content: 'La durée légale de travail est fixée à quarante quatre (44) heures.',
            paragraphs: ['La durée légale de travail est fixée à quarante quatre (44) heures.'],
            heading_path: 'Durée du travail',
            valid_from: '1990-04-25',
            valid_to: '1997-03-11',
            version_kind: 'original',
            abrogated_on: '1997-03-12',
            abrogated_by: 'ordonnance-97-03',
            is_abrogated_marker: false,
            page_start: 4,
            page_end: 4,
          },
        ],
        relations: [],
      },
      sampleTextDetail,
      29,
      ''
    )

    const onCompareVersions = vi.fn()
    const onOpenArticleRef = vi.fn()
    globalThis.fetch = vi.fn(async (url) => {
      const urlStr = String(url)
      if (urlStr.includes('/api/article/ordonnance-97-03/2')) {
        return {
          ok: true,
          status: 200,
          headers: new Headers(),
          json: async () => ({
            ref: 'ordonnance-97-03#2',
            versions: [
              {
                version_id: 180,
                article_id: 180,
                ref: 'ordonnance-97-03#2',
                ref_key: 'ordonnance-97-03',
                number: '2',
                language: 'fr',
                content: 'La durée légale hebdomadaire du travail est fixée à quarante (40) heures.',
                paragraphs: ['La durée légale hebdomadaire du travail est fixée à quarante (40) heures.'],
                valid_from: '1997-03-12',
                valid_to: null,
                version_kind: 'original',
              },
            ],
            relations: [],
          }),
        }
      }
      if (urlStr.startsWith('/api/diff?')) {
        return {
          ok: true,
          status: 200,
          headers: new Headers(),
          json: async () => ({
            from_version_id: 29,
            to_version_id: 180,
            inserted_words: 2,
            deleted_words: 2,
            segments: [
              { op: 'delete', text: 'quarante quatre (44)' },
              { op: 'insert', text: 'quarante (40)' },
              { op: 'equal', text: 'heures' },
            ],
          }),
        }
      }
      return {
        ok: true,
        status: 200,
        headers: new Headers(),
        json: async () => ({
          ref: 'loi-90-11#22',
          versions: [],
          relations: [],
          lookup: {
            status: 'abrogated',
            article_ref: 'loi-90-11#22',
            as_of_date: '2026-12-04',
            reliable: true,
            reason: 'abrogated on 1997-03-12',
            abrogated_on: '1997-03-12',
            abrogated_by: 'ordonnance-97-03',
          },
        }),
      }
    })

    render(
      <LocaleProvider defaultLocale="en">
        <TimeMachineTab
          article={viewArt22}
          onCompareVersions={onCompareVersions}
          onOpenArticleRef={onOpenArticleRef}
        />
      </LocaleProvider>
    )

    await waitFor(() => {
      expect(screen.getByText('ABROGATED ON THIS DATE (E11)')).toBeInTheDocument()
    })
    fireEvent.click(screen.getByText(/Compare with Ordonnance 97-03 · Art\. 2/))
    await waitFor(() => {
      expect(onCompareVersions).toHaveBeenCalledTimes(1)
    })
    const preset = onCompareVersions.mock.calls[0][0]
    expect(preset.crossArticle).toBe(true)
    expect(preset.fromVersionId).toBe(29)
    expect(preset.toVersionId).toBe(180)

    render(
      <LocaleProvider defaultLocale="en">
        <ComparatifTab article={viewArt22} comparePreset={preset} />
      </LocaleProvider>
    )
    await waitFor(() => {
      expect(screen.getByText('quarante (40)')).toBeInTheDocument()
    })
    expect(screen.getByText('quarante quatre (44)')).toBeInTheDocument()
  })

  it('renders PageSourceTab live PDF facsimile image with page controls and error fallback', () => {
    const view = {
      ref: 'loi-90-11#41',
      textTitle: 'Loi n° 90-11',
      number: '41',
      sourceDocumentId: 1,
      pageCount: 15,
      joYear: 1990,
      joNumber: '17',
      extractionMethod: 'text_layer',
      sha256: 'abc123',
      paragraphs: ['Le congé rémunéré.'],
      currentVersion: {
        version_id: 48,
        source_document_id: 1,
        page_start: 10,
        page_end: 11,
      },
      versions: [],
    }
    render(
      <LocaleProvider defaultLocale="en">
        <PageSourceTab article={view} />
      </LocaleProvider>
    )
    const img = screen.getByRole('img', { name: /Loi n° 90-11 p\. 10/ })
    expect(img).toHaveAttribute('src', '/api/source-documents/1/page/10')

    fireEvent.click(screen.getByRole('button', { name: 'Next page' }))
    expect(screen.getByRole('img')).toHaveAttribute('src', '/api/source-documents/1/page/11')

    fireEvent.error(screen.getByRole('img'))
    expect(screen.getByText(/Local PDF facsimile unavailable/i)).toBeInTheDocument()
  })
})
