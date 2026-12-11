/**
 * REST API client for communicating with the Jurideazor FastAPI backend.
 */

// @feature X3  ApiError - typed error wrapper for REST API and network failures
// @tests   frontend/tests/client.test.js
// @demo    npm run dev
export class ApiError extends Error {
  /**
   * Represent a structured HTTP or network error returned by the Jurideazor API.
   *
   * @param {object} opts - Error details ({ status, message, detail, feature, owner, isNetwork }).
   * @returns {ApiError} Error instance with classification helpers.
   *
   * Example:
   *   new ApiError({ status: 501, message: 'not available yet', feature: 'F4.5', owner: 'Moundji' })
   */
  constructor({
    status = 0,
    message = 'Request failed',
    detail = null,
    feature = null,
    owner = null,
    isNetwork = false,
  } = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
    this.feature = feature
    this.owner = owner
    this.isNetwork = isNetwork
    this.isNotAvailable = status === 501
    this.isValidation = status === 422
    this.isUnavailable = status === 503
  }
}

// @feature X2  parseArticleRef - splits canonical "<ref_key>#<number>" strings
// @tests   frontend/tests/client.test.js
// @demo    npm run dev
export function parseArticleRef(ref) {
  /**
   * Split a canonical article reference ("<ref_key>#<number>") into refKey and number.
   *
   * @param {string} ref - Canonical article reference string.
   * @returns {{ refKey: string, number: string } | null} Parsed parts or null if invalid.
   *
   * Example:
   *   parseArticleRef('loi-90-11#33 bis') // => { refKey: 'loi-90-11', number: '33 bis' }
   */
  if (!ref || typeof ref !== 'string') return null
  const idx = ref.lastIndexOf('#')
  if (idx <= 0 || idx === ref.length - 1) return null
  const refKey = ref.slice(0, idx).trim()
  const number = ref.slice(idx + 1).trim()
  if (!refKey || !number) return null
  return { refKey, number }
}

// @feature X2  formatRefKeyLabel - formats a ref_key slug into a readable fallback label
// @tests   frontend/tests/client.test.js
// @demo    npm run dev
export function formatRefKeyLabel(refKey) {
  /**
   * Format a legal_text ref_key slug (such as "loi-90-11") into a clean display label.
   *
   * @param {string} refKey - Canonical legal text slug.
   * @returns {string} Readable title-cased label.
   *
   * Example:
   *   formatRefKeyLabel('loi-90-11') // => 'Loi 90-11'
   */
  if (!refKey || typeof refKey !== 'string') return ''
  const parts = refKey.split('-')
  if (parts.length === 0) return refKey
  const head = parts[0].charAt(0).toUpperCase() + parts[0].slice(1)
  if (parts.length === 1) return head
  const tail = parts.slice(1)
  if (tail.every((p) => /^\d+$/.test(p))) {
    return `${head} ${tail.join('-')}`
  }
  return `${head} ${tail.join(' ')}`
}

// @feature X2  formatTextDisplayTitle - combines legal text number with its statutory title
// @tests   frontend/tests/client.test.js
// @demo    npm run dev
export function formatTextDisplayTitle(refKey, title, number = null) {
  /**
   * Format a legal text heading that always includes the law/ordinance number when available.
   *
   * @param {string} refKey - Canonical ref_key (e.g. "loi-90-11").
   * @param {string|null|undefined} title - Stored statutory title fragment or full title.
   * @param {string|null|undefined} [number] - Optional statutory number (e.g. "90-11").
   * @returns {string} Display title without duplicating the number.
   *
   * Example:
   *   formatTextDisplayTitle('loi-90-11', 'relative aux relations de travail', '90-11')
   */
  const cleanTitle = (title || '').trim()
  const baseLabel = formatRefKeyLabel(refKey)
  const numberedLabel = baseLabel.replace(/\s+(\d{2,4}-\d{1,3})$/, ' n° $1')
  if (!cleanTitle) return numberedLabel
  const numMatch =
    (number && String(number).trim()) ||
    (refKey ? (refKey.match(/\d{2,4}-\d{1,3}/) || [])[0] : null)
  if (!numMatch) return cleanTitle
  if (cleanTitle.toLowerCase().includes(numMatch.toLowerCase())) {
    return cleanTitle
  }
  return `${numberedLabel} — ${cleanTitle}`
}

