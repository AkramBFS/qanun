import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { Home } from '../src/pages/Home'

describe('Home Ask integration (F6.1)', () => {
  beforeEach(() => {
    localStorage.clear()
    vi.restoreAllMocks()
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
})
