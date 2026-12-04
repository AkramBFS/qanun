import { useState } from 'react'
import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { LocaleProvider } from '../src/i18n/LocaleProvider'
import { buildLiveWorkLog, stagesToWorkLog } from '../src/api/adapters'
import { WorkLog } from '../src/components/turn/WorkLog'

const sampleAnswer = {
  language: 'en',
  as_of_date: '2025-01-01',
  elapsed_ms: 420,
  llm_calls: 1,
  cached_calls: 1,
  verification: { passed: true, attempt: 1, checks: [], failures: [] },
  retrieved: [
    {
      ref: 'fake-law#39',
      rank: 1,
      score: 0.0328,
      found_by: ['bm25', 'dense'],
      method_scores: { bm25: 11.4, dense: 0.84 },
      method_ranks: { bm25: 1, dense: 1 },
    },
  ],
  stages: [
    {
      stage: 'Q0',
      name: 'normalize',
      feature: 'F5.1',
      status: 'ok',
      duration_ms: 2,
      summary: 'lang=en follow_up=True method=llm',
      data: { language: 'en', follow_up: true, method: 'llm', standalone: 'Full fake question?' },
    },
    {
      stage: 'Q1',
      name: 'query_analysis',
      feature: 'F5.1',
      status: 'ok',
      duration_ms: 110,
      summary: 'Extracted concepts',
      llm_calls: 0,
      cached_calls: 1,
      data: {
        question_language: 'en',
        reply_language: 'en',
        search_query_fr: 'regle fake alpha',
        question_type: 'direct',
        in_scope: true,
        concepts: ['alpha'],
        model_name: 'fake-model',
        cache_hit: true,
        prompt_file: 'query_analysis.v2.txt',
        schema_name: 'Analysis',
        repair_attempts: 0,
      },
    },
    {
      stage: 'Q2',
      name: 'ontology_expansion',
      feature: 'F4.4',
      status: 'skipped',
      duration_ms: 0,
      summary: 'OntologyService.expand: not implemented yet (Moundji, F4.4)',
      data: {},
    },
    {
      stage: 'Q3',
      name: 'hybrid_retrieval',
      feature: 'F4.3',
      status: 'ok',
      duration_ms: 45,
      summary: '1 candidate',
      data: {
        search_query: 'regle fake alpha',
        translated: true,
        translation_cached: true,
        translation_fallback: false,
      },
    },
    {
      stage: 'Q5',
      name: 'rules_and_calculator',
      feature: 'F5.4',
      status: 'skipped',
      duration_ms: 0,
      summary: 'load_rule_cards: not implemented yet (Moundji, F5.4)',
      data: {},
    },
    {
      stage: 'Q6',
      name: 'generation',
      feature: 'F5.2',
      status: 'ok',
      duration_ms: 200,
      summary: '1 claim',
      data: {},
    },
    {
      stage: 'Q7',
      name: 'verification',
      feature: 'F5.3',
      status: 'ok',
      duration_ms: 12,
      summary: 'attempt 1: passed',
      data: {},
    },
    {
      stage: 'Q8',
      name: 'composition',
      feature: 'F5.5',
      status: 'ok',
      duration_ms: 3,
      summary: 'status=answered',
      data: {},
    },
  ],
}

