/**
 * Pure contract adapters mapping Jurideazor REST payloads to UI view models.
 */

import {
  formatRefKeyLabel,
  formatTextDisplayTitle,
  parseArticleRef,
} from './client'

function formatDurationMs(ms) {
  const n = Number(ms) || 0
  if (n < 1000) return `${Math.round(n)} ms`
  return `${(n / 1000).toFixed(2)} s`
}

function splitParagraphs(text) {
  if (!text || typeof text !== 'string') return []
  return text
    .split(/\n+/)
    .map((line) => line.trim())
    .filter(Boolean)
}

function isNewerVersionLimitation(text) {
  if (!text) return false
  const low = text.toLowerCase()
  return (
    low.includes('version plus récente') ||
    low.includes('newer version') ||
    low.includes('توجد نسخة أحدث')
  )
}

// @feature F5.3  VERIFIER_CHECK_NAMES - canonical Q7 check names emitted by verifier.py
// @tests   frontend/tests/WorkbenchTabs.test.jsx
// @demo    npm run dev
export const VERIFIER_CHECK_NAMES = [
  'ref_exists',
  'in_force',
  'quote_substring',
  'numbers_grounded',
  'sentences_mapped',
  'newer_version_stated',
]

// @feature F6.5  stagesToWorkLog - adapts backend Q0..Q8 StageTrace list into WorkLog groups
// @tests   frontend/tests/client.test.js
// @demo    npm run dev
export function stagesToWorkLog(stages = [], answer = null) {
  /**
   * Convert backend StageTrace[] (Q0..Q8) and Answer retrieval/call metrics into WorkLog data.
   *
   * @param {Array<object>} stages - Ordered StageTrace entries from POST /api/ask.
   * @param {object|null} [answer] - Full Answer payload for retrieved scores and call totals.
   * @returns {object} WorkLog view model with grouped stages, latency, and telemetry.
   *
   * Example:
   *   stagesToWorkLog(answer.stages, answer)
   */
  const list = Array.isArray(stages) ? stages : []
  const byStage = {}
  list.forEach((tr) => {
    byStage[tr.stage] = tr
  })

  const groupDefs = [
    { id: 'understand', titleKey: 'worklog.groupUnderstand', stageIds: ['Q0', 'Q1'] },
    { id: 'retrieve', titleKey: 'worklog.groupRetrieve', stageIds: ['Q2', 'Q3', 'Q4'] },
    { id: 'compute', titleKey: 'worklog.groupCompute', stageIds: ['Q5'] },
    { id: 'draft', titleKey: 'worklog.groupDraft', stageIds: ['Q6'] },
    { id: 'verify', titleKey: 'worklog.groupVerify', stageIds: ['Q7', 'Q8'] },
  ]

  const retrieved = answer?.retrieved || []
  const q3Columns =
    retrieved.length > 0
      ? {
          filter_label: answer?.as_of_date || null,
          bm25: retrieved
            .filter((item) => item.method_scores?.bm25 !== undefined || (item.found_by || []).includes('bm25'))
            .slice(0, 5)
            .map((item) => ({
              art_id: item.ref,
              label: item.ref,
              rank: item.method_ranks?.bm25 ?? item.rank,
              score: Number((item.method_scores?.bm25 ?? item.score ?? 0).toFixed(3)),
            })),
          dense: retrieved
            .filter((item) => item.method_scores?.dense !== undefined || (item.found_by || []).includes('dense'))
            .slice(0, 5)
            .map((item) => ({
              art_id: item.ref,
              label: item.ref,
              rank: item.method_ranks?.dense ?? item.rank,
              score: Number((item.method_scores?.dense ?? item.score ?? 0).toFixed(3)),
            })),
          rrf: retrieved.slice(0, 5).map((item) => ({
            art_id: item.ref,
            label: item.ref,
            rank: item.rank,
            score: Number((item.score ?? 0).toFixed(4)),
          })),
        }
      : null

  const isNotImplementedSkip = (tr) =>
    tr?.status === 'skipped' &&
    String(tr?.summary || '')
      .toLowerCase()
      .includes('not implemented')

  const groups = groupDefs
    .map((g) => {
      const groupStages = g.stageIds
        .map((sid) => byStage[sid])
        .filter(Boolean)
        .map((tr) => {
          const isModelStage = tr.stage === 'Q1' || tr.stage === 'Q6'
          const data = tr.data || {}
          const hasTelemetry = Boolean(data.model_name || data.prompt_file || data.schema_name)
          return {
            id: tr.stage,
            name: tr.name,
            code_tag: `${tr.feature} · ${tr.stage}`,
            feature: tr.feature,
            actor: isModelStage ? 'model' : 'code',
            status: tr.status,
            is_unimplemented_skip: isNotImplementedSkip(tr),
            duration_ms: tr.duration_ms || 0,
            duration: formatDurationMs(tr.duration_ms || 0),
            summary: tr.summary || '',
            llm_calls: tr.llm_calls || 0,
            cached_calls: tr.cached_calls || 0,
            data,
            telemetry: hasTelemetry
              ? {
                  model_name: data.model_name || null,
                  cache_hit: data.cache_hit,
                  prompt_file: data.prompt_file || null,
                  schema_name: data.schema_name || null,
                  repair_attempts: data.repair_attempts ?? 0,
                }
              : null,
            q3_columns: tr.stage === 'Q3' ? q3Columns : null,
          }
        })
      if (groupStages.length === 0) return null
      const executed = groupStages.filter((s) => s.status === 'ok').length
      const failed = groupStages.filter((s) => s.status === 'failed').length
      const running = groupStages.filter((s) => s.status === 'running').length
      const groupStatus =
        failed > 0 ? 'failed' : running > 0 ? 'running' : executed > 0 ? 'done' : 'skipped'
      return {
        id: g.id,
        titleKey: g.titleKey,
        status: groupStatus,
        executedCount: executed,
        failedCount: failed,
        totalCount: groupStages.length,
        stages: groupStages,
      }
    })
    .filter(Boolean)

  const totalMs =
    answer?.elapsed_ms ?? list.reduce((acc, s) => acc + (Number(s.duration_ms) || 0), 0)
  const executedStages = list.filter((s) => s.status === 'ok').length
  const modelCalls = answer?.llm_calls ?? list.reduce((acc, s) => acc + (s.llm_calls || 0), 0)
  const cachedCalls =
    answer?.cached_calls ?? list.reduce((acc, s) => acc + (s.cached_calls || 0), 0)
  const repairRetries = answer?.verification?.attempt > 1 ? answer.verification.attempt - 1 : 0
  const q1Data = byStage.Q1?.data || {}
  const q3Data = byStage.Q3?.data || {}
  const schemaLanguage = answer?.language || null
  const languageInfo = {
    answer_language: schemaLanguage,
    question_language: q1Data.question_language || q3Data.question_language || null,
    search_query: q3Data.search_query || q3Data.query || q1Data.search_query_fr || null,
    translated: Boolean(q3Data.translated),
    translation_cached:
      q3Data.translation_cached !== undefined && q3Data.translation_cached !== null
        ? Boolean(q3Data.translation_cached)
        : q1Data.cache_hit !== undefined && q1Data.cache_hit !== null
          ? Boolean(q1Data.cache_hit)
          : null,
    translation_fallback: Boolean(q3Data.translation_fallback || q1Data.language_fallback),
    translation_fallback_reason:
      q3Data.translation_fallback_reason || q1Data.translation_fallback_reason || null,
  }

  return {
    total_ms: totalMs,
    total_duration: formatDurationMs(totalMs),
    steps_count: executedStages,
    total_stages: list.length,
    model_calls: modelCalls,
    cached_calls: cachedCalls,
    code_steps: list.filter((s) => s.status === 'ok' && s.stage !== 'Q1' && s.stage !== 'Q6').length,
    regenerations: repairRetries,
    language_info: languageInfo,
    groups,
  }
}

