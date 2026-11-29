import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { LocaleProvider } from '../src/i18n/LocaleProvider'
import { EvaluationPage } from '../src/components/pages/AtelierPages'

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
})
