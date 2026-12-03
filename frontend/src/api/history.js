/**
 * Pure conversation history, clarification formatting, and v1->v2 storage migration helpers.
 */

export const STORAGE_KEY_V1 = 'juri_session_turns_v1'
export const STORAGE_KEY_V2 = 'juri_conversations_v2'
export const MAX_STORED_CONVERSATIONS = 20
export const MAX_HISTORY_TURNS = 3

function isUnsupportedLanguageAnswer(answer) {
  if (!answer || answer.status !== 'refused') return false
  const low = String(answer.refusal_reason || '').toLowerCase()
  return (
    low.includes('unsupported_language') ||
    low.includes('unsupported language') ||
    low.includes('langue non support')
  )
}

// @feature F6.1  newConversationId - generates a backend-valid client conversation identifier
// @tests   frontend/tests/history.test.js
// @demo    npm run dev
export function newConversationId() {
  /**
   * Generate a unique conversation ID matching ^[A-Za-z0-9_-]{1,64}$.
   *
   * @returns {string} Valid conversation identifier.
   *
   * Example:
   *   const id = newConversationId()
   */
  if (typeof globalThis.crypto?.randomUUID === 'function') {
    return globalThis.crypto.randomUUID()
  }
  const stamp = Date.now().toString(36)
  const rand = Math.random().toString(36).slice(2, 10)
  return `conv-${stamp}-${rand}`
}

// @feature F6.1  buildTurnFromAnswer - maps an Answer payload to the backend Turn history contract
// @tests   frontend/tests/history.test.js
// @demo    npm run dev
export function buildTurnFromAnswer(answer) {
  /**
   * Convert a finished REST Answer into a backend Turn object for AskRequest.history.
   * Returns null for error answers, unsupported-language refusals, or empty questions.
   *
   * @param {object|null} answer - Raw Answer object from /api/ask or /api/ask/stream.
   * @returns {object|null} Turn payload or null if ineligible for history.
   *
   * Example:
   *   buildTurnFromAnswer(answer)
   */
  if (!answer || typeof answer !== 'object') return null
  const question = typeof answer.question === 'string' ? answer.question.trim() : ''
  if (!question) return null
  if (answer.status === 'error' || !answer.status) return null
  if (isUnsupportedLanguageAnswer(answer)) return null

  const citedRefs = Array.isArray(answer.cited_articles)
    ? answer.cited_articles
        .map((c) => (typeof c?.ref === 'string' ? c.ref.trim() : ''))
        .filter(Boolean)
        .slice(0, 5)
    : []

  return {
    question: question.slice(0, 2000),
    language: typeof answer.language === 'string' && answer.language ? answer.language : null,
    answer_status: answer.status,
    short_answer: typeof answer.short_answer === 'string' ? answer.short_answer.slice(0, 600) : '',
    clarification_question:
      typeof answer.clarification_question === 'string' && answer.clarification_question.trim()
        ? answer.clarification_question.trim().slice(0, 300)
        : null,
    cited_refs: citedRefs,
    as_of_date: typeof answer.as_of_date === 'string' && answer.as_of_date ? answer.as_of_date : null,
    standalone_question:
      typeof answer.standalone_question === 'string' && answer.standalone_question.trim()
        ? answer.standalone_question.trim().slice(0, 2000)
        : null,
  }
}

// @feature F6.1  buildHistory - builds the last 3 valid Turn objects from a thread's UI turns
// @tests   frontend/tests/history.test.js
// @demo    npm run dev
export function buildHistory(turns = []) {
  /**
   * Filter out errors, unsupported-language turns, and incomplete turns, then map the last 3
   * finished turns into backend Turn objects.
   *
   * @param {Array<object>} turns - Ordered UI turn objects in the active conversation.
   * @returns {Array<object>} Up to 3 Turn payloads for AskRequest.history.
   *
   * Example:
   *   buildHistory(activeTurns)
   */
  if (!Array.isArray(turns) || turns.length === 0) return []
  const mapped = []
  for (const turn of turns) {
    if (!turn || typeof turn !== 'object') continue
    if (turn.outcome === 'error' || turn.outcome === 'unsupported_language') continue
    if (turn.status === 'error') continue
    const converted = buildTurnFromAnswer(turn.rawAnswer)
    if (converted) {
      mapped.push(converted)
    }
  }
  return mapped.slice(-MAX_HISTORY_TURNS)
}