const STAGE_FEATURES = {
  Q0: 'F5.1',
  Q1: 'F5.1',
  Q2: 'F4.4',
  Q3: 'F4.3',
  Q4: 'F4.5',
  Q5: 'F5.4',
  Q6: 'F5.2',
  Q7: 'F5.3',
  Q8: 'F5.5',
}

// @feature F6.5  buildLiveWorkLog - builds a progressive WorkLog view model from streamed stage events
// @tests   frontend/tests/WorkLog.test.jsx
// @demo    npm run dev
export function buildLiveWorkLog(completedStages = [], currentStage = null) {
  /**
   * Merge completed StageTrace events with an optional currently-running stage for live WorkLog rendering.
   *
   * @param {Array<object>} completedStages - StageTrace objects already emitted by /api/ask/stream.
   * @param {{ stage: string, name?: string } | null} [currentStage] - Active stage_started descriptor.
   * @returns {object} WorkLog view model with current_stage and progressive groups.
   *
   * Example:
   *   buildLiveWorkLog([q0Trace], { stage: 'Q1', name: 'query_analysis' })
   */
  const byStage = new Map()
  ;(Array.isArray(completedStages) ? completedStages : []).forEach((tr) => {
    if (tr?.stage) byStage.set(tr.stage, tr)
  })
  if (currentStage?.stage) {
    const existing = byStage.get(currentStage.stage)
    byStage.set(currentStage.stage, {
      stage: currentStage.stage,
      name: currentStage.name || existing?.name || currentStage.stage,
      feature: existing?.feature || STAGE_FEATURES[currentStage.stage] || 'F5.5',
      status: 'running',
      duration_ms: existing?.duration_ms || 0,
      summary: existing?.summary || '',
      data: existing?.data || {},
      llm_calls: existing?.llm_calls || 0,
      cached_calls: existing?.cached_calls || 0,
    })
  }
  const orderedIds = ['Q0', 'Q1', 'Q2', 'Q3', 'Q4', 'Q5', 'Q6', 'Q7', 'Q8']
  const merged = orderedIds.map((sid) => byStage.get(sid)).filter(Boolean)
  const base = stagesToWorkLog(merged, null)
  return {
    ...base,
    current_stage: currentStage?.stage || null,
  }
}