async function parseErrorResponse(response) {
  let payload
  try {
    payload = await response.json()
  } catch {
    payload = null
  }
  const detail = payload?.detail ?? payload
  if (response.status === 501 && detail && typeof detail === 'object') {
    return new ApiError({
      status: 501,
      message: detail.message || `Not available yet (${detail.feature || 'pending'})`,
      detail,
      feature: detail.feature || null,
      owner: detail.owner || null,
    })
  }
  if (Array.isArray(detail)) {
    const first = detail[0]
    const msg = first?.msg || response.statusText || `HTTP ${response.status}`
    return new ApiError({ status: response.status, message: msg, detail })
  }
  if (detail && typeof detail === 'object') {
    return new ApiError({
      status: response.status,
      message: detail.message || detail.detail || response.statusText || `HTTP ${response.status}`,
      detail,
      feature: detail.feature || null,
      owner: detail.owner || null,
    })
  }
  return new ApiError({
    status: response.status,
    message: typeof detail === 'string' && detail ? detail : response.statusText || `HTTP ${response.status}`,
    detail,
  })
}

async function requestJson(url, options = {}) {
  let response
  try {
    response = await fetch(url, options)
  } catch (err) {
    if (err?.name === 'AbortError') throw err
    throw new ApiError({
      status: 0,
      message: err?.message || 'Network connection failed',
      isNetwork: true,
    })
  }
  if (!response.ok) {
    throw await parseErrorResponse(response)
  }
  return {
    data: await response.json(),
    headers: response.headers,
  }
}

function buildQuery(params) {
  const sp = new URLSearchParams()
  Object.entries(params).forEach(([k, v]) => {
    if (v !== null && v !== undefined && v !== '') {
      sp.set(k, String(v))
    }
  })
  const qs = sp.toString()
  return qs ? `?${qs}` : ''
}

// @feature X3  getHealth - fetches service, database lock, and index readiness status
// @tests   frontend/tests/client.test.js
// @demo    npm run dev
export async function getHealth({ signal } = {}) {
  /**
   * Query GET /api/health for database availability, lock state, and index readiness.
   *
   * @param {object} [opts] - Optional AbortSignal wrapper ({ signal }).
   * @returns {Promise<object>} HealthResponse JSON payload.
   *
   * Example:
   *   const health = await getHealth()
   */
  const { data } = await requestJson('/api/health', { signal })
  return data
}

function extractPiiMeta(answer, headers) {
  const headerWarn = headers?.get?.('X-Personal-Data-Warning') === 'true'
  const headerCatsRaw = headers?.get?.('X-Personal-Data-Categories') || ''
  const headerCats = headerCatsRaw
    .split(',')
    .map((s) => s.trim())
    .filter(Boolean)
  const q0 = (answer?.stages || []).find((s) => s.stage === 'Q0')
  const q0Warn = Boolean(q0?.data?.personal_data_warning)
  const q0Cats = Array.isArray(q0?.data?.personal_data_categories)
    ? q0.data.personal_data_categories
    : []
  const personalDataCategories = headerCats.length > 0 ? headerCats : q0Cats
  return {
    personalDataWarning: headerWarn || q0Warn || personalDataCategories.length > 0,
    personalDataCategories,
  }
}

function buildAskBody({
  question,
  as_of_date = null,
  language = null,
  history = [],
  conversation_id = null,
  debug = true,
  scope_ref_keys = null,
}) {
  const payload = {
    question,
    as_of_date,
    language,
    history: Array.isArray(history) ? history : [],
    conversation_id: conversation_id || null,
    debug,
  }
  if (Array.isArray(scope_ref_keys) && scope_ref_keys.length > 0) {
    payload.scope_ref_keys = scope_ref_keys
  }
  return JSON.stringify(payload)
}