// @feature F6.1  formatClarificationReply - renders structured or free-text clarification input as one message
// @tests   frontend/tests/history.test.js
// @demo    npm run dev
export function formatClarificationReply(values) {
  /**
   * Convert ClarificationCard form values into a concise reply string sent with conversation history.
   *
   * @param {object} values - Either { freeText } or field-name -> value map.
   * @returns {string} Trimmed user reply string.
   *
   * Example:
   *   formatClarificationReply({ freeText: '3 cycles beta' }) // => '3 cycles beta'
   */
  if (!values || typeof values !== 'object') return ''
  if (typeof values.freeText === 'string' && values.freeText.trim()) {
    return values.freeText.trim()
  }
  return Object.entries(values)
    .filter(([, val]) => val !== null && val !== undefined && String(val).trim() !== '')
    .map(([key, val]) => `${key}: ${String(val).trim()}`)
    .join(', ')
}

function pruneConversationsState(state) {
  const conversations = Array.isArray(state?.conversations)
    ? state.conversations.slice(0, MAX_STORED_CONVERSATIONS)
    : []
  const keepTurnIds = new Set()
  conversations.forEach((conv) => {
    ;(conv.turnIds || []).forEach((tid) => keepTurnIds.add(tid))
  })
  const turnsMap = {}
  const rawMap = state?.turnsMap && typeof state.turnsMap === 'object' ? state.turnsMap : {}
  keepTurnIds.forEach((tid) => {
    if (rawMap[tid]) {
      turnsMap[tid] = rawMap[tid]
    }
  })
  return { conversations, turnsMap }
}

// @feature F6.1  migrateV1ToV2 - converts legacy per-turn localStorage data into v2 conversations
// @tests   frontend/tests/history.test.js
// @demo    npm run dev
export function migrateV1ToV2(v1Data) {
  /**
   * Transform legacy juri_session_turns_v1 { recents, turnsMap } into one-turn conversations.
   *
   * @param {object|null} v1Data - Parsed v1 localStorage payload.
   * @returns {{ conversations: Array<object>, turnsMap: Record<string, object> }} Migrated v2 state.
   *
   * Example:
   *   migrateV1ToV2({ recents: [{ id: 't1', title: 'Q1' }], turnsMap: { t1: {...} } })
   */
  if (!v1Data || typeof v1Data !== 'object') {
    return { conversations: [], turnsMap: {} }
  }
  const turnsMap =
    v1Data.turnsMap && typeof v1Data.turnsMap === 'object' ? { ...v1Data.turnsMap } : {}
  const recents = Array.isArray(v1Data.recents) ? v1Data.recents : []
  const seen = new Set()
  const conversations = []

  const pushOneTurnConv = (turnId, fallbackTitle, fallbackCreated) => {
    if (!turnId || seen.has(turnId) || !turnsMap[turnId]) return
    seen.add(turnId)
    const turn = turnsMap[turnId]
    const created = turn.created_at || fallbackCreated || new Date().toISOString()
    conversations.push({
      id: newConversationId(),
      title: fallbackTitle || turn.title || turn.user_prompt || 'Question',
      created_at: created,
      updated_at: created,
      turnIds: [turnId],
    })
  }

  recents.forEach((rec) => {
    pushOneTurnConv(rec?.id, rec?.title, rec?.created_at)
  })
  Object.keys(turnsMap).forEach((turnId) => {
    pushOneTurnConv(turnId, null, null)
  })

  return pruneConversationsState({ conversations, turnsMap })
}

