import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { LocaleProvider } from '../src/i18n/LocaleProvider'
import {
  CollectePage,
  RevuePage,
  EvaluationPage,
} from '../src/components/pages/AtelierPages'

const sampleRuns = [
  {
    id: 2,
    started_at: '2026-11-28T10:00:00Z',
    split: 'dev',
    config: { name: 'hybrid-dev', retriever: 'hybrid', split: 'dev', k: 10 },
    llm_calls: 0,
    total_questions: 10,
    ok_count: 9,
    skipped_count: 1,
    failed_count: 0,
  },
  {
    id: 1,
    started_at: '2026-11-27T10:00:00Z',
    split: 'heldout',
    config: { name: 'bm25-heldout', retriever: 'bm25', split: 'heldout', k: 10 },
    llm_calls: 0,
    total_questions: 10,
    ok_count: 8,
    skipped_count: 2,
    failed_count: 0,
  },
]

const sampleReportDev = {
  run_id: 2,
  config: { name: 'hybrid-dev', retriever: 'hybrid', split: 'dev', k: 10, use_llm: false },
  llm_calls: 0,
  summary: {
    n: 9,
    hit_at_1: 0.778,
    hit_at_3: 0.889,
    hit_at_5: 1.0,
    mrr: 0.85,
    skipped: 1,
    refusal_accuracy: null,
    citation_validity: null,
  },
  by_language: {
    fr: { n: 9, hit_at_1: 0.778, hit_at_3: 0.889, hit_at_5: 1.0, mrr: 0.85, skipped: 1 },
  },
  by_level: {},
  outcomes: [
    {
      external_id: 'Q-01',
      status: 'ok',
      retrieved_refs: ['loi-90-11#5'],
      rank_of_expected: 1,
      answer_status: null,
      score: 1.0,
    },
    {
      external_id: 'Q-10',
      status: 'skipped',
      retrieved_refs: [],
      rank_of_expected: null,
      answer_status: null,
      score: 0.0,
    },
  ],
}

const sampleReportHeldout = {
  run_id: 1,
  config: { name: 'bm25-heldout', retriever: 'bm25', split: 'heldout', k: 10, use_llm: false },
  llm_calls: 0,
  summary: {
    n: 8,
    hit_at_1: 0.625,
    hit_at_3: 0.75,
    hit_at_5: 0.875,
    mrr: 0.7,
    skipped: 2,
    refusal_accuracy: null,
    citation_validity: null,
  },
  outcomes: [],
}

