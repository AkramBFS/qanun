import { describe, expect, it, beforeEach } from 'vitest'
import {
  STORAGE_KEY_V1,
  STORAGE_KEY_V2,
  buildHistory,
  buildTurnFromAnswer,
  findConversationForTurn,
  formatClarificationReply,
  loadConversationsState,
  migrateV1ToV2,
  newConversationId,
  resolvePaneTurn,
  saveConversationsState,
} from '../src/api/history'

describe('Conversation history & storage helpers (F6.1)', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it('generates backend-valid conversation IDs', () => {
    const id = newConversationId()
    expect(id).toMatch(/^[A-Za-z0-9_-]{1,64}$/)
  })

  it('maps finished Answer payloads into Turn contract shape with field caps', () => {
    const turn = buildTurnFromAnswer({
      question: '  Fake question alpha?  ',
      language: 'en',
      status: 'needs_clarification',
      short_answer: 's'.repeat(700),
      clarification_question: 'c'.repeat(400),
      cited_articles: Array.from({ length: 7 }, (_, i) => ({ ref: `fake-law#${i + 1}` })),
      as_of_date: '2024-01-01',
      standalone_question: 'Standalone fake question alpha?',
    })
    expect(turn).toEqual({
      question: 'Fake question alpha?',
      language: 'en',
      answer_status: 'needs_clarification',
      short_answer: 's'.repeat(600),
      clarification_question: 'c'.repeat(300),
      cited_refs: ['fake-law#1', 'fake-law#2', 'fake-law#3', 'fake-law#4', 'fake-law#5'],
      as_of_date: '2024-01-01',
      standalone_question: 'Standalone fake question alpha?',
    })
  })

  it('excludes error turns and unsupported-language turns and keeps only the last 3', () => {
    const mkTurn = (idx, overrides = {}) => ({
      id: `t-${idx}`,
      status: 'answered',
      outcome: 'answered',
      rawAnswer: {
        question: `Fake Q${idx}?`,
        language: 'fr',
        status: 'answered',
        short_answer: `Ans ${idx}`,
        cited_articles: [],
        as_of_date: null,
        standalone_question: null,
        ...overrides.rawAnswer,
      },
      ...overrides,
    })

    const turns = [
      mkTurn(1),
      mkTurn(2),
      { id: 'err-1', outcome: 'error', status: 'error', rawAnswer: { question: 'Bad', status: 'error' } },
      {
        id: 'lang-1',
        outcome: 'unsupported_language',
        status: 'refused',
        rawAnswer: { question: 'Bad lang', status: 'refused', refusal_reason: 'unsupported_language' },
      },
      mkTurn(3),
      mkTurn(4),
      mkTurn(5),
    ]
    const hist = buildHistory(turns)
    expect(hist.map((h) => h.question)).toEqual(['Fake Q3?', 'Fake Q4?', 'Fake Q5?'])
  })

  it('formats free-text and structured clarification values cleanly', () => {
    expect(formatClarificationReply({ freeText: '  3 cycles beta  ' })).toBe('3 cycles beta')
    expect(formatClarificationReply({ group: 'alpha', count: '3', empty: '' })).toBe(
      'group: alpha, count: 3'
    )
  })

  it('migrates legacy v1 localStorage turns into v2 one-turn conversations once', () => {
    const v1 = {
      recents: [
        { id: 't1', title: 'First fake q', created_at: '2026-01-01T00:00:00Z' },
        { id: 't2', title: 'Second fake q', created_at: '2026-01-02T00:00:00Z' },
      ],
      turnsMap: {
        t1: { id: 't1', title: 'First fake q', user_prompt: 'First fake q', created_at: '2026-01-01T00:00:00Z' },
        t2: { id: 't2', title: 'Second fake q', user_prompt: 'Second fake q', created_at: '2026-01-02T00:00:00Z' },
      },
    }
    localStorage.setItem(STORAGE_KEY_V1, JSON.stringify(v1))
    const loaded = loadConversationsState()
    expect(loaded.conversations).toHaveLength(2)
    expect(loaded.conversations[0].turnIds).toEqual(['t1'])
    expect(loaded.conversations[1].turnIds).toEqual(['t2'])
    expect(localStorage.getItem(STORAGE_KEY_V2)).toBeTruthy()
    expect(findConversationForTurn(loaded.conversations, 't2')).toBe(loaded.conversations[1].id)
  })

  it('caps stored conversations and prunes orphan turns when saving v2 state', () => {
    const conversations = Array.from({ length: 25 }, (_, i) => ({
      id: `conv-${i}`,
      title: `Conv ${i}`,
      created_at: '2026-01-01T00:00:00Z',
      updated_at: '2026-01-01T00:00:00Z',
      turnIds: [`t-${i}`],
    }))
    const turnsMap = Object.fromEntries(
      Array.from({ length: 25 }, (_, i) => [`t-${i}`, { id: `t-${i}`, title: `T ${i}` }])
    )
    turnsMap.orphan = { id: 'orphan', title: 'Orphan' }
    expect(saveConversationsState({ conversations, turnsMap })).toBe(true)
    const reloaded = loadConversationsState()
    expect(reloaded.conversations).toHaveLength(20)
    expect(reloaded.turnsMap.orphan).toBeUndefined()
    expect(reloaded.turnsMap['t-24']).toBeUndefined()
    expect(migrateV1ToV2(null)).toEqual({ conversations: [], turnsMap: {} })
  })

  it('resolves the focused pane turn across verified and refused turns with latest-turn fallback (F6.5)', () => {
    const verifiedTurn = {
      id: 'turn-1',
      outcome: 'answered',
      rawAnswer: {
        status: 'answered',
        claims: [
          { sentence: 'Fake claim alpha.', ref: 'fake-law#1', quote: 'alpha', version_id: 1, verified: true },
          { sentence: 'Fake claim beta.', ref: 'fake-law#2', quote: 'beta', version_id: 2, verified: true },
        ],
        verification: {
          passed: true,
          attempt: 1,
          failures: [],
          checks: [{ name: 'ref_exists', passed: true, detail: 'ok', claim_index: 0 }],
        },
      },
    }
    const refusedTurn = {
      id: 'turn-2',
      outcome: 'refusal',
      rawAnswer: {
        status: 'refused',
        refusal_reason: 'out_of_scope',
        claims: [],
        verification: null,
      },
    }
    const turns = [verifiedTurn, refusedTurn]

    // Unfocused defaults to latest turn
    expect(resolvePaneTurn(turns, null)).toBe(refusedTurn)
    // Focusing turn 1 returns turn 1 with its verification trace intact
    const focused = resolvePaneTurn(turns, 'turn-1')
    expect(focused).toBe(verifiedTurn)
    expect(focused.rawAnswer.verification.passed).toBe(true)
    expect(focused.rawAnswer.claims).toHaveLength(2)
    // Deleted or unknown turn ID falls back cleanly to latest turn
    expect(resolvePaneTurn(turns, 'deleted-turn')).toBe(refusedTurn)
    expect(resolvePaneTurn([], 'turn-1')).toBeNull()
  })
})
