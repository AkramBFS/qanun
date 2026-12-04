import { describe, expect, it, vi, beforeEach } from 'vitest'
import {
  ApiError,
  askQuestion,
  askQuestionStream,
  formatRefKeyLabel,
  getArticleDetail,
  getArticleDiff,
  getVersionsDiff,
  getCorpusStats,
  getEvalRun,
  getGraph,
  getHealth,
  getTextDetail,
  listEvalRuns,
  listReviewItems,
  listTexts,
  parseArticleRef,
  runCollection,
  runEvaluation,
  submitReviewDecision,
} from '../src/api/client'
import {
  answerToTurn,
  buildCitationView,
  compareEvalRuns,
  stagesToWorkLog,
} from '../src/api/adapters'

function jsonResponse(body, { status = 200, headers = {} } = {}) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json', ...headers },
  })
}

describe('API client helpers & 14 endpoints', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
  })

  it('parses canonical article refs and formats ref_key labels', () => {
    expect(parseArticleRef('loi-90-11#33 bis')).toEqual({
      refKey: 'loi-90-11',
      number: '33 bis',
    })
    expect(parseArticleRef('invalid')).toBeNull()
    expect(formatRefKeyLabel('loi-90-11')).toBe('Loi 90-11')
    expect(formatRefKeyLabel('constitution-1996-extract')).toBe(
      'Constitution 1996 extract'
    )
  })

  it('parses 501 structured not_available errors into ApiError', async () => {
    globalThis.fetch = vi.fn().mockResolvedValue(
      jsonResponse(
        {
          detail: {
            status: 'not_available',
            feature: 'F4.5',
            owner: 'Moundji',
            message: 'not available yet, waiting for F4.5',
          },
        },
        { status: 501 }
      )
    )

    await expect(getGraph({ refKey: 'loi-90-11' })).rejects.toMatchObject({
      name: 'ApiError',
      status: 501,
      isNotAvailable: true,
      feature: 'F4.5',
      owner: 'Moundji',
    })
  })

  it('parses 422 validation errors and network failures into ApiError', async () => {
    globalThis.fetch = vi.fn().mockResolvedValue(
      jsonResponse(
        { detail: [{ msg: 'String should have at least 1 character' }] },
        { status: 422 }
      )
    )
    await expect(askQuestion({ question: '' })).rejects.toMatchObject({
      status: 422,
      isValidation: true,
    })

    globalThis.fetch = vi.fn().mockRejectedValue(new TypeError('Failed to fetch'))
    await expect(getHealth()).rejects.toBeInstanceOf(ApiError)
  })

  it('calls all 14 REST routes with expected paths and parses E22 headers', async () => {
    const fetchMock = vi.fn(async (url) => {
      if (url === '/api/ask') {
        return jsonResponse(
          {
            question: 'Congé ?',
            language: 'fr',
            status: 'answered',
            confidence: 'high',
            stages: [],
          },
          {
            headers: {
              'X-Personal-Data-Warning': 'true',
              'X-Personal-Data-Categories': 'email,phone',
            },
          }
        )
      }
      return jsonResponse({ ok: true })
    })
    globalThis.fetch = fetchMock

    await getHealth()
    const askRes = await askQuestion({ question: 'Congé ?', as_of_date: '1993-03-12' })
    expect(askRes.personalDataWarning).toBe(true)
    expect(askRes.personalDataCategories).toEqual(['email', 'phone'])

    await getArticleDetail('loi-90-11', '33', { asOf: '1993-03-12' })
    await getArticleDiff('loi-90-11', '33', 1, 2)
    await getVersionsDiff(29, 180)
    await getGraph({ refKey: 'loi-90-11', asOf: '2025-01-01' })
    await runEvaluation({ config: { name: 'dev-bm25', retriever: 'bm25' } })
    await listEvalRuns({ split: 'dev', limit: 10 })
    await getEvalRun(4)
    await listReviewItems({ kind: 'relation', status: 'open', limit: 20 })
    await submitReviewDecision('relation', 7, { decision: 'accept', reviewer: 'akram' })
    await runCollection({ source: 'joradp', dry_run: true })
    await getCorpusStats()
    await listTexts({ kind: 'loi', language: 'fr', limit: 50, offset: 0 })
    await getTextDetail('loi-90-11')

    const calledUrls = fetchMock.mock.calls.map((c) => c[0])
    expect(calledUrls).toEqual([
      '/api/health',
      '/api/ask',
      '/api/article/loi-90-11/33?as_of=1993-03-12',
      '/api/article/loi-90-11/33/diff?from_version_id=1&to_version_id=2',
      '/api/diff?from_version_id=29&to_version_id=180',
      '/api/graph?ref_key=loi-90-11&as_of=2025-01-01',
      '/api/eval/run',
      '/api/eval/runs?split=dev&limit=10',
      '/api/eval/runs/4',
      '/api/review/items?kind=relation&status=open&limit=20',
      '/api/review/relation/7',
      '/api/collect/run',
      '/api/corpus/stats',
      '/api/texts?kind=loi&language=fr&limit=50&offset=0',
      '/api/texts/loi-90-11',
    ])
  })
})