describe('AtelierPages - EvaluationPage (F6.6)', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
  })

  it('shows dev vs held-out splits, skipped count, Not computable for null metrics, and blocks same-split mismatch compare', async () => {
    globalThis.fetch = vi.fn(async (url, init) => {
      const s = String(url)
      if (s.startsWith('/api/eval/runs') && !s.includes('/api/eval/runs/')) {
        return {
          ok: true,
          status: 200,
          headers: new Headers(),
          json: async () => ({ runs: sampleRuns }),
        }
      }
      if (s === '/api/eval/runs/2') {
        return {
          ok: true,
          status: 200,
          headers: new Headers(),
          json: async () => sampleReportDev,
        }
      }
      if (s === '/api/eval/runs/1') {
        return {
          ok: true,
          status: 200,
          headers: new Headers(),
          json: async () => sampleReportHeldout,
        }
      }
      if (s === '/api/eval/run' && init?.method === 'POST') {
        return {
          ok: true,
          status: 200,
          headers: new Headers(),
          json: async () => ({
            ...sampleReportDev,
            run_id: 3,
            config: { ...sampleReportDev.config, name: 'new-dev-run' },
          }),
        }
      }
      return { ok: true, status: 200, headers: new Headers(), json: async () => ({}) }
    })

    render(
      <LocaleProvider defaultLocale="en">
        <EvaluationPage />
      </LocaleProvider>
    )

    await waitFor(() => {
      expect(screen.getByText('Q-01')).toBeInTheDocument()
    })
    expect(screen.getAllByText('Not computable').length).toBeGreaterThanOrEqual(2)
    expect(screen.getByText('Skipped (E25)')).toBeInTheDocument()
    expect(screen.getByText('Q-10')).toBeInTheDocument()

    // Held-out confirmation gate
    fireEvent.change(screen.getByLabelText('Dataset split'), {
      target: { value: 'heldout' },
    })
    expect(screen.getByText(/Held-out evaluation is reserved/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Start evaluation/ })).toBeDisabled()

    fireEvent.click(screen.getByRole('checkbox', { name: /I confirm this run/ }))
    expect(screen.getByRole('button', { name: /Start evaluation/ })).not.toBeDisabled()

    // Compare two runs across different splits -> shows split mismatch warning
    fireEvent.click(screen.getByRole('button', { name: /Compare runs/i }))
    await waitFor(() => {
      expect(screen.getByText(/Cannot compare runs from different splits/)).toBeInTheDocument()
    })
  })

  it('sends { config, store: true } payload when Start evaluation is submitted', async () => {
    let capturedBody = null
    globalThis.fetch = vi.fn(async (url, init) => {
      const s = String(url)
      if (s.startsWith('/api/eval/runs') && !s.includes('/api/eval/runs/')) {
        return {
          ok: true,
          status: 200,
          headers: new Headers(),
          json: async () => ({ runs: sampleRuns }),
        }
      }
      if (s === '/api/eval/runs/2') {
        return {
          ok: true,
          status: 200,
          headers: new Headers(),
          json: async () => sampleReportDev,
        }
      }
      if (s === '/api/eval/run' && init?.method === 'POST') {
        capturedBody = JSON.parse(init.body)
        return {
          ok: true,
          status: 200,
          headers: new Headers(),
          json: async () => ({
            ...sampleReportDev,
            run_id: 3,
            config: capturedBody.config,
          }),
        }
      }
      return { ok: true, status: 200, headers: new Headers(), json: async () => ({}) }
    })

    render(
      <LocaleProvider defaultLocale="en">
        <EvaluationPage />
      </LocaleProvider>
    )

    await waitFor(() => {
      expect(screen.getByText('Q-01')).toBeInTheDocument()
    })

    fireEvent.click(screen.getByRole('button', { name: /Start evaluation/i }))

    await waitFor(() => {
      expect(capturedBody).not.toBeNull()
    })
    expect(capturedBody).toEqual({
      config: {
        name: 'bm25-dev-check',
        retriever: 'hybrid',
        split: 'dev',
        k: 10,
        use_llm: false,
      },
      store: true,
    })
  })
})

const sampleCorpusStats = {
  sources: 1,
  source_documents: 12,
  legal_texts: 4,
  structural_units: 18,
  articles: 156,
  article_versions: 162,
  versions_in_force: 154,
  abrogated_articles: 2,
  text_relations: 19,
  fts_rows: 156,
  embedding_models: { 'intfloat/multilingual-e5-small': 156 },
  kinds: { loi: 2, decret: 2 },
  languages: { fr: 4 },
  source_list: [
    {
      id: 1,
      name: 'JORADP',
      base_url: 'https://www.joradp.dz',
      licence: 'Official Gazette',
      robots_allowed: 1,
      notes: 'Primary official journal',
      document_count: 12,
    },
  ],
}

describe('AtelierPages - CollectePage (F1.1 / F1.5)', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
  })

  it('loads real corpus stats and shows honest 501 NotAvailableState when running collection', async () => {
    globalThis.fetch = vi.fn(async (url, init) => {
      const s = String(url)
      if (s === '/api/corpus/stats') {
        return {
          ok: true,
          status: 200,
          headers: new Headers(),
          json: async () => sampleCorpusStats,
        }
      }
      if (s === '/api/collect/run' && init?.method === 'POST') {
        return {
          ok: false,
          status: 501,
          headers: new Headers(),
          json: async () => ({
            detail: {
              status: 'not_available',
              feature: 'F1.5',
              owner: 'Souki',
              message: 'not available yet',
            },
          }),
        }
      }
      return { ok: true, status: 200, headers: new Headers(), json: async () => ({}) }
    })

    render(
      <LocaleProvider defaultLocale="en">
        <CollectePage />
      </LocaleProvider>
    )

    await waitFor(() => {
      expect(screen.getByText('Allowed')).toBeInTheDocument()
    })
    expect(screen.getAllByText('JORADP').length).toBeGreaterThanOrEqual(1)
    expect(screen.getByText('intfloat/multilingual-e5-small')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: /Run collection/i }))
    await waitFor(() => {
      expect(screen.getByText(/Waiting for F1.5 \(Souki\)/)).toBeInTheDocument()
    })
    // Real corpus stats remain visible beneath the 501 state
    expect(screen.getByText('Allowed')).toBeInTheDocument()
  })

  it('displays live 200 CollectRunResponse banner when collection succeeds', async () => {
    globalThis.fetch = vi.fn(async (url, init) => {
      const s = String(url)
      if (s === '/api/corpus/stats') {
        return {
          ok: true,
          status: 200,
          headers: new Headers(),
          json: async () => sampleCorpusStats,
        }
      }
      if (s === '/api/collect/run' && init?.method === 'POST') {
        return {
          ok: true,
          status: 200,
          headers: new Headers(),
          json: async () => ({
            status: 'dry_run',
            source: 'JORADP',
            documents_processed: 5,
          }),
        }
      }
      return { ok: true, status: 200, headers: new Headers(), json: async () => ({}) }
    })

    render(
      <LocaleProvider defaultLocale="en">
        <CollectePage />
      </LocaleProvider>
    )

    await waitFor(() => {
      expect(screen.getByText('Allowed')).toBeInTheDocument()
    })
    fireEvent.click(screen.getByRole('button', { name: /Run collection/i }))
    await waitFor(() => {
      expect(screen.getByText(/dry_run/i)).toBeInTheDocument()
    })
  })
})