describe('WorkLog & StageDetailInline (F6.5)', () => {
  it('shows user-first groups without progress bar, stage IDs, actor badges, durations, or unimplemented skips by default', () => {
    const workLog = stagesToWorkLog(sampleAnswer.stages, sampleAnswer)
    const onOpenCitation = vi.fn()

    function Harness() {
      const [expanded, setExpanded] = useState(true)
      const [selectedStageId, setSelectedStageId] = useState(null)
      return (
        <LocaleProvider defaultLocale="en">
          <WorkLog
            workLog={workLog}
            developerMode={false}
            expanded={expanded}
            onToggleExpand={() => setExpanded((v) => !v)}
            selectedStageId={selectedStageId}
            onSelectStage={setSelectedStageId}
            onOpenCitation={onOpenCitation}
          />
        </LocaleProvider>
      )
    }

    render(<Harness />)

    // Header one-line summary without cached badge
    expect(screen.getByText(/Worked for 420 ms · 6 steps/)).toBeInTheDocument()
    expect(screen.queryByText('1 cached')).not.toBeInTheDocument()

    // Latency progress bar and language/translation box are absent in default mode
    expect(screen.queryByText(/Stage execution time/i)).not.toBeInTheDocument()
    expect(screen.queryByTestId('worklog-language-info')).not.toBeInTheDocument()

    // Five user-facing group titles present without counts, actor badges, or stage IDs
    expect(screen.getByText('Understand')).toBeInTheDocument()
    expect(screen.getByText('Search')).toBeInTheDocument()
    expect(screen.getByText('Calculate')).toBeInTheDocument()
    expect(screen.getByText('Write')).toBeInTheDocument()
    expect(screen.getByText('Verify')).toBeInTheDocument()
    expect(screen.queryByText('2/2')).not.toBeInTheDocument()
    expect(screen.queryByText('Code')).not.toBeInTheDocument()
    expect(screen.queryByText('Model')).not.toBeInTheDocument()
    expect(screen.queryByText(/Q0 ·/)).not.toBeInTheDocument()
    expect(screen.queryByText('110 ms')).not.toBeInTheDocument()

    // Clicking Understand reveals plain labels including follow-up label for Q0
    fireEvent.click(screen.getByTestId('worklog-group-understand'))
    expect(screen.getByText('Understanding your follow-up')).toBeInTheDocument()
    expect(screen.getByText('Understanding your question')).toBeInTheDocument()

    // Clicking Search reveals only Searching the texts (Q2 not-implemented skip is hidden)
    fireEvent.click(screen.getByTestId('worklog-group-retrieve'))
    expect(screen.getByText('Searching the texts')).toBeInTheDocument()
    expect(screen.queryByText('Expanding legal terms')).not.toBeInTheDocument()

    // Clicking a step opens StageDetailInline
    fireEvent.click(screen.getByText('Searching the texts'))
    expect(screen.getByText('HYBRID RETRIEVAL FUSION (Q3)')).toBeInTheDocument()
    fireEvent.click(screen.getAllByText(/#1 fake-law#39/)[0])
    expect(onOpenCitation).toHaveBeenCalledWith('fake-law#39')
  })

  it('reveals stage IDs, actor badges, durations, skipped stubs, and language trace when developerMode is ON', () => {
    const workLog = stagesToWorkLog(sampleAnswer.stages, sampleAnswer)
    render(
      <LocaleProvider defaultLocale="en">
        <WorkLog
          workLog={workLog}
          developerMode={true}
          expanded={true}
          onToggleExpand={vi.fn()}
          selectedStageId="Q1"
          onSelectStage={vi.fn()}
          onOpenCitation={vi.fn()}
        />
      </LocaleProvider>
    )

    // Latency progress bar remains removed even in developer mode
    expect(screen.queryByText(/Stage execution time/i)).not.toBeInTheDocument()

    // Developer details restored
    expect(screen.getByText('1 cached')).toBeInTheDocument()
    expect(screen.getByText('Q0 · normalize')).toBeInTheDocument()
    expect(screen.getByText('Q1 · query_analysis')).toBeInTheDocument()
    expect(screen.getByText('Q5 · rules_and_calculator')).toBeInTheDocument()
    expect(screen.getAllByText('Model').length).toBeGreaterThanOrEqual(1)
    expect(screen.getAllByText('Code').length).toBeGreaterThanOrEqual(1)
    expect(screen.getByText('110 ms')).toBeInTheDocument()
    expect(screen.getByText('fake-model')).toBeInTheDocument()
    expect(screen.getByText('query_analysis.v2.txt')).toBeInTheDocument()

    const panel = screen.getByTestId('worklog-language-info')
    expect(panel).toHaveTextContent('en')
    expect(panel).toHaveTextContent('regle fake alpha')
    expect(panel).toHaveTextContent('Yes (French query)')
    expect(panel).toHaveTextContent('hit')
  })

  it('displays fallback reason in developerMode and supports live progressive WorkLog collapsed by default', () => {
    const fallbackAnswer = {
      ...sampleAnswer,
      language: 'es',
      stages: [
        {
          stage: 'Q3',
          name: 'hybrid_retrieval',
          feature: 'F4.3',
          status: 'ok',
          duration_ms: 20,
          summary: '1 candidate',
          data: {
            search_query: 'consulta fake',
            translated: false,
            translation_cached: false,
            translation_fallback: true,
            translation_fallback_reason: 'llm_unavailable',
          },
        },
      ],
    }
    const wl = stagesToWorkLog(fallbackAnswer.stages, fallbackAnswer)
    const { rerender } = render(
      <LocaleProvider defaultLocale="en">
        <WorkLog
          workLog={wl}
          developerMode={true}
          expanded={true}
          onToggleExpand={vi.fn()}
          selectedStageId={null}
          onSelectStage={vi.fn()}
          onOpenCitation={vi.fn()}
        />
      </LocaleProvider>
    )
    const panel = screen.getByTestId('worklog-language-info')
    expect(panel).toHaveTextContent('es')
    expect(panel).toHaveTextContent('No (original question)')
    expect(panel).toHaveTextContent('llm_unavailable')

    // Live progressive stream starts collapsed to one friendly step line
    const live = buildLiveWorkLog(
      [{ stage: 'Q0', name: 'normalize', feature: 'F5.1', status: 'ok', duration_ms: 1, summary: 'ok', data: {} }],
      { stage: 'Q3', name: 'hybrid_retrieval' }
    )
    rerender(
      <LocaleProvider defaultLocale="en">
        <WorkLog
          workLog={live}
          isRunning={true}
          developerMode={false}
          expanded={false}
          onToggleExpand={vi.fn()}
        />
      </LocaleProvider>
    )
    expect(screen.getByText('Searching the law…')).toBeInTheDocument()
    expect(screen.queryByTestId('worklog-group-retrieve')).not.toBeInTheDocument()
  })
})