// @feature F6.1  answerToTurn - adapts POST /api/ask Answer payload into a UI conversation turn
// @tests   frontend/tests/client.test.js
// @demo    npm run dev
export function answerToTurn(
  answer,
  {
    id = null,
    title = null,
    createdAt = null,
    personalDataWarning = false,
    personalDataCategories = [],
  } = {}
) {
  /**
   * Convert a REST Answer response and PII headers into a UI session turn object.
   *
   * @param {object} answer - Answer payload returned by POST /api/ask.
   * @param {object} [meta] - Optional turn metadata ({ id, title, createdAt, personalDataWarning, personalDataCategories }).
   * @returns {object} Session turn object suitable for rendering and localStorage persistence.
   *
   * Example:
   *   answerToTurn(apiResponse.answer, { personalDataWarning: apiResponse.personalDataWarning })
   */
  const turnId = id || `turn-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`
  const q0 = (answer?.stages || []).find((s) => s.stage === 'Q0')
  const q0Warn = Boolean(q0?.data?.personal_data_warning)
  const q0Cats = Array.isArray(q0?.data?.personal_data_categories)
    ? q0.data.personal_data_categories
    : []
  const piiCategories =
    personalDataCategories.length > 0 ? personalDataCategories : q0Cats
  const piiWarning = Boolean(personalDataWarning || q0Warn || piiCategories.length > 0)

  const citedByRef = {}
  ;(answer?.cited_articles || []).forEach((c) => {
    citedByRef[c.ref] = c
  })
  const retrievedByRef = {}
  ;(answer?.retrieved || []).forEach((r) => {
    retrievedByRef[r.ref] = r
  })

  const checks = answer?.verification?.checks || []
  const newerVersionCheckFailed = checks.some(
    (chk) => chk.name === 'newer_version_stated' && !chk.passed
  )
  const hasSuperseded =
    (answer?.cited_articles || []).some((c) => Boolean(c.superseded)) ||
    (answer?.retrieved || []).some((r) => Boolean(r.superseded_note)) ||
    (answer?.limitations || []).some(isNewerVersionLimitation) ||
    newerVersionCheckFailed

  const trimmedQuestion = (answer?.question || '').trim()
  const fallbackTitle =
    trimmedQuestion.length > 64 ? `${trimmedQuestion.slice(0, 61)}...` : trimmedQuestion

  return {
    id: turnId,
    title: title || fallbackTitle,
    user_prompt: answer?.question || '',
    language: answer?.language || 'fr',
    retained_date: answer?.as_of_date || null,
    created_at: createdAt || new Date().toISOString(),
    status: answer?.status || 'error',
    outcome:
      answer?.status === 'refused'
        ? 'refusal'
        : answer?.status === 'needs_clarification'
          ? 'clarifying'
          : answer?.status === 'retrieval_only'
            ? 'retrieval_only'
            : answer?.status === 'error'
              ? 'error'
              : answer?.as_of_date
                ? 'dated'
                : (answer?.derivation || []).length > 0
                  ? 'calculated'
                  : 'answered',
    piiWarning,
    piiCategories,
    hasSuperseded,
    follow_up: Boolean(answer?.follow_up),
    standalone_question: answer?.standalone_question || null,
    work_log: stagesToWorkLog(answer?.stages || [], answer),
    rawAnswer: answer,
    citedByRef,
    retrievedByRef,
  }
}