// @feature F5.5  askQuestion - submits a legal question to POST /api/ask
// @tests   frontend/tests/client.test.js
// @demo    npm run dev
export async function askQuestion(
  {
    question,
    as_of_date = null,
    language = null,
    history = [],
    conversation_id = null,
    debug = true,
    scope_ref_keys = null,
  },
  { signal } = {}
) {
  /**
   * Submit a legal question (and optional history) to POST /api/ask and parse E22 PII headers.
   *
   * @param {object} payload - AskRequest fields ({ question, as_of_date, language, history, conversation_id, debug, scope_ref_keys }).
   * @param {object} [opts] - Optional AbortSignal wrapper ({ signal }).
   * @returns {Promise<{ answer: object, personalDataWarning: boolean, personalDataCategories: string[] }>}
   *
   * Example:
   *   const { answer } = await askQuestion({ question: 'Droit au congé ?' })
   */
  const { data, headers } = await requestJson('/api/ask', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: buildAskBody({
      question,
      as_of_date,
      language,
      history,
      conversation_id,
      debug,
      scope_ref_keys,
    }),
    signal,
  })
  return {
    answer: data,
    ...extractPiiMeta(data, headers),
  }
}

// @feature F5.5  askQuestionStream - streams NDJSON stage events from POST /api/ask/stream with /api/ask fallback
// @tests   frontend/tests/client.test.js
// @demo    npm run dev
export async function askQuestionStream(
  payload,
  { signal, onEvent } = {}
) {
  /**
   * Stream live Q0..Q8 stage events and final Answer from POST /api/ask/stream.
   * Falls back silently to POST /api/ask if the stream fails before the first event.
   *
   * @param {object} payload - AskRequest fields ({ question, as_of_date, language, history, conversation_id, debug }).
   * @param {object} [opts] - Optional { signal, onEvent } callbacks.
   * @returns {Promise<{ answer: object, personalDataWarning: boolean, personalDataCategories: string[] }>}
   *
   * Example:
   *   const res = await askQuestionStream({ question: 'Fake?' }, { onEvent: handleEvent })
   */
  let response
  try {
    response = await fetch('/api/ask/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: buildAskBody(payload),
      signal,
    })
  } catch (err) {
    if (err?.name === 'AbortError') throw err
    return askQuestion(payload, { signal })
  }

  if (!response.ok) {
    if (response.status === 422) {
      throw await parseErrorResponse(response)
    }
    return askQuestion(payload, { signal })
  }

  if (!response.body || typeof response.body.getReader !== 'function') {
    return askQuestion(payload, { signal })
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  let receivedFirstEvent = false
  let finalAnswer = null

  const processLine = (rawLine) => {
    const trimmed = rawLine.trim()
    if (!trimmed) return
    const event = JSON.parse(trimmed)
    receivedFirstEvent = true
    if (event.type === 'stage_started' || event.type === 'stage') {
      onEvent?.(event)
    } else if (event.type === 'answer') {
      finalAnswer = event.answer
    } else if (event.type === 'error') {
      throw new ApiError({
        status: 500,
        message: event.detail || 'Pipeline stream error',
        detail: event.detail,
      })
    }
  }

  try {
    while (true) {
      if (signal?.aborted) {
        const abortErr = new Error('Aborted')
        abortErr.name = 'AbortError'
        throw abortErr
      }
      const { value, done } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() ?? ''
      for (const line of lines) {
        processLine(line)
      }
    }
    buffer += decoder.decode()
    if (buffer.trim()) {
      processLine(buffer)
    }
  } catch (err) {
    try {
      await reader.cancel()
    } catch {
      /* ignore cancel error */
    }
    if (err?.name === 'AbortError') throw err
    if (!receivedFirstEvent) {
      return askQuestion(payload, { signal })
    }
    throw err
  }

  if (!finalAnswer) {
    if (!receivedFirstEvent) {
      return askQuestion(payload, { signal })
    }
    throw new ApiError({
      status: 500,
      message: 'Stream ended without an answer',
    })
  }

  return {
    answer: finalAnswer,
    ...extractPiiMeta(finalAnswer, response.headers),
  }
}