describe('AtelierPages - RevuePage (F2.6)', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
  })

  it('shows honest 501 NotAvailableState when GET /api/review/items returns 501', async () => {
    globalThis.fetch = vi.fn(async (url) => {
      const s = String(url)
      if (s.startsWith('/api/review/items')) {
        return {
          ok: false,
          status: 501,
          headers: new Headers(),
          json: async () => ({
            detail: {
              status: 'not_available',
              feature: 'F2.6',
              owner: 'Souki',
              message: 'not available yet',
            },
          }),
        }
      }
      return { ok: true, status: 200, headers: new Headers(), json: async () => ({}) }
    })

    render(
      <LocaleProvider defaultLocale="en">
        <RevuePage />
      </LocaleProvider>
    )

    await waitFor(() => {
      expect(screen.getByText(/Waiting for F2.6 \(Souki\)/)).toBeInTheDocument()
    })
  })

  it('renders live review items and submits accept decision to POST /api/review/{kind}/{id}', async () => {
    const fetchMock = vi.fn(async (url, init) => {
      const s = String(url)
      if (s.startsWith('/api/review/items')) {
        return {
          ok: true,
          status: 200,
          headers: new Headers(),
          json: async () => ({
            items: [
              {
                kind: 'relation',
                item_id: 7,
                status: 'open',
                summary: 'Loi 91-29 modifie loi-90-11#12',
                evidence: 'Article 12 est modifié comme suit...',
                source_page: 4,
                source_document_id: 2,
              },
            ],
            progress: {
              relation: { open: 1, accepted: 2, rejected: 0, edited: 0 },
              rule_card: { open: 0, accepted: 0, rejected: 0, edited: 0 },
              concept_tag: { open: 0, accepted: 0, rejected: 0, edited: 0 },
              boundary: { open: 0, accepted: 0, rejected: 0, edited: 0 },
            },
          }),
        }
      }
      if (s === '/api/review/relation/7' && init?.method === 'POST') {
        return {
          ok: true,
          status: 200,
          headers: new Headers(),
          json: async () => ({
            kind: 'relation',
            item_id: 7,
            status: 'accepted',
            summary: 'Loi 91-29 modifie loi-90-11#12',
            evidence: 'Article 12 est modifié comme suit...',
            source_page: 4,
            source_document_id: 2,
          }),
        }
      }
      return { ok: true, status: 200, headers: new Headers(), json: async () => ({}) }
    })
    globalThis.fetch = fetchMock

    render(
      <LocaleProvider defaultLocale="en">
        <RevuePage />
      </LocaleProvider>
    )

    await waitFor(() => {
      expect(
        screen.getByText('Article 12 est modifié comme suit...')
      ).toBeInTheDocument()
    })
    expect(screen.getByText('2 reviewed / 3 total')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: /Accept/i }))
    await waitFor(() => {
      const postCall = fetchMock.mock.calls.find(
        ([u, opts]) => String(u) === '/api/review/relation/7' && opts?.method === 'POST'
      )
      expect(postCall).toBeTruthy()
      const body = JSON.parse(postCall[1].body)
      expect(body).toEqual({
        decision: { decision: 'accept', reviewer: 'reviewer-1', edited_text: null },
      })
    })
  })
})