// @feature F6.2  buildCitationView - builds CitationTab/TimeMachineTab view model from API payloads
// @tests   frontend/tests/client.test.js
// @demo    npm run dev
export function buildCitationView(
  articleDetail,
  textDetail = null,
  selectedVersionId = null,
  highlightQuote = ''
) {
  /**
   * Combine ArticleDetailResponse and optional LegalTextDetailResponse for Citation/TimeMachine/Source tabs.
   *
   * @param {object|null} articleDetail - Response from GET /api/article/{ref_key}/{number}.
   * @param {object|null} [textDetail] - Response from GET /api/texts/{ref_key}.
   * @param {number|null} [selectedVersionId] - Explicitly selected version ID.
   * @param {string} [highlightQuote] - Optional verbatim claim quote to highlight.
   * @returns {object|null} Unified article inspection view model or null.
   *
   * Example:
   *   buildCitationView(articleDetail, textDetail, 12, 'verbatim quote')
   */
  if (!articleDetail) return null
  const parsed = parseArticleRef(articleDetail.ref)
  const versions = articleDetail.versions || []
  const relations = articleDetail.relations || []
  const currentVersion =
    versions.find((v) => v.version_id === selectedVersionId) ||
    versions[versions.length - 1] ||
    null
  const firstVer = versions[0] || currentVersion
  const textSummary = textDetail?.text || null
  const refKey = parsed?.refKey || firstVer?.ref_key || ''
  const number = parsed?.number || firstVer?.number || ''
  const normRank = textSummary?.norm_rank ?? firstVer?.norm_rank ?? 2
  const textTitle = formatTextDisplayTitle(
    refKey,
    textSummary?.title,
    textSummary?.number
  )

  const getIntroducingInfo = (version) => {
    if (!version) return null
    if (version.version_kind === 'amendment' && version.valid_from) {
      const rel = relations.find(
        (r) =>
          r.effective_date === version.valid_from &&
          (r.relation_type === 'modifies' || r.relation_type === 'completes')
      )
      if (rel) {
        return {
          refKey: rel.from_ref_key,
          label: formatRefKeyLabel(rel.from_ref_key),
          effectiveDate: rel.effective_date,
        }
      }
    }
    return {
      refKey,
      label: textTitle,
      effectiveDate: version.valid_from || textSummary?.date_signed || null,
    }
  }

  return {
    ref: articleDetail.ref,
    refKey,
    number,
    rank: normRank,
    textTitle,
    textKind: textSummary?.kind || firstVer?.text_kind || '',
    textNumber: textSummary?.number || null,
    dateSigned: textSummary?.date_signed || null,
    joYear: textSummary?.jo_year ?? null,
    joNumber: textSummary?.jo_number ?? null,
    sourceDocumentId:
      currentVersion?.source_document_id ?? textSummary?.source_document_id ?? null,
    sourceUrl: textDetail?.source_url || null,
    sourceDocumentTitle: textDetail?.source_document_title || null,
    extractionMethod: textDetail?.extraction_method || null,
    pageCount: textDetail?.page_count ?? null,
    sha256: textDetail?.sha256 || null,
    versions,
    currentVersion,
    latestVersion: versions[versions.length - 1] || null,
    relations,
    lookup: articleDetail.lookup || null,
    highlightQuote: highlightQuote || '',
    getIntroducingInfo,
    paragraphs:
      currentVersion?.paragraphs?.length > 0
        ? currentVersion.paragraphs
        : splitParagraphs(currentVersion?.content),
  }
}