// @feature F6.2  getArticleDetail - fetches versions, relations, and as_of lookup for an article
// @tests   frontend/tests/client.test.js
// @demo    npm run dev
export async function getArticleDetail(refKey, number, { asOf = null, signal } = {}) {
  /**
   * Fetch ordered versions, incoming relations, and optional as_of lookup for ref_key#number.
   *
   * @param {string} refKey - Legal text ref_key slug.
   * @param {string} number - Article number string.
   * @param {object} [opts] - Optional { asOf, signal }.
   * @returns {Promise<object>} ArticleDetailResponse JSON payload.
   *
   * Example:
   *   await getArticleDetail('loi-90-11', '33', { asOf: '2025-01-01' })
   */
  const qs = buildQuery({ as_of: asOf })
  const { data } = await requestJson(
    `/api/article/${encodeURIComponent(refKey)}/${encodeURIComponent(number)}${qs}`,
    { signal }
  )
  return data
}

// @feature F3.4  getArticleDiff - fetches word-level diff between two article versions
// @tests   frontend/tests/client.test.js
// @demo    npm run dev
export async function getArticleDiff(
  refKey,
  number,
  fromVersionId,
  toVersionId,
  { signal } = {}
) {
  /**
   * Fetch word-level diff segments between two version IDs of the same article.
   *
   * @param {string} refKey - Legal text ref_key slug.
   * @param {string} number - Article number string.
   * @param {number} fromVersionId - Initial version ID.
   * @param {number} toVersionId - Target version ID.
   * @param {object} [opts] - Optional { signal }.
   * @returns {Promise<object>} VersionDiff JSON payload.
   *
   * Example:
   *   await getArticleDiff('loi-90-11', '33', 1, 2)
   */
  const qs = buildQuery({
    from_version_id: fromVersionId,
    to_version_id: toVersionId,
  })
  const { data } = await requestJson(
    `/api/article/${encodeURIComponent(refKey)}/${encodeURIComponent(number)}/diff${qs}`,
    { signal }
  )
  return data
}

// @feature F3.4  getVersionsDiff - fetches word-level diff between any two article version IDs
// @tests   frontend/tests/client.test.js
// @demo    npm run dev
export async function getVersionsDiff(
  fromVersionId,
  toVersionId,
  { signal } = {}
) {
  /**
   * Fetch word-level diff segments between any two article version IDs (including cross-text).
   *
   * @param {number} fromVersionId - Initial version ID.
   * @param {number} toVersionId - Target version ID.
   * @param {object} [opts] - Optional { signal }.
   * @returns {Promise<object>} VersionDiff JSON payload.
   *
   * Example:
   *   await getVersionsDiff(29, 180)
   */
  const qs = buildQuery({
    from_version_id: fromVersionId,
    to_version_id: toVersionId,
  })
  const { data } = await requestJson(`/api/diff${qs}`, { signal })
  return data
}

// @feature F6.4  getGraph - fetches legal text graph nodes and edges
// @tests   frontend/tests/client.test.js
// @demo    npm run dev
export async function getGraph({ refKey = null, asOf = null, signal } = {}) {
  /**
   * Query GET /api/graph with optional ref_key and as_of filters.
   *
   * @param {object} [opts] - Optional { refKey, asOf, signal }.
   * @returns {Promise<object>} GraphData JSON payload (or throws ApiError 501).
   *
   * Example:
   *   await getGraph({ refKey: 'loi-90-11' })
   */
  const qs = buildQuery({ ref_key: refKey, as_of: asOf })
  const { data } = await requestJson(`/api/graph${qs}`, { signal })
  return data
}

