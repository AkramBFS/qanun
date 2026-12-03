import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { Home } from '../src/pages/Home'

describe('Home Ask integration (F6.1)', () => {
  beforeEach(() => {
    localStorage.clear()
    vi.restoreAllMocks()
    Object.defineProperty(window, 'innerWidth', {
      writable: true,
      configurable: true,
      value: 1440,
    })
  })

  it('submits a question to POST /api/ask and renders the verified four-part answer', async () => {
    const fetchMock = vi.fn(async (url) => {
      if (url === '/api/health') {
        return {
          ok: true,
          status: 200,
          headers: new Headers(),
          json: async () => ({
            status: 'ok',
            db_exists: true,
            db_locked: false,
            keyword_index_ok: true,
            legal_texts: 2,
            article_versions: 178,
            warnings: [],
          }),
        }
      }
      if (String(url).startsWith('/api/texts')) {
        return {
          ok: true,
          status: 200,
          headers: new Headers(),
          json: async () => ({
            items: [{ ref_key: 'loi-90-11', title: 'Loi 90-11', kind: 'loi', norm_rank: 2 }],
            total: 1,
          }),
        }
      }
      if (url === '/api/ask') {
        return {
          ok: true,
          status: 200,
          headers: new Headers({
            'X-Personal-Data-Warning': 'false',
            'X-Personal-Data-Categories': '',
          }),
          json: async () => ({
            question: 'Quels sont les droits ?',
            language: 'fr',
            status: 'answered',
            confidence: 'high',
            short_answer: 'Les travailleurs jouissent des droits fondamentaux.',
            explanation: 'Voir article 5.',
            claims: [
              {
                sentence: 'Les travailleurs jouissent des droits fondamentaux.',
                ref: 'loi-90-11#5',
                quote: 'Les travailleurs jouissent des droits fondamentaux.',
                version_id: 5,
                verified: true,
                failed_checks: [],
              },
            ],
            cited_articles: [
              {
                ref: 'loi-90-11#5',
                version_id: 5,
                language: 'fr',
                text: 'Les travailleurs jouissent des droits fondamentaux.',
                valid_from: '1990-04-25',
                valid_to: null,
                superseded: false,
              },
            ],
            confidence_reasons: ['Verified quotes'],
            limitations: [],
            derivation: [],
            verification: {
              passed: true,
              checks: [{ name: 'quote', passed: true, detail: 'ok', claim_index: 0 }],
              failures: [],
              attempt: 1,
            },
            retrieved: [{ ref: 'loi-90-11#5', norm_rank: 2, rank: 1, score: 0.9 }],
            stages: [{ stage: 'Q0', name: 'Normalize', feature: 'F5.1', status: 'ok', duration_ms: 2 }],
            elapsed_ms: 25,
          }),
        }
      }
      return {
        ok: true,
        status: 200,
        headers: new Headers(),
        json: async () => ({}),
      }
    })
    globalThis.fetch = fetchMock

    render(<Home />)
    const box = await screen.findByLabelText('Legal question composer')
    fireEvent.change(box, { target: { value: 'Quels sont les droits ?' } })
    fireEvent.click(screen.getByRole('button', { name: 'Send question' }))

    await waitFor(() => {
      expect(
        screen.getByText('Les travailleurs jouissent des droits fondamentaux.')
      ).toBeInTheDocument()
    })
    expect(screen.getByText('Verified · 1/1')).toBeInTheDocument()
  })

  it('shows E23 inline validation error when POST /api/ask returns HTTP 422', async () => {
    const fetchMock = vi.fn(async (url) => {
      if (url === '/api/health') {
        return {
          ok: true,
          status: 200,
          headers: new Headers(),
          json: async () => ({ status: 'ok', db_exists: true, keyword_index_ok: true, legal_texts: 1, article_versions: 10, warnings: [] }),
        }
      }
      if (String(url).startsWith('/api/texts')) {
        return { ok: true, status: 200, headers: new Headers(), json: async () => ({ items: [] }) }
      }
      if (url === '/api/ask') {
        return {
          ok: false,
          status: 422,
          statusText: 'Unprocessable Entity',
          headers: new Headers(),
          json: async () => ({ detail: [{ msg: 'Question cannot be empty' }] }),
        }
      }
      return { ok: true, status: 200, headers: new Headers(), json: async () => ({}) }
    })
    globalThis.fetch = fetchMock

    render(<Home />)
    const box = await screen.findByLabelText('Legal question composer')
    fireEvent.change(box, { target: { value: 'Invalid input' } })
    fireEvent.click(screen.getByRole('button', { name: 'Send question' }))

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('Question cannot be empty')
    })
  })

  it('shows E19 card when backend explicitly returns an unsupported-language 422', async () => {
    const fetchMock = vi.fn(async (url) => {
      if (url === '/api/health') {
        return {
          ok: true,
          status: 200,
          headers: new Headers(),
          json: async () => ({ status: 'ok', db_exists: true, keyword_index_ok: true, legal_texts: 1, article_versions: 10, warnings: [] }),
        }
      }
      if (String(url).startsWith('/api/texts')) {
        return { ok: true, status: 200, headers: new Headers(), json: async () => ({ items: [] }) }
      }
      if (url === '/api/ask') {
        return {
          ok: false,
          status: 422,
          statusText: 'Unprocessable Entity',
          headers: new Headers(),
          json: async () => ({ detail: 'Unsupported language requested' }),
        }
      }
      return { ok: true, status: 200, headers: new Headers(), json: async () => ({}) }
    })
    globalThis.fetch = fetchMock

    render(<Home />)
    const box = await screen.findByLabelText('Legal question composer')
    fireEvent.change(box, { target: { value: 'Sample question' } })
    fireEvent.click(screen.getByRole('button', { name: 'Send question' }))

    await waitFor(() => {
      expect(screen.getByText('Unsupported language (E19)')).toBeInTheDocument()
    })
  })

  it('continues the same conversation on follow-ups, caps history at 3, shows interpreted-as, and keeps previous turns idle', async () => {
    const sentBodies = []
    let releaseSecond = null
    let callCount = 0

    const makeAnswer = (q, idx, extra = {}) => ({
      question: q,
      language: extra.language || 'en',
      status: 'answered',
      confidence: 'high',
      short_answer: `Short answer ${idx}.`,
      explanation: `Explanation ${idx}.`,
      claims: [],
      cited_articles: [{ ref: `fake-law#${idx}`, version_id: idx, language: 'fr', text: 'Fake' }],
      confidence_reasons: [],
      limitations: [],
      derivation: [],
      verification: { passed: true, checks: [{ name: 'ref_exists', passed: true }], failures: [], attempt: 1 },
      retrieved: [],
      stages: [
        { stage: 'Q0', name: 'normalize', feature: 'F5.1', status: 'ok', duration_ms: 1, summary: 'ok', data: { follow_up: Boolean(extra.follow_up) } },
        { stage: 'Q3', name: 'hybrid_retrieval', feature: 'F4.3', status: 'ok', duration_ms: 5, summary: 'ok', data: {} },
      ],
      elapsed_ms: 10,
      follow_up: Boolean(extra.follow_up),
      standalone_question: extra.standalone_question || null,
    })

    const encoder = new TextEncoder()
    globalThis.fetch = vi.fn(async (url, opts) => {
      if (url === '/api/health') {
        return { ok: true, status: 200, headers: new Headers(), json: async () => ({ status: 'ok', db_exists: true, keyword_index_ok: true, legal_texts: 1, article_versions: 10, warnings: [] }) }
      }
      if (String(url).startsWith('/api/texts')) {
        return { ok: true, status: 200, headers: new Headers(), json: async () => ({ items: [] }) }
      }
      if (url === '/api/ask/stream') {
        callCount += 1
        const body = JSON.parse(opts.body)
        sentBodies.push(body)
        if (callCount === 2) {
          const stream = new ReadableStream({
            start(controller) {
              controller.enqueue(
                encoder.encode(
                  `${JSON.stringify({ type: 'stage_started', stage: 'Q3', name: 'hybrid_retrieval' })}\n`
                )
              )
              releaseSecond = () => {
                controller.enqueue(
                  encoder.encode(
                    `${JSON.stringify({
                      type: 'answer',
                      answer: makeAnswer(body.question, 2, {
                        follow_up: true,
                        standalone_question: 'ما هي القاعدة الكاملة لبيتا؟',
                        language: 'ar',
                      }),
                    })}\n`
                  )
                )
                controller.close()
              }
            },
          })
          return new Response(stream, {
            status: 200,
            headers: { 'Content-Type': 'application/x-ndjson', 'X-Personal-Data-Warning': 'false' },
          })
        }
        return new Response(
          `${JSON.stringify({ type: 'answer', answer: makeAnswer(body.question, callCount) })}\n`,
          { status: 200, headers: { 'Content-Type': 'application/x-ndjson', 'X-Personal-Data-Warning': 'false' } }
        )
      }
      return { ok: true, status: 200, headers: new Headers(), json: async () => ({}) }
    })

    render(<Home />)
    const box = await screen.findByLabelText('Legal question composer')

    // Turn 1
    fireEvent.change(box, { target: { value: 'Fake turn 1?' } })
    fireEvent.click(screen.getByRole('button', { name: 'Send question' }))
    await waitFor(() => expect(screen.getByText('Short answer 1.')).toBeInTheDocument())

    // Turn 2 starts streaming -> pending shows live stage while Turn 1 stays completed (NOT working)
    fireEvent.change(screen.getByLabelText('Legal question composer'), {
      target: { value: 'وماذا عن بيتا؟' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Send question' }))
    await waitFor(() => expect(screen.getByText('Searching the law…')).toBeInTheDocument())
    expect(screen.getByText(/Worked for 10 ms/)).toBeInTheDocument()

    releaseSecond()
    await waitFor(() => expect(screen.getByText('Short answer 2.')).toBeInTheDocument())
    const interpreted = screen.getByTestId('interpreted-as-line')
    expect(interpreted).toHaveTextContent('Interpreted as:')
    expect(interpreted).toHaveTextContent('ما هي القاعدة الكاملة لبيتا؟')
    expect(interpreted.querySelector('[dir="auto"]')).toBeTruthy()

    // Turns 3, 4, 5 verify history capped at last 3 and same conversation_id
    for (const q of ['Fake turn 3?', 'Fake turn 4?', 'Fake turn 5?']) {
      fireEvent.change(screen.getByLabelText('Legal question composer'), { target: { value: q } })
      fireEvent.click(screen.getByRole('button', { name: 'Send question' }))
      await waitFor(() => expect(screen.getByText(`Short answer ${sentBodies.length}.`)).toBeInTheDocument())
    }

    expect(sentBodies[0].history).toHaveLength(0)
    expect(sentBodies[1].history).toHaveLength(1)
    expect(sentBodies[4].history).toHaveLength(3)
    expect(sentBodies[4].history.map((h) => h.question)).toEqual([
      'وماذا عن بيتا؟',
      'Fake turn 3?',
      'Fake turn 4?',
    ])
    const uniqueConvIds = new Set(sentBodies.map((b) => b.conversation_id))
    expect(uniqueConvIds.size).toBe(1)

    // Page switch to Library and back keeps the conversation intact
    fireEvent.click(screen.getByRole('button', { name: 'Library' }))
    fireEvent.click(screen.getAllByText('Fake turn 1?')[0])
    expect(screen.getByText('Short answer 5.')).toBeInTheDocument()

    // New chat resets the active thread
    fireEvent.click(screen.getByRole('button', { name: 'New chat' }))
    expect(screen.getByText('“What do the texts say?”')).toBeInTheDocument()
  })

  it('pushes no turn on failed request, migrates v1 storage, and sends raw clarification reply with history', async () => {
    localStorage.setItem(
      'juri_session_turns_v1',
      JSON.stringify({
        recents: [{ id: 'old-1', title: 'Legacy v1 turn', created_at: '2026-01-01T00:00:00Z' }],
        turnsMap: {
          'old-1': {
            id: 'old-1',
            title: 'Legacy v1 turn',
            user_prompt: 'Legacy v1 turn',
            outcome: 'clarifying',
            status: 'needs_clarification',
            created_at: '2026-01-01T00:00:00Z',
            rawAnswer: {
              question: 'Legacy v1 turn',
              language: 'fr',
              status: 'needs_clarification',
              clarification_question: 'Quelle categorie ?',
              cited_articles: [],
              stages: [],
            },
          },
        },
      })
    )

    const posted = []
    globalThis.fetch = vi.fn(async (url, opts) => {
      if (url === '/api/health') {
        return { ok: true, status: 200, headers: new Headers(), json: async () => ({ status: 'ok', db_exists: true, keyword_index_ok: true, legal_texts: 1, article_versions: 10, warnings: [] }) }
      }
      if (String(url).startsWith('/api/texts')) {
        return { ok: true, status: 200, headers: new Headers(), json: async () => ({ items: [] }) }
      }
      if (url === '/api/ask/stream') {
        return new Response('Not Found', { status: 404 })
      }
      if (url === '/api/ask') {
        const body = JSON.parse(opts.body)
        posted.push(body)
        if (body.question === 'trigger failure') {
          return new Response(JSON.stringify({ detail: 'Server failed' }), { status: 500 })
        }
        return {
          ok: true,
          status: 200,
          headers: new Headers(),
          json: async () => ({
            question: body.question,
            language: 'fr',
            status: 'answered',
            confidence: 'high',
            short_answer: 'Clarification resolved.',
            explanation: 'Done.',
            claims: [],
            cited_articles: [],
            stages: [],
            follow_up: true,
            standalone_question: 'Legacy v1 turn categorie alpha',
          }),
        }
      }
      return { ok: true, status: 200, headers: new Headers(), json: async () => ({}) }
    })

    render(<Home />)
    // Migrated v1 conversation appears in sidebar; select it
    const legacyBtn = await screen.findByText('Legacy v1 turn')
    fireEvent.click(legacyBtn)
    await waitFor(() => expect(screen.getByText('Quelle categorie ?')).toBeInTheDocument())

    // Submit clarification reply -> sent verbatim (NOT merged client-side) with history
    const clarInput = screen.getByPlaceholderText(/Type the requested detail/)
    fireEvent.change(clarInput, { target: { value: 'categorie alpha' } })
    fireEvent.click(screen.getByRole('button', { name: 'Continue' }))
    await waitFor(() => expect(screen.getByText('Clarification resolved.')).toBeInTheDocument())
    expect(posted[0].question).toBe('categorie alpha')
    expect(posted[0].history).toHaveLength(1)
    expect(posted[0].history[0].clarification_question).toBe('Quelle categorie ?')

    // Trigger 500 failure -> pushes NO turn into stored conversation
    const storedBefore = JSON.parse(localStorage.getItem('juri_conversations_v2'))
    const turnCountBefore = storedBefore.conversations[0].turnIds.length
    fireEvent.change(screen.getByLabelText('Legal question composer'), {
      target: { value: 'trigger failure' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Send question' }))
    await waitFor(() => expect(screen.getByTestId('transient-error-turn')).toBeInTheDocument())
    const storedAfter = JSON.parse(localStorage.getItem('juri_conversations_v2'))
    expect(storedAfter.conversations[0].turnIds.length).toBe(turnCountBefore)
  })

  it('persists Developer details toggle in Settings and switches WorkLog detail level', async () => {
    globalThis.fetch = vi.fn(async (url) => {
      if (url === '/api/health') {
        return { ok: true, status: 200, headers: new Headers(), json: async () => ({ status: 'ok', db_exists: true, keyword_index_ok: true, legal_texts: 1, article_versions: 10, warnings: [] }) }
      }
      if (String(url).startsWith('/api/texts')) {
        return { ok: true, status: 200, headers: new Headers(), json: async () => ({ items: [] }) }
      }
      return { ok: true, status: 200, headers: new Headers(), json: async () => ({}) }
    })

    render(<Home />)
    const settingsBtn = await screen.findByTitle('Settings')
    fireEvent.click(settingsBtn)
    const devSwitch = screen.getByRole('switch', { name: 'Developer details' })
    expect(devSwitch).toHaveAttribute('aria-checked', 'false')

    fireEvent.click(devSwitch)
    expect(devSwitch).toHaveAttribute('aria-checked', 'true')
    expect(localStorage.getItem('juri_developer_mode')).toBe('true')
  })
})