describe('Contract adapters', () => {
  it('adapts Answer and StageTrace[] into turn and WorkLog models', () => {
    const answer = {
      question: 'Durée du congé ?',
      language: 'fr',
      status: 'answered',
      confidence: 'medium',
      as_of_date: null,
      short_answer: 'Trente jours.',
      explanation: 'Voir article.',
      claims: [
        {
          sentence: 'Trente jours.',
          ref: 'loi-90-11#39',
          quote: 'congé payé',
          version_id: 39,
          verified: true,
          failed_checks: [],
        },
      ],
      cited_articles: [
        {
          ref: 'loi-90-11#39',
          version_id: 39,
          language: 'fr',
          text: 'Texte article',
          valid_from: null,
          valid_to: null,
          superseded: true,
          snapshot_note: null,
          pdf_page: 10,
          source_document_id: 1,
        },
      ],
      confidence_reasons: ['Margin < 0.15'],
      limitations: ['Information uniquement'],
      derivation: [],
      retrieved: [
        {
          version_id: 39,
          ref: 'loi-90-11#39',
          language: 'fr',
          rank: 1,
          score: 0.032,
          found_by: ['bm25', 'dense'],
          method_scores: { bm25: 10.2, dense: 0.78 },
          method_ranks: { bm25: 1, dense: 1 },
        },
      ],
      verification: { passed: true, checks: [{ name: 'ref_exists', passed: true }], failures: [], attempt: 2 },
      stages: [
        { stage: 'Q0', name: 'normalize', feature: 'F5.1', status: 'ok', duration_ms: 2, summary: 'lang=fr', data: {} },
        { stage: 'Q3', name: 'hybrid_retrieval', feature: 'F4.3', status: 'ok', duration_ms: 15, summary: '1 hit', data: {} },
        { stage: 'Q4', name: 'graph_expansion', feature: 'F4.5', status: 'skipped', duration_ms: 0, summary: 'not implemented yet', data: {} },
        { stage: 'Q6', name: 'generation', feature: 'F5.2', status: 'ok', duration_ms: 400, summary: '1 claim', llm_calls: 1, cached_calls: 0, data: { model_name: 'openai/gpt-oss-120b', cache_hit: false, prompt_file: 'prompts/answer_generation.v1.txt', schema_name: 'GeneratedAnswer', repair_attempts: 1 } },
      ],
      llm_calls: 1,
      cached_calls: 0,
      elapsed_ms: 417,
    }

    const turn = answerToTurn(answer, { personalDataWarning: false })
    expect(turn.hasSuperseded).toBe(true)
    expect(turn.work_log.regenerations).toBe(1)
    expect(turn.work_log.steps_count).toBe(3)
    const wl = stagesToWorkLog(answer.stages, answer)
    const draftGroup = wl.groups.find((g) => g.id === 'draft')
    expect(draftGroup.stages[0].telemetry.model_name).toBe('openai/gpt-oss-120b')
  })

  it('builds citation view and compares two same-split EvalReports', () => {
    const view = buildCitationView(
      {
        ref: 'loi-90-11#33',
        versions: [
          {
            version_id: 1,
            article_id: 33,
            ref: 'loi-90-11#33',
            ref_key: 'loi-90-11',
            number: '33',
            language: 'fr',
            content: 'Texte v1',
            paragraphs: ['Texte v1'],
            heading_path: ['TITRE I'],
            valid_from: '1990-04-21',
            valid_to: '1996-07-08',
            version_kind: 'original',
            page_start: 5,
            page_end: 5,
            is_abrogated_marker: false,
            norm_rank: 2,
            is_interpretation: false,
            text_kind: 'loi',
            is_consolidated: false,
            snapshot_not_before: null,
            source_document_id: 1,
          },
        ],
        relations: [],
        lookup: null,
      },
      {
        text: {
          id: 2,
          ref_key: 'loi-90-11',
          kind: 'loi',
          number: '90-11',
          date_signed: '1990-04-21',
          title: 'Relative aux relations de travail',
          norm_rank: 2,
          is_interpretation: false,
          is_consolidated: false,
          is_stub: false,
          language: 'fr',
          jo_year: 1990,
          jo_number: '17',
          article_count: 1,
        },
        source_url: 'https://www.joradp.dz/sample.pdf',
      },
      1,
      'Texte'
    )
    expect(view.textTitle).toBe('Loi n° 90-11 — Relative aux relations de travail')
    expect(view.sourceUrl).toBe('https://www.joradp.dz/sample.pdf')

    const cmp = compareEvalRuns(
      {
        config: { split: 'dev' },
        summary: { hit_at_1: 0.5, hit_at_3: 0.7, hit_at_5: 0.8, mrr: 0.6, skipped: 0 },
        outcomes: [{ external_id: 'Q1', status: 'ok', score: 0.5, rank_of_expected: 2 }],
      },
      {
        config: { split: 'dev' },
        summary: { hit_at_1: 0.8, hit_at_3: 0.9, hit_at_5: 0.9, mrr: 0.85, skipped: 1 },
        outcomes: [{ external_id: 'Q1', status: 'ok', score: 1.0, rank_of_expected: 1 }],
      }
    )
    expect(cmp.compatible).toBe(true)
    expect(cmp.deltas.find((d) => d.key === 'hit_at_1').delta).toBeCloseTo(0.3)
    expect(cmp.changes[0].trend).toBe('improved')
  })

  it('streams NDJSON stage events from /api/ask/stream and falls back silently on 404', async () => {
    const encoder = new TextEncoder()
    const ndjson = [
      JSON.stringify({ type: 'stage_started', stage: 'Q0', name: 'normalize' }),
      JSON.stringify({
        type: 'stage',
        trace: { stage: 'Q0', name: 'normalize', feature: 'F5.1', status: 'ok', duration_ms: 1, summary: 'ok', data: {} },
      }),
      JSON.stringify({
        type: 'answer',
        answer: {
          question: 'Fake stream?',
          language: 'en',
          status: 'answered',
          confidence: 'high',
          short_answer: 'Streamed reply.',
          stages: [],
        },
      }),
    ].join('\n') + '\n'

    globalThis.fetch = vi.fn().mockResolvedValue(
      new Response(
        new ReadableStream({
          start(controller) {
            controller.enqueue(encoder.encode(ndjson))
            controller.close()
          },
        }),
        {
          status: 200,
          headers: {
            'Content-Type': 'application/x-ndjson',
            'X-Personal-Data-Warning': 'false',
          },
        }
      )
    )

    const seen = []
    const res = await askQuestionStream(
      { question: 'Fake stream?', history: [], conversation_id: 'conv-1' },
      { onEvent: (ev) => seen.push(ev.type) }
    )
    expect(seen).toEqual(['stage_started', 'stage'])
    expect(res.answer.short_answer).toBe('Streamed reply.')

    // Silent fallback to /api/ask when /api/ask/stream returns 404
    const fallbackFetch = vi.fn(async (url) => {
      if (url === '/api/ask/stream') {
        return new Response('Not Found', { status: 404 })
      }
      return jsonResponse({
        question: 'Fallback?',
        language: 'en',
        status: 'answered',
        confidence: 'high',
        short_answer: 'From /api/ask',
        stages: [],
      })
    })
    globalThis.fetch = fallbackFetch
    const fb = await askQuestionStream({ question: 'Fallback?' })
    expect(fb.answer.short_answer).toBe('From /api/ask')
    expect(fallbackFetch.mock.calls.map((c) => c[0])).toEqual(['/api/ask/stream', '/api/ask'])
  })
})