// @feature F7.2  runEvaluation - triggers an offline evaluation benchmark run
// @tests   frontend/tests/client.test.js
// @demo    npm run dev
export async function runEvaluation({ config, store = true }, { signal } = {}) {
  /**
   * Execute POST /api/eval/run with the provided RunConfig and optional persistence.
   *
   * @param {object} payload - EvalRunRequest ({ config, store }).
   * @param {object} [opts] - Optional { signal }.
   * @returns {Promise<object>} RunReport JSON payload.
   *
   * Example:
   *   await runEvaluation({ config: { name: 'dev-bm25', retriever: 'bm25', split: 'dev' } })
   */
  const { data } = await requestJson('/api/eval/run', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ config, store }),
    signal,
  })
  return data
}

// @feature F7.2  listEvalRuns - lists stored evaluation runs from SQLite
// @tests   frontend/tests/client.test.js
// @demo    npm run dev
export async function listEvalRuns({ split = null, limit = 50, signal } = {}) {
  /**
   * Fetch stored evaluation runs from GET /api/eval/runs ordered newest first.
   *
   * @param {object} [opts] - Optional { split, limit, signal }.
   * @returns {Promise<object>} EvalRunsListResponse ({ runs }).
   *
   * Example:
   *   await listEvalRuns({ split: 'dev', limit: 20 })
   */
  const qs = buildQuery({ split, limit })
  const { data } = await requestJson(`/api/eval/runs${qs}`, { signal })
  return data
}

// @feature F7.2  getEvalRun - loads a stored evaluation RunReport by ID
// @tests   frontend/tests/client.test.js
// @demo    npm run dev
export async function getEvalRun(runId, { signal } = {}) {
  /**
   * Fetch a full RunReport by run_id from GET /api/eval/runs/{run_id}.
   *
   * @param {number} runId - Positive integer evaluation run ID.
   * @param {object} [opts] - Optional { signal }.
   * @returns {Promise<object>} RunReport JSON payload.
   *
   * Example:
   *   await getEvalRun(1)
   */
  const { data } = await requestJson(`/api/eval/runs/${runId}`, { signal })
  return data
}

// @feature F2.6  listReviewItems - lists human review queue items and progress
// @tests   frontend/tests/client.test.js
// @demo    npm run dev
export async function listReviewItems(
  { kind = null, status = 'open', limit = 50, signal } = {}
) {
  /**
   * Fetch review queue items and progress counters from GET /api/review/items.
   *
   * @param {object} [opts] - Optional { kind, status, limit, signal }.
   * @returns {Promise<object>} ReviewItemsResponse (or throws ApiError 501).
   *
   * Example:
   *   await listReviewItems({ kind: 'relation', status: 'open' })
   */
  const qs = buildQuery({ kind, status, limit })
  const { data } = await requestJson(`/api/review/items${qs}`, { signal })
  return data
}

// @feature F2.6  submitReviewDecision - submits a human reviewer decision
// @tests   frontend/tests/client.test.js
// @demo    npm run dev
export async function submitReviewDecision(kind, itemId, decision, { signal } = {}) {
  /**
   * Submit accept, reject, or edit decision to POST /api/review/{kind}/{item_id}.
   *
   * @param {string} kind - ReviewKind ('relation' | 'rule_card' | 'concept_tag' | 'boundary').
   * @param {number} itemId - Positive integer item ID.
   * @param {object} decision - ReviewDecision ({ decision, reviewer, edited_text }).
   * @param {object} [opts] - Optional { signal }.
   * @returns {Promise<object>} Updated ReviewItem JSON payload.
   *
   * Example:
   *   await submitReviewDecision('relation', 1, { decision: 'accept', reviewer: 'akram' })
   */
  const { data } = await requestJson(
    `/api/review/${encodeURIComponent(kind)}/${itemId}`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ decision }),
      signal,
    }
  )
  return data
}