// @feature F6.6  compareEvalRuns - computes metric deltas and per-question changes between two RunReports
// @tests   frontend/tests/client.test.js
// @demo    npm run dev
export function compareEvalRuns(beforeReport, afterReport) {
  /**
   * Compare two saved RunReport payloads of the same split into metric deltas and question changes.
   *
   * @param {object} beforeReport - Baseline RunReport from GET /api/eval/runs/{id}.
   * @param {object} afterReport - Target RunReport from GET /api/eval/runs/{id}.
   * @returns {object} Comparison payload ({ compatible, reason, deltas, changes }).
   *
   * Example:
   *   compareEvalRuns(run1, run2)
   */
  if (!beforeReport || !afterReport) {
    return { compatible: false, reason: 'missing_report', deltas: [], changes: [] }
  }
  if (beforeReport.config?.split !== afterReport.config?.split) {
    return { compatible: false, reason: 'split_mismatch', deltas: [], changes: [] }
  }

  const bSum = beforeReport.summary || {}
  const aSum = afterReport.summary || {}
  const metricDefs = [
    { key: 'hit_at_1', labelKey: 'eval.metricRecall1', format: 'float3' },
    { key: 'hit_at_3', labelKey: 'eval.metricRecall3', format: 'float3' },
    { key: 'hit_at_5', labelKey: 'eval.metricRecall5', format: 'float3' },
    { key: 'mrr', labelKey: 'eval.metricMrr', format: 'float3' },
    { key: 'citation_validity', labelKey: 'eval.metricCitation', format: 'float3' },
    { key: 'refusal_accuracy', labelKey: 'eval.metricRefusal', format: 'float3' },
    { key: 'skipped', labelKey: 'eval.metricSkipped', format: 'int' },
  ]

  const deltas = metricDefs.map((m) => {
    const bv = bSum[m.key]
    const av = aSum[m.key]
    const bothNumeric = typeof bv === 'number' && typeof av === 'number'
    return {
      key: m.key,
      labelKey: m.labelKey,
      format: m.format,
      before: bv ?? null,
      after: av ?? null,
      delta: bothNumeric ? av - bv : null,
    }
  })

  const bMap = new Map((beforeReport.outcomes || []).map((o) => [o.external_id, o]))
  const aMap = new Map((afterReport.outcomes || []).map((o) => [o.external_id, o]))
  const allIds = Array.from(new Set([...bMap.keys(), ...aMap.keys()]))

  const changes = allIds.map((id) => {
    const bOut = bMap.get(id)
    const aOut = aMap.get(id)
    let trend = 'same'
    if (!bOut || !aOut) {
      trend = 'changed'
    } else if (aOut.status === 'skipped' || bOut.status === 'skipped') {
      trend = 'skipped'
    } else if (aOut.status === 'failed' || bOut.status === 'failed') {
      trend = 'failed'
    } else if (typeof bOut.score === 'number' && typeof aOut.score === 'number') {
      if (aOut.score > bOut.score + 1e-9) trend = 'improved'
      else if (aOut.score < bOut.score - 1e-9) trend = 'regressed'
    } else if (bOut.rank_of_expected !== aOut.rank_of_expected) {
      if (aOut.rank_of_expected != null && (bOut.rank_of_expected == null || aOut.rank_of_expected < bOut.rank_of_expected)) {
        trend = 'improved'
      } else {
        trend = 'regressed'
      }
    }
    return {
      external_id: id,
      before: bOut || null,
      after: aOut || null,
      trend,
    }
  })

  return { compatible: true, reason: null, deltas, changes }
}
