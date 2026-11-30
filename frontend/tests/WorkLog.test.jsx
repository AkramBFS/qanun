import { useState } from 'react'
import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { LocaleProvider } from '../src/i18n/LocaleProvider'
import { stagesToWorkLog } from '../src/api/adapters'
import { WorkLog } from '../src/components/turn/WorkLog'

const sampleAnswer = {
  as_of_date: '2025-01-01',
  elapsed_ms: 420,
  llm_calls: 1,
  cached_calls: 1,
  verification: { passed: true, attempt: 1, checks: [], failures: [] },
  retrieved: [
    {
      ref: 'loi-90-11#39',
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
      name: 'Normalize',
      feature: 'F5.1',
      status: 'ok',
      duration_ms: 2,
      summary: 'Normalized query',
      data: { language: 'fr' },
    },
    {
      stage: 'Q1',
      name: 'Query analysis',
      feature: 'F5.1',
      status: 'ok',
      duration_ms: 110,
      summary: 'Extracted concepts',
      llm_calls: 0,
      cached_calls: 1,
      data: {
        question_type: 'direct',
        in_scope: true,
        concepts: ['congé annuel'],
        model_name: 'gemini-2.5-flash',
        cache_hit: true,
        prompt_file: 'q1_analysis.v1.txt',
        schema_name: 'QueryAnalysis',
        repair_attempts: 0,
      },
    },
    {
      stage: 'Q3',
      name: 'Hybrid search',
      feature: 'F4.3',
      status: 'ok',
      duration_ms: 45,
      summary: '1 candidate',
      data: {},
    },
    {
      stage: 'Q5',
      name: 'Rules & calculator',
      feature: 'F5.4',
      status: 'skipped',
      duration_ms: 0,
      summary: 'Not required for non-calculation query',
      data: {},
    },
  ],
}

describe('WorkLog & StageDetailInline (F6.5)', () => {
  it('renders Q0-Q8 stages, status badges, cache count, B-002 telemetry, and Q3 columns', () => {
    const workLog = stagesToWorkLog(sampleAnswer.stages, sampleAnswer)
    const onOpenCitation = vi.fn()

    function Harness() {
      const [expanded, setExpanded] = useState(true)
      const [selectedStageId, setSelectedStageId] = useState('Q1')
      return (
        <LocaleProvider defaultLocale="en">
          <WorkLog
            workLog={workLog}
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

    expect(screen.getByText(/Worked for 420 ms · 3 steps/)).toBeInTheDocument()
    expect(screen.getByText('1 cached')).toBeInTheDocument()
    expect(screen.getByText('Q5 · Rules & calculator')).toBeInTheDocument()
    expect(screen.getByText('skipped')).toBeInTheDocument()

    // B-002 telemetry on Q1
    expect(screen.getByText('gemini-2.5-flash')).toBeInTheDocument()
    expect(screen.getByText('q1_analysis.v1.txt')).toBeInTheDocument()
    expect(screen.getByText('QueryAnalysis')).toBeInTheDocument()

    // Expand Q3 and click candidate ref
    fireEvent.click(screen.getByText('Q3 · Hybrid search'))
    expect(screen.getByText('HYBRID RETRIEVAL FUSION (Q3)')).toBeInTheDocument()
    fireEvent.click(screen.getAllByText(/#1 loi-90-11#39/)[0])
    expect(onOpenCitation).toHaveBeenCalledWith('loi-90-11#39')
  })

  it('displays answer schema language, French search query, translation/cache flags, and fallback state', () => {
    const multilingualAnswer = {
      ...sampleAnswer,
      language: 'en',
      stages: [
        {
          stage: 'Q0',
          name: 'Normalize',
          feature: 'F5.1',
          status: 'ok',
          duration_ms: 1,
          summary: 'ok',
          data: { language: 'en' },
        },
        {
          stage: 'Q1',
          name: 'Query analysis',
          feature: 'F5.1',
          status: 'ok',
          duration_ms: 95,
          summary: 'analyzed',
          llm_calls: 0,
          cached_calls: 1,
          data: {
            question_language: 'en',
            reply_language: 'en',
            search_query_fr: 'conge annuel paye',
            cache_hit: true,
            model_name: 'openai/gpt-oss-120b',
            prompt_file: 'query_analysis.v2.txt',
          },
        },
        {
          stage: 'Q3',
          name: 'Hybrid search',
          feature: 'F4.3',
          status: 'ok',
          duration_ms: 30,
          summary: '1 candidate',
          data: {
            search_query: 'conge annuel paye',
            translated: true,
            translation_cached: true,
            translation_fallback: false,
          },
        },
      ],
    }

    const workLog = stagesToWorkLog(multilingualAnswer.stages, multilingualAnswer)
    expect(workLog.language_info.answer_language).toBe('en')
    expect(workLog.language_info.search_query).toBe('conge annuel paye')
    expect(workLog.language_info.translated).toBe(true)
    expect(workLog.language_info.translation_cached).toBe(true)

    render(
      <LocaleProvider defaultLocale="en">
        <WorkLog
          workLog={workLog}
          expanded={true}
          onToggleExpand={vi.fn()}
          selectedStageId="Q1"
          onSelectStage={vi.fn()}
          onOpenCitation={vi.fn()}
        />
      </LocaleProvider>
    )

    const panel = screen.getByTestId('worklog-language-info')
    expect(panel).toHaveTextContent('en')
    expect(panel).toHaveTextContent('conge annuel paye')
    expect(panel).toHaveTextContent('Yes (French query)')
    expect(panel).toHaveTextContent('hit')
  })

  it('displays fallback reason when LLM translation is unavailable', () => {
    const fallbackAnswer = {
      ...sampleAnswer,
      language: 'es',
      stages: [
        {
          stage: 'Q3',
          name: 'Hybrid search',
          feature: 'F4.3',
          status: 'ok',
          duration_ms: 20,
          summary: '1 candidate',
          data: {
            search_query: 'cuantos dias de vacaciones anuales',
            translated: false,
            translation_cached: false,
            translation_fallback: true,
            translation_fallback_reason: 'llm_unavailable',
          },
        },
      ],
    }
    const workLog = stagesToWorkLog(fallbackAnswer.stages, fallbackAnswer)
    render(
      <LocaleProvider defaultLocale="en">
        <WorkLog
          workLog={workLog}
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
  })
})