// @feature F1.5  runCollection - triggers corpus collection pipeline
// @tests   frontend/tests/client.test.js
// @demo    npm run dev
export async function runCollection({ source = null, dry_run = false } = {}, { signal } = {}) {
  /**
   * Trigger collection via POST /api/collect/run.
   *
   * @param {object} [payload] - CollectRunRequest ({ source, dry_run }).
   * @param {object} [opts] - Optional { signal }.
   * @returns {Promise<object>} CollectRunResponse (or throws ApiError 501).
   *
   * Example:
   *   await runCollection({ dry_run: true })
   */
  const { data } = await requestJson('/api/collect/run', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ source, dry_run }),
    signal,
  })
  return data
}

// @feature X2  getCorpusStats - fetches aggregate corpus statistics and sources
// @tests   frontend/tests/client.test.js
// @demo    npm run dev
export async function getCorpusStats({ signal } = {}) {
  /**
   * Fetch aggregate corpus inventory, index counts, and registered sources from GET /api/corpus/stats.
   *
   * @param {object} [opts] - Optional { signal }.
   * @returns {Promise<object>} CorpusStatsResponse JSON payload.
   *
   * Example:
   *   await getCorpusStats()
   */
  const { data } = await requestJson('/api/corpus/stats', { signal })
  return data
}

// @feature X2  listTexts - lists legal texts in the corpus with filters
// @tests   frontend/tests/client.test.js
// @demo    npm run dev
export async function listTexts(
  { kind = null, language = null, limit = 200, offset = 0, signal } = {}
) {
  /**
   * List legal texts in the corpus from GET /api/texts.
   *
   * @param {object} [opts] - Optional { kind, language, limit, offset, signal }.
   * @returns {Promise<object>} CorpusTextsResponse ({ items, total, limit, offset }).
   *
   * Example:
   *   await listTexts({ limit: 50 })
   */
  const qs = buildQuery({ kind, language, limit, offset })
  const { data } = await requestJson(`/api/texts${qs}`, { signal })
  return data
}

// @feature X2  getTextDetail - fetches full reading view for one legal text
// @tests   frontend/tests/client.test.js
// @demo    npm run dev
export async function getTextDetail(refKey, { signal } = {}) {
  /**
   * Fetch structural units, articles, relations, and source details from GET /api/texts/{ref_key}.
   *
   * @param {string} refKey - Legal text ref_key slug.
   * @param {object} [opts] - Optional { signal }.
   * @returns {Promise<object>} LegalTextDetailResponse JSON payload.
   *
   * Example:
   *   await getTextDetail('loi-90-11')
   */
  const { data } = await requestJson(`/api/texts/${encodeURIComponent(refKey)}`, {
    signal,
  })
  return data
}

// @feature F6.1  searchArticles - searches corpus articles for command palette autocomplete
// @tests   frontend/tests/client.test.js
// @demo    npm run dev
export async function searchArticles({ q = '', limit = 20, signal } = {}) {
  /**
   * Search corpus articles via GET /api/articles?q=...&limit=...
   *
   * @param {object} [opts] - Optional { q, limit, signal }.
   * @returns {Promise<object>} ArticleSearchResponse ({ items, total }).
   *
   * Example:
   *   await searchArticles({ q: '73-4', limit: 10 })
   */
  const qs = buildQuery({ q, limit })
  const { data } = await requestJson(`/api/articles${qs}`, { signal })
  return data
}

// @feature F6.2  sourceDocumentPageUrl - builds REST URL for a PDF page facsimile PNG
// @tests   frontend/tests/client.test.js
// @demo    npm run dev
export function sourceDocumentPageUrl(docId, pageNum) {
  /**
   * Build the image URL for one rendered official PDF page facsimile.
   *
   * @param {number|string} docId - source_document primary key id.
   * @param {number|string} pageNum - 1-based page number inside the PDF.
   * @returns {string} API path serving image/png.
   *
   * Example:
   *   sourceDocumentPageUrl(1, 10) // => '/api/source-documents/1/page/10'
   */
  return `/api/source-documents/${encodeURIComponent(docId)}/page/${encodeURIComponent(pageNum)}`
}