// @feature F6.1  loadConversationsState - loads v2 conversations or migrates v1 once on startup
// @tests   frontend/tests/history.test.js
// @demo    npm run dev
export function loadConversationsState(storage = globalThis.localStorage) {
  /**
   * Read juri_conversations_v2 from storage, falling back to a one-time v1 migration if absent.
   *
   * @param {Storage} [storage] - Browser storage implementation (defaults to localStorage).
   * @returns {{ conversations: Array<object>, turnsMap: Record<string, object> }} Conversation store.
   *
   * Example:
   *   const state = loadConversationsState()
   */
  if (!storage) return { conversations: [], turnsMap: {} }
  try {
    const rawV2 = storage.getItem(STORAGE_KEY_V2)
    if (rawV2) {
      const parsed = JSON.parse(rawV2)
      if (parsed && typeof parsed === 'object' && Array.isArray(parsed.conversations)) {
        return pruneConversationsState(parsed)
      }
    }
    const rawV1 = storage.getItem(STORAGE_KEY_V1)
    if (rawV1) {
      const migrated = migrateV1ToV2(JSON.parse(rawV1))
      try {
        storage.setItem(STORAGE_KEY_V2, JSON.stringify(migrated))
      } catch {
        /* ignore write failure during initial migration */
      }
      return migrated
    }
  } catch {
    /* ignore corrupted storage */
  }
  return { conversations: [], turnsMap: {} }
}

// @feature F6.1  saveConversationsState - persists bounded v2 conversations to localStorage
// @tests   frontend/tests/history.test.js
// @demo    npm run dev
export function saveConversationsState(state, storage = globalThis.localStorage) {
  /**
   * Cap conversations to MAX_STORED_CONVERSATIONS, prune orphan turns, and persist to storage.
   *
   * @param {{ conversations: Array<object>, turnsMap: Record<string, object> }} state - Store state.
   * @param {Storage} [storage] - Browser storage implementation.
   * @returns {boolean} True when saved cleanly, false if storage threw.
   *
   * Example:
   *   saveConversationsState(nextState)
   */
  if (!storage) return true
  try {
    const bounded = pruneConversationsState(state)
    storage.setItem(STORAGE_KEY_V2, JSON.stringify(bounded))
    return true
  } catch {
    return false
  }
}

// @feature F6.1  findConversationForTurn - finds the conversation containing a legacy turn ID
// @tests   frontend/tests/history.test.js
// @demo    npm run dev
export function findConversationForTurn(conversations = [], turnId) {
  /**
   * Resolve a legacy ?turn= query parameter to its owning conversation ID.
   *
   * @param {Array<object>} conversations - Stored conversation list.
   * @param {string|null} turnId - Turn identifier to locate.
   * @returns {string|null} Matching conversation ID or null.
   *
   * Example:
   *   findConversationForTurn(conversations, 'turn-1')
   */
  if (!turnId || !Array.isArray(conversations)) return null
  const found = conversations.find(
    (c) => c.id === turnId || (Array.isArray(c.turnIds) && c.turnIds.includes(turnId))
  )
  return found ? found.id : null
}

// @feature F6.5  resolvePaneTurn - resolves the Workbench pane turn by focused ID with latest-turn fallback
// @tests   frontend/tests/history.test.js
// @demo    npm run dev
export function resolvePaneTurn(turns = [], focusedTurnId = null) {
  /**
   * Return the turn matching focusedTurnId in the active conversation, falling back to the latest turn.
   *
   * @param {Array<object>} turns - Ordered UI turn objects in the active conversation.
   * @param {string|null} [focusedTurnId] - Explicitly focused turn ID, or null to default to latest.
   * @returns {object|null} Focused turn, latest turn when unfocused/deleted, or null if empty.
   *
   * Example:
   *   resolvePaneTurn([verifiedTurn, refusedTurn], verifiedTurn.id) // => verifiedTurn
   */
  if (!Array.isArray(turns) || turns.length === 0) return null
  if (focusedTurnId) {
    const matched = turns.find((turn) => turn?.id === focusedTurnId)
    if (matched) return matched
  }
  return turns[turns.length - 1] || null
}
