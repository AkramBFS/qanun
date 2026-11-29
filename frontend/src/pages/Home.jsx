import { useState, useEffect, useCallback, useRef } from 'react'
import {
  ApiError,
  askQuestion,
  getArticleDetail,
  getHealth,
  getTextDetail,
  listTexts,
  parseArticleRef,
} from '../api/client'
import { answerToTurn, buildCitationView } from '../api/adapters'
import fakeAtelierData from '../../../data/fixtures/fake_ui_atelier.json'

import { LocaleProvider } from '../i18n/LocaleProvider'
import { useLocale } from '../i18n'
import { ErrorBoundary } from '../common/ErrorBoundary'
import { Icon } from '../components/primitives/Icons'
import {
  Sidebar,
  TopBar,
  PromptRail,
  CommandPalette,
} from '../components/shell/AppShell'
import { AskSurface } from '../components/ask/AskSurface'
import { WorkLog } from '../components/turn/WorkLog'
import { AnswerSheet } from '../components/turn/AnswerSheet'
import {
  ClarificationCard,
  RefusalCard,
  RetrievalOnlyTurn,
  UnsupportedLanguageCard,
  TurnErrorCard,
} from '../components/turn/TurnOutcomes'
import { WorkbenchPane } from '../components/pane/WorkbenchPane'
import { BibliothequePage } from '../components/pages/BibliothequePage'
import { GraphePage } from '../components/pages/GraphePage'
import {
  CollectePage,
  RevuePage,
  EvaluationPage,
} from '../components/pages/AtelierPages'
import { SignatureScrollPane } from '../components/primitives/Primitives'

function HomeWorkspace() {
  const { t, localize, setLocale } = useLocale()

  const urlParams = new URLSearchParams(
    typeof window !== 'undefined' ? window.location.search : ''
  )

  const initialPalette =
    urlParams.get('palette') ||
    (() => {
      try {
        return localStorage.getItem('juri_palette') || 'neutral'
      } catch {
        return 'neutral'
      }
    })()

  const initialThemeMode =
    urlParams.get('theme') ||
    (() => {
      try {
        return localStorage.getItem('juri_theme_mode') || 'system'
      } catch {
        return 'system'
      }
    })()

  const initialPage = urlParams.get('page') || 'ask'
  const initialTurn = urlParams.get('turn')
  const initialPane = urlParams.get('pane')

  const [palette, setPalette] = useState(
    initialPalette === 'caramel' ? 'caramel' : 'neutral'
  )
  const [themeMode, setThemeMode] = useState(
    ['light', 'dark', 'system'].includes(initialThemeMode)
      ? initialThemeMode
      : 'system'
  )
  const [systemPrefersDark, setSystemPrefersDark] = useState(() =>
    typeof window !== 'undefined' && window.matchMedia
      ? window.matchMedia('(prefers-color-scheme: dark)').matches
      : false
  )
  const [soutenanceMode, setSoutenanceMode] = useState(
    urlParams.get('soutenance') === '1'
  )
  const [storageErrorToast, setStorageErrorToast] = useState(false)

  const handleSetPalette = (nextPalette) => {
    setPalette(nextPalette)
    try {
      localStorage.setItem('juri_palette', nextPalette)
    } catch {
      setStorageErrorToast(true)
    }
  }

  const handleSetThemeMode = (nextMode) => {
    setThemeMode(nextMode)
    try {
      localStorage.setItem('juri_theme_mode', nextMode)
    } catch {
      setStorageErrorToast(true)
    }
  }

  /* Sync ?lang= query param if present */
  useEffect(() => {
    const langParam = urlParams.get('lang')
    if (langParam === 'en' || langParam === 'fr') {
      setLocale(langParam)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  /* Listen to OS color-scheme changes when themeMode === 'system' */
  useEffect(() => {
    if (typeof window === 'undefined' || !window.matchMedia) return undefined
    const mql = window.matchMedia('(prefers-color-scheme: dark)')
    const onChange = (e) => setSystemPrefersDark(e.matches)
    if (mql.addEventListener) {
      mql.addEventListener('change', onChange)
      return () => mql.removeEventListener('change', onChange)
    }
    return undefined
  }, [])

  const resolvedTheme =
    themeMode === 'system' ? (systemPrefersDark ? 'dark' : 'light') : themeMode

  /* Apply data-palette and data-theme on <html> (Sec. 2) */
  useEffect(() => {
    const root = document.documentElement
    root.setAttribute('data-palette', palette)
    root.setAttribute('data-theme', resolvedTheme)
    root.setAttribute('data-soutenance', soutenanceMode ? 'true' : 'false')
  }, [palette, resolvedTheme, soutenanceMode])

  /* Navigation & Shell state — auto-collapse sidebar below 1280px (Sec. 4.2) */
  const [sidebarCollapsed, setSidebarCollapsed] = useState(() =>
    typeof window !== 'undefined' ? window.innerWidth < 1280 : false
  )
  const [mobileDrawerOpen, setMobileDrawerOpen] = useState(false)
  const validPages = [
    'ask',
    'bibliotheque',
    'graphe',
    'collecte',
    'revue',
    'evaluation',
  ]
  const [activePage, setActivePage] = useState(
    validPages.includes(initialPage) ? initialPage : 'ask'
  )
  const [libraryInitialTextRefKey, setLibraryInitialTextRefKey] = useState(null)
  const [commandPaletteOpen, setCommandPaletteOpen] = useState(false)

  useEffect(() => {
    if (typeof window === 'undefined') return undefined
    const onResize = () => {
      if (window.innerWidth < 1280) {
        setSidebarCollapsed(true)
      }
    }
    window.addEventListener('resize', onResize)
    return () => window.removeEventListener('resize', onResize)
  }, [])

  /* Live Service Health & System States (E24) */
  const [health, setHealth] = useState(null)
  const [healthLoading, setHealthLoading] = useState(true)
  const [healthError, setHealthError] = useState(null)
  const [healthBannerDismissed, setHealthBannerDismissed] = useState(false)

  const refreshHealth = useCallback(async (signal) => {
    setHealthLoading(true)
    try {
      const data = await getHealth({ signal })
      setHealth(data)
      setHealthError(null)
    } catch (err) {
      if (err?.name === 'AbortError') return
      setHealthError(err)
    } finally {
      setHealthLoading(false)
    }
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    getHealth({ signal: controller.signal })
      .then((data) => {
        setHealth(data)
        setHealthError(null)
        setHealthLoading(false)
      })
      .catch((err) => {
        if (err?.name === 'AbortError') return
        setHealthError(err)
        setHealthLoading(false)
      })
    return () => controller.abort()
  }, [])

  const healthStatus = healthLoading && !health && !healthError
    ? 'loading'
    : healthError
      ? 'unreachable'
      : health?.status || 'ok'

  const maintenanceMode = Boolean(
    health &&
      (health.status === 'unavailable' ||
        (health.db_exists && !health.keyword_index_ok))
  )
  const corpusEmptyMode = Boolean(
    health &&
      health.status !== 'unavailable' &&
      (!health.db_exists ||
        (health.legal_texts === 0 && health.article_versions === 0))
  )
  const hasHealthBanner = Boolean(
    healthError || (health && health.status === 'degraded' && !corpusEmptyMode)
  )

  /* Live Corpus Texts for @ mentions & CommandPalette */
  const [liveTexts, setLiveTexts] = useState([])

  useEffect(() => {
    const controller = new AbortController()
    listTexts({ limit: 50, signal: controller.signal })
      .then((res) => {
        setLiveTexts(res?.items || [])
      })
      .catch(() => {})
    return () => controller.abort()
  }, [])

  /* Conversation & Composer state persisted per browser session in localStorage */
  const [sessionData, setSessionData] = useState(() => {
    try {
      const raw = localStorage.getItem('juri_session_turns_v1')
      if (raw) {
        const parsed = JSON.parse(raw)
        if (parsed && typeof parsed === 'object') {
          return {
            recents: Array.isArray(parsed.recents) ? parsed.recents : [],
            turnsMap:
              parsed.turnsMap && typeof parsed.turnsMap === 'object'
                ? parsed.turnsMap
                : {},
          }
        }
      }
    } catch {
      /* ignore corrupted local storage */
    }
    return { recents: [], turnsMap: {} }
  })

  const recents = sessionData.recents
  const turnsMap = sessionData.turnsMap

  const updateSessionData = useCallback((updater) => {
    setSessionData((prev) => {
      const next = updater(prev)
      try {
        localStorage.setItem('juri_session_turns_v1', JSON.stringify(next))
      } catch {
        setStorageErrorToast(true)
      }
      return next
    })
  }, [])

  const [activeTurnIds, setActiveTurnIds] = useState(
    initialTurn ? [initialTurn] : []
  )
  const [composerValue, setComposerValue] = useState('')
  const [retainedDate, setRetainedDate] = useState('today')
  const [scopeText, setScopeText] = useState(null)
  const [isRunning, setIsRunning] = useState(false)
  const [pendingQuestion, setPendingQuestion] = useState(null)
  const [validationError, setValidationError] = useState(null)
  const [expandedLogs, setExpandedLogs] = useState({})
  const [selectedStages, setSelectedStages] = useState({})
  const [activeClaimMarker, setActiveClaimMarker] = useState(null)
  const askAbortRef = useRef(null)

  /* Right Panel (WorkbenchPane) state (Sec. 4.2) */
  const [paneOpen, setPaneOpen] = useState(Boolean(initialPane))
  const [openTabs, setOpenTabs] = useState([
    'citation',
    'timemachine',
    'comparatif',
    'preuve',
  ])
  const [activeTabId, setActiveTabId] = useState(initialPane || 'citation')
  const [selectedArticleRef, setSelectedArticleRef] = useState(null)
  const [selectedVersionId, setSelectedVersionId] = useState(null)
  const [highlightQuote, setHighlightQuote] = useState('')
  const [comparePreset, setComparePreset] = useState(null)
  const [articleDetail, setArticleDetail] = useState(null)
  const [articleTextDetail, setArticleTextDetail] = useState(null)
  const [articleLoading, setArticleLoading] = useState(false)
  const [articleError, setArticleError] = useState(null)
  const [articleFetchNonce, setArticleFetchNonce] = useState(0)
  const textDetailCacheRef = useRef({})

  useEffect(() => {
    const parsed = parseArticleRef(selectedArticleRef)
    if (!parsed) return
    const controller = new AbortController()
    const { refKey, number } = parsed
    const cachedText = textDetailCacheRef.current[refKey]

    Promise.all([
      getArticleDetail(refKey, number, { signal: controller.signal }),
      cachedText
        ? Promise.resolve(cachedText)
        : getTextDetail(refKey, { signal: controller.signal }).catch(() => null),
    ])
      .then(([detail, txtDetail]) => {
        if (txtDetail) {
          textDetailCacheRef.current[refKey] = txtDetail
        }
        setArticleDetail(detail)
        setArticleTextDetail(txtDetail)
        setArticleError(null)
        setArticleLoading(false)
      })
      .catch((err) => {
        if (err?.name === 'AbortError') return
        setArticleError(err)
        setArticleLoading(false)
      })

    return () => controller.abort()
  }, [selectedArticleRef, articleFetchNonce])

  const handleNewQuestion = useCallback(() => {
    if (askAbortRef.current) {
      askAbortRef.current.abort()
      askAbortRef.current = null
    }
    setIsRunning(false)
    setPendingQuestion(null)
    setValidationError(null)
    setActivePage('ask')
    setActiveTurnIds([])
    setComposerValue('')
    setRetainedDate('today')
  }, [])

  /* Global keyboard shortcuts: Cmd/Ctrl+K (Search Palette), Cmd/Ctrl+Shift+O (New Question), Alt+Up/Down (Prompt Rail) */
  useEffect(() => {
    const onKeyDown = (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        setCommandPaletteOpen((v) => !v)
      } else if (
        (e.metaKey || e.ctrlKey) &&
        e.shiftKey &&
        e.key.toLowerCase() === 'o'
      ) {
        e.preventDefault()
        handleNewQuestion()
      } else if (e.altKey && (e.key === 'ArrowUp' || e.key === 'ArrowDown')) {
        if (activeTurnIds.length > 1) {
          e.preventDefault()
          const targetIdx = e.key === 'ArrowUp' ? 0 : activeTurnIds.length - 1
          const el = document.getElementById(`prompt-turn-${targetIdx}`)
          el?.scrollIntoView({ behavior: 'smooth', block: 'start' })
        }
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [activeTurnIds, handleNewQuestion])

  const handleToggleSoutenance = () => {
    setSoutenanceMode((prev) => {
      const next = !prev
      if (next) {
        setSidebarCollapsed(true)
      }
      return next
    })
  }

  const normalizeAsOfDate = (rawDate) => {
    if (!rawDate || rawDate === 'today' || rawDate === "aujourd'hui") return null
    const trimmed = String(rawDate).trim()
    if (/^\d{4}$/.test(trimmed)) return `${trimmed}-01-01`
    if (/^\d{4}-\d{2}-\d{2}$/.test(trimmed)) return trimmed
    return null
  }

  const starterQuestions = [
    {
      id: 'starter-1',
      label: t('starter.q1.label'),
      prompt: t('starter.q1.prompt'),
      asOf: null,
      primary: true,
    },
    {
      id: 'starter-2',
      label: t('starter.q2.label'),
      prompt: t('starter.q2.prompt'),
      asOf: null,
      primary: true,
    },
    {
      id: 'starter-3',
      label: t('starter.q3.label'),
      prompt: t('starter.q3.prompt'),
      asOf: '1993-03-12',
      primary: true,
    },
    {
      id: 'starter-4',
      label: t('starter.q4.label'),
      prompt: t('starter.q4.prompt'),
      asOf: null,
      primary: true,
    },
  ]

  const handleSelectTurn = (turnId) => {
    setActivePage('ask')
    setValidationError(null)
    if (turnsMap[turnId]) {
      setActiveTurnIds([turnId])
    }
  }

  const submitPrompt = useCallback(
    async (rawQuestion, overrideDate = null) => {
      const trimmed = (rawQuestion || '').trim()
      if (!trimmed) return

      if (askAbortRef.current) {
        askAbortRef.current.abort()
      }
      const controller = new AbortController()
      askAbortRef.current = controller

      const effectiveDateStr = overrideDate ?? retainedDate
      const asOfDate = normalizeAsOfDate(effectiveDateStr)
      if (overrideDate) {
        setRetainedDate(overrideDate)
      }

      setValidationError(null)
      setIsRunning(true)
      setPendingQuestion(trimmed)
      setComposerValue('')

      try {
        const { answer, personalDataWarning, personalDataCategories } =
          await askQuestion(
            {
              question: trimmed,
              as_of_date: asOfDate,
              language: null,
              debug: true,
            },
            { signal: controller.signal }
          )

        const refusalLow = (answer?.refusal_reason || '').toLowerCase()
        const isUnsupportedLangRefusal =
          answer?.status === 'refused' &&
          (refusalLow.includes('unsupported_language') ||
            refusalLow.includes('unsupported language') ||
            refusalLow.includes('langue non support'))

        const turn = answerToTurn(answer, {
          personalDataWarning,
          personalDataCategories,
        })
        if (isUnsupportedLangRefusal) {
          turn.outcome = 'unsupported_language'
          turn.errorMessage = answer.refusal_reason
        }

        updateSessionData((prev) => ({
          recents: [
            { id: turn.id, title: turn.title, created_at: turn.created_at },
            ...prev.recents.filter((r) => r.id !== turn.id),
          ].slice(0, 30),
          turnsMap: {
            ...prev.turnsMap,
            [turn.id]: turn,
          },
        }))
        setActiveTurnIds((prev) => [...prev, turn.id])
        setExpandedLogs((prev) => ({ ...prev, [turn.id]: false }))
      } catch (err) {
        if (err?.name === 'AbortError') {
          setComposerValue(trimmed)
          return
        }
        const msg = err?.message || ''
        const msgLow = msg.toLowerCase()
        const isLangError =
          err instanceof ApiError &&
          err.isValidation &&
          (msgLow.includes('language') ||
            msgLow.includes('langue') ||
            msgLow.includes('unsupported'))

        if (isLangError) {
          const langTurn = {
            id: `turn-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
            title:
              trimmed.length > 64 ? `${trimmed.slice(0, 61)}...` : trimmed,
            user_prompt: trimmed,
            retained_date: asOfDate,
            created_at: new Date().toISOString(),
            status: 'error',
            outcome: 'unsupported_language',
            errorMessage: msg,
          }
          updateSessionData((prev) => ({
            recents: [
              {
                id: langTurn.id,
                title: langTurn.title,
                created_at: langTurn.created_at,
              },
              ...prev.recents,
            ].slice(0, 30),
            turnsMap: { ...prev.turnsMap, [langTurn.id]: langTurn },
          }))
          setActiveTurnIds((prev) => [...prev, langTurn.id])
        } else if (err instanceof ApiError && err.isValidation) {
          setComposerValue(trimmed)
          setValidationError(msg || t('composer.validationErrorTitle'))
        } else {
          const errTurn = {
            id: `turn-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
            title:
              trimmed.length > 64 ? `${trimmed.slice(0, 61)}...` : trimmed,
            user_prompt: trimmed,
            retained_date: asOfDate,
            created_at: new Date().toISOString(),
            status: 'error',
            outcome: 'error',
            errorMessage: msg || t('state.turnErrorBody'),
          }
          updateSessionData((prev) => ({
            recents: [
              {
                id: errTurn.id,
                title: errTurn.title,
                created_at: errTurn.created_at,
              },
              ...prev.recents,
            ].slice(0, 30),
            turnsMap: { ...prev.turnsMap, [errTurn.id]: errTurn },
          }))
          setActiveTurnIds((prev) => [...prev, errTurn.id])
          refreshHealth()
        }
      } finally {
        setIsRunning(false)
        setPendingQuestion(null)
        if (askAbortRef.current === controller) {
          askAbortRef.current = null
        }
      }
    },
    [retainedDate, updateSessionData, t, refreshHealth]
  )

  const handleSubmitQuestion = () => {
    submitPrompt(composerValue)
  }

  const handleStopRunning = () => {
    if (askAbortRef.current) {
      askAbortRef.current.abort()
      askAbortRef.current = null
    }
    setIsRunning(false)
    setPendingQuestion(null)
  }

  const handleOpenPaneTab = (tabId, opts = {}) => {
    const nextRef = opts.ref || opts.artId || null
    if (nextRef && parseArticleRef(nextRef)) {
      if (nextRef !== selectedArticleRef) {
        setSelectedArticleRef(nextRef)
        setArticleLoading(true)
        setArticleError(null)
      }
      setSelectedVersionId(opts.versionId ?? null)
      setHighlightQuote(opts.highlightQuote || '')
    } else if (opts.versionId !== undefined) {
      setSelectedVersionId(opts.versionId)
    }
    if (opts.claimMarker !== undefined) setActiveClaimMarker(opts.claimMarker)
    if (!openTabs.includes(tabId)) {
      setOpenTabs((prev) => [...prev, tabId])
    }
    setActiveTabId(tabId)
    setPaneOpen(true)
    if (typeof window !== 'undefined' && window.innerWidth < 1280) {
      setSidebarCollapsed(true)
    }
  }

  const handleCloseTab = (tabId) => {
    const remaining = openTabs.filter((tab) => tab !== tabId)
    setOpenTabs(remaining)
    if (activeTabId === tabId && remaining.length > 0) {
      setActiveTabId(remaining[0])
    }
  }

  const activeTurns = activeTurnIds
    .map((id) => turnsMap[id])
    .filter(Boolean)
  const currentPrimaryTurn = activeTurns[activeTurns.length - 1] || null
  const currentArticle = buildCitationView(
    articleDetail,
    articleTextDetail,
    selectedVersionId,
    highlightQuote
  )

  const handleExportAction = (kind) => {
    if (kind === 'pdf') {
      if (typeof window !== 'undefined' && window.print) {
        window.print()
      }
      return
    }
    const mdLines = activeTurns.map((tr) => {
      const a = tr.rawAnswer
      if (!a) return `# ${tr.user_prompt}\n`
      const refs = (a.cited_articles || [])
        .map((c, idx) => `- [${idx + 1}] ${c.ref} (${c.valid_from || '—'} -> ${c.valid_to || 'in force'})`)
        .join('\n')
      return [
        `# ${a.question}`,
        '',
        a.short_answer || '',
        '',
        a.explanation || '',
        refs ? `\n## Citations\n${refs}` : '',
      ].join('\n')
    })
    const content = mdLines.join('\n\n---\n\n')
    if (kind === 'copy') {
      if (navigator?.clipboard?.writeText) {
        navigator.clipboard.writeText(content)
      }
      return
    }
    if (kind === 'md' || kind === 'markdown') {
      try {
        const blob = new Blob([content], { type: 'text/markdown;charset=utf-8' })
        const url = URL.createObjectURL(blob)
        const a = document.createElement('a')
        a.href = url
        a.download = 'jurideazor-answer.md'
        a.click()
        URL.revokeObjectURL(url)
      } catch {
        /* ignore in headless non-DOM tests */
      }
    }
  }

  const conversationTicks = activeTurns.map((turn, idx) => ({
    id: `tick-${idx}`,
    label: localize(turn.title),
    percent: activeTurns.length === 1 ? 25 : 18 + idx * 45,
  }))

  const routeKey = `${activePage}-${activeTurnIds.join(',')}`

  const getBreadcrumbSection = () => {
    if (activePage === 'ask') {
      return activeTurns.length > 0
        ? t('topbar.sectionRecent')
        : t('topbar.sectionAsk')
    }
    if (activePage === 'bibliotheque' || activePage === 'graphe') {
      return t('sidebar.exploreSection')
    }
    return t('sidebar.workshopSection')
  }

  const getQuestionTitle = () => {
    if (activePage === 'ask') {
      return activeTurns.length > 0
        ? localize(currentPrimaryTurn?.title)
        : t('topbar.newQuestionTitle')
    }
    if (activePage === 'bibliotheque') return t('topbar.pageLibrary')
    if (activePage === 'graphe') return t('topbar.pageGraph')
    if (activePage === 'collecte') return t('topbar.pageCollect')
    if (activePage === 'revue') return t('topbar.pageReview')
    if (activePage === 'evaluation') return t('topbar.pageEvaluation')
    return t('topbar.newQuestionTitle')
  }

  return (
    <div className="min-h-screen h-screen w-full overflow-hidden flex flex-col bg-[var(--canvas)] text-[var(--text-1)]">
      {/* Storage failure toast — shown ONLY if localStorage fails (Sec. 1.5) */}
      {storageErrorToast && (
        <div
          role="status"
          className="fixed bottom-4 end-4 z-50 rounded-[10px] bg-[var(--raised)] border border-[var(--ambre-border)] px-3.5 py-2.5 text-[12.5px] text-[var(--ambre)] flex items-center gap-2 shadow-lg"
        >
          <Icon name="warning" size={15} />
          <span>{t('banners.storageError')}</span>
          <button
            type="button"
            onClick={() => setStorageErrorToast(false)}
            className="btn-icon w-6 h-6 ms-1"
            aria-label={t('banners.dismiss')}
          >
            <Icon name="close" size={12} />
          </button>
        </div>
      )}

      <div className="flex-1 flex min-h-0 overflow-hidden relative">
        {/* Left Sidebar (Sec. 4.1) */}
        <Sidebar
          collapsed={sidebarCollapsed}
          mobileOpen={mobileDrawerOpen}
          onCloseMobile={() => setMobileDrawerOpen(false)}
          onToggleCollapse={() => setSidebarCollapsed((v) => !v)}
          activePage={activePage}
          onSelectPage={(page) => setActivePage(page)}
          onNewQuestion={handleNewQuestion}
          onOpenCommandPalette={() => setCommandPaletteOpen(true)}
          recents={recents}
          activeTurnId={activeTurnIds[0]}
          onSelectTurn={handleSelectTurn}
          onRenameTurn={(id, newTitle) => {
            updateSessionData((prev) => ({
              recents: prev.recents.map((r) =>
                r.id === id ? { ...r, title: newTitle } : r
              ),
              turnsMap: prev.turnsMap[id]
                ? {
                    ...prev.turnsMap,
                    [id]: { ...prev.turnsMap[id], title: newTitle },
                  }
                : prev.turnsMap,
            }))
          }}
          onDeleteTurn={(id) => {
            updateSessionData((prev) => {
              const nextTurns = { ...prev.turnsMap }
              delete nextTurns[id]
              return {
                recents: prev.recents.filter((r) => r.id !== id),
                turnsMap: nextTurns,
              }
            })
            setActiveTurnIds((prev) => prev.filter((tid) => tid !== id))
          }}
          reviewPendingCount={0}
          palette={palette}
          onSetPalette={handleSetPalette}
          themeMode={themeMode}
          onSetThemeMode={handleSetThemeMode}
          onClearLocalHistory={() => {
            setActiveTurnIds([])
            setSessionData({ recents: [], turnsMap: {} })
            try {
              localStorage.removeItem('juri_session_turns_v1')
            } catch {
              setStorageErrorToast(true)
            }
          }}
          routeKey={routeKey}
        />

        {/* Center Main Region (TopBar + Canvas, min-w-0 flex-1) */}
        <div className="flex-1 flex flex-col min-w-0 min-h-0">
          <TopBar
            sidebarCollapsed={sidebarCollapsed}
            onToggleSidebar={() => setSidebarCollapsed((v) => !v)}
            onOpenMobileDrawer={() => setMobileDrawerOpen(true)}
            breadcrumbGroup={getBreadcrumbSection()}
            questionTitle={getQuestionTitle()}
            onTitleChange={(newTitle) => {
              if (currentPrimaryTurn) {
                const targetId = currentPrimaryTurn.id
                updateSessionData((prev) => ({
                  recents: prev.recents.map((r) =>
                    r.id === targetId ? { ...r, title: newTitle } : r
                  ),
                  turnsMap: prev.turnsMap[targetId]
                    ? {
                        ...prev.turnsMap,
                        [targetId]: {
                          ...prev.turnsMap[targetId],
                          title: newTitle,
                        },
                      }
                    : prev.turnsMap,
                }))
              }
            }}
            canExport={activePage === 'ask' && activeTurns.length > 0}
            onExportAction={handleExportAction}
            onDeleteActiveTurn={() => {
              if (currentPrimaryTurn) {
                const targetId = currentPrimaryTurn.id
                updateSessionData((prev) => {
                  const nextTurns = { ...prev.turnsMap }
                  delete nextTurns[targetId]
                  return {
                    recents: prev.recents.filter((r) => r.id !== targetId),
                    turnsMap: nextTurns,
                  }
                })
                setActiveTurnIds((prev) =>
                  prev.filter((tid) => tid !== targetId)
                )
              }
            }}
            soutenanceMode={soutenanceMode}
            onToggleSoutenance={handleToggleSoutenance}
            paneOpen={paneOpen}
            onTogglePane={() => setPaneOpen((v) => !v)}
            healthStatus={healthStatus}
            onRefreshHealth={() => {
              setHealthBannerDismissed(false)
              setHealthLoading(true)
              refreshHealth()
            }}
            routeKey={routeKey}
          />

          {/* Dismissible Health Banner at top of main area ONLY when degraded or unreachable (Sec. 1.2, E24) */}
          {hasHealthBanner && !healthBannerDismissed && (
            <div className="bg-[var(--ambre-wash)] border-b border-[var(--ambre-border)] px-4 py-2 flex items-center justify-between gap-3 text-[12.5px] text-[var(--ambre)] font-medium shrink-0">
              <div className="flex items-center gap-2 min-w-0">
                <Icon name="warning" size={15} />
                <span className="truncate">
                  {healthError
                    ? t('banners.apiUnreachable')
                    : health?.warnings?.includes('missing_meaning_index')
                      ? t('banners.degradedMeaningIndex')
                      : t('banners.healthDegraded')}
                </span>
              </div>
              <div className="flex items-center gap-3 shrink-0">
                <button
                  type="button"
                  onClick={() => {
                    setHealthBannerDismissed(false)
                    setHealthLoading(true)
                    refreshHealth()
                  }}
                  className="text-[12px] underline cursor-pointer"
                >
                  {t('state.retry')}
                </button>
                <button
                  type="button"
                  onClick={() => setHealthBannerDismissed(true)}
                  className="text-[12px] underline cursor-pointer"
                >
                  {t('banners.dismiss')}
                </button>
              </div>
            </div>
          )}

          {/* Main Canvas Area with 180ms route/turn transition (Sec. 7.3) */}
          <ErrorBoundary key={routeKey} scope="route">
            <main
              className="page-fade-in flex-1 min-h-0 flex flex-col relative"
            >
              {activePage === 'ask' && (
                <>
                  <PromptRail
                    turns={activeTurns}
                    activeTurnIdx={0}
                    onJumpToTurn={(idx) => {
                      const el = document.getElementById(`prompt-turn-${idx}`)
                      el?.scrollIntoView({ behavior: 'smooth', block: 'start' })
                    }}
                  />

                  <SignatureScrollPane
                    ticks={conversationTicks}
                    activeTickId="tick-0"
                    onTickClick={(tick) => {
                      const idx = tick.id.split('-')[1]
                      const el = document.getElementById(`prompt-turn-${idx}`)
                      el?.scrollIntoView({ behavior: 'smooth', block: 'start' })
                    }}
                    className="flex flex-col"
                  >
                    <AskSurface
                      activeTurns={activeTurns}
                      composerValue={composerValue}
                      onComposerChange={setComposerValue}
                      onSubmitQuestion={handleSubmitQuestion}
                      isRunning={isRunning}
                      pendingQuestion={pendingQuestion}
                      onStopRunning={handleStopRunning}
                      retainedDate={retainedDate}
                      onDateChange={setRetainedDate}
                      scopeText={scopeText}
                      onScopeChange={setScopeText}
                      retrievalOnly={false}
                      maintenanceMode={maintenanceMode}
                      corpusEmptyMode={corpusEmptyMode}
                      validationError={validationError}
                      onClearValidationError={() => setValidationError(null)}
                      corpusTexts={liveTexts}
                      demoQuestions={starterQuestions}
                      onSelectDemoQuestion={(dq) =>
                        submitPrompt(dq.prompt, dq.asOf || null)
                      }
                      onOpenPage={(p) => setActivePage(p)}
                      onEditUserPrompt={(txt) => setComposerValue(txt)}
                      routeKey={routeKey}
                      renderTurn={(turn) => {
                        const isExpanded = expandedLogs[turn.id] ?? false
                        return (
                          <div className="space-y-4">
                            {turn.work_log && (
                              <WorkLog
                                workLog={turn.work_log}
                                questionType={turn.question_type}
                                retainedDate={turn.retained_date}
                                isRunning={isRunning}
                                soutenanceMode={soutenanceMode}
                                expanded={isExpanded}
                                onToggleExpand={() =>
                                  setExpandedLogs((prev) => ({
                                    ...prev,
                                    [turn.id]: !isExpanded,
                                  }))
                                }
                                selectedStageId={selectedStages[turn.id]}
                                onSelectStage={(stId) =>
                                  setSelectedStages((prev) => ({
                                    ...prev,
                                    [turn.id]: stId,
                                  }))
                                }
                                onOpenCitation={(ref) =>
                                  handleOpenPaneTab('citation', { ref })
                                }
                              />
                            )}

                            {/* Outcome 1: Retrieval-only mode (E12) */}
                            {turn.outcome === 'retrieval_only' ? (
                              <RetrievalOnlyTurn
                                articles={turn.rawAnswer?.retrieved || []}
                                onOpenCitation={(ref, versionId) =>
                                  handleOpenPaneTab('citation', { ref, versionId })
                                }
                                onRetry={() =>
                                  submitPrompt(turn.user_prompt, turn.retained_date)
                                }
                              />
                            ) : turn.outcome === 'clarifying' ? (
                              /* Outcome 2: Clarifying question (E17) */
                              <ClarificationCard
                                clarificationQuestion={
                                  turn.rawAnswer?.clarification_question
                                }
                                onSubmitClarification={(vals) => {
                                  const detail =
                                    vals.freeText ||
                                    Object.entries(vals)
                                      .map(([k, v]) => `${k}: ${v}`)
                                      .join(', ')
                                  submitPrompt(
                                    `${turn.user_prompt} (${detail})`,
                                    turn.retained_date
                                  )
                                }}
                              />
                            ) : turn.outcome === 'unsupported_language' ? (
                              /* Outcome 3: Unsupported language from backend (E19) */
                              <UnsupportedLanguageCard
                                detail={
                                  turn.errorMessage ||
                                  turn.rawAnswer?.refusal_reason
                                }
                                onReformulate={() =>
                                  setComposerValue(turn.user_prompt)
                                }
                              />
                            ) : turn.outcome === 'error' ? (
                              /* Outcome 4: Network / 503 error */
                              <TurnErrorCard
                                message={turn.errorMessage}
                                onRetry={() =>
                                  submitPrompt(turn.user_prompt, turn.retained_date)
                                }
                              />
                            ) : turn.outcome === 'refusal' ? (
                              /* Outcome 5: Dignified Refusal (UC10) */
                              <RefusalCard
                                answer={turn.rawAnswer}
                                onOpenCitation={(ref, versionId) =>
                                  handleOpenPaneTab('citation', { ref, versionId })
                                }
                                onReformulate={() =>
                                  setComposerValue(turn.user_prompt)
                                }
                                onSpecifyDate={() => {
                                  setComposerValue(turn.user_prompt)
                                  setRetainedDate('1993-03-12')
                                }}
                              />
                            ) : (
                              /* Outcome 6: Unboxed Verified Answer Document */
                              <AnswerSheet
                                turn={turn}
                                activeClaimMarker={activeClaimMarker}
                                onOpenPaneTab={handleOpenPaneTab}
                              />
                            )}
                          </div>
                        )
                      }}
                    />
                  </SignatureScrollPane>
                </>
              )}

              {activePage === 'bibliotheque' && (
                <BibliothequePage
                  key={libraryInitialTextRefKey || 'index'}
                  initialTextRefKey={libraryInitialTextRefKey}
                  onOpenPaneTab={handleOpenPaneTab}
                  onCompareVersions={({ fromVersionId, toVersionId }, ref) => {
                    setComparePreset({ fromVersionId, toVersionId })
                    handleOpenPaneTab('comparatif', ref ? { ref } : {})
                  }}
                />
              )}

              {activePage === 'graphe' && (
                <GraphePage
                  onOpenBibliotheque={(refKey) => {
                    setLibraryInitialTextRefKey(refKey || null)
                    setActivePage('bibliotheque')
                  }}
                  routeKey={routeKey}
                />
              )}

              {activePage === 'collecte' && (
                <CollectePage
                  collecteData={fakeAtelierData.collecte}
                  onOpenRevue={() => setActivePage('revue')}
                />
              )}

              {activePage === 'revue' && (
                <RevuePage
                  revueData={fakeAtelierData.revue}
                  paneOpen={paneOpen}
                />
              )}

              {activePage === 'evaluation' && (
                <EvaluationPage
                  evalData={fakeAtelierData.evaluation}
                  onInspectTurn={(tid) => {
                    handleSelectTurn(tid)
                    handleOpenPaneTab('preuve', { turnId: tid })
                  }}
                />
              )}
            </main>
          </ErrorBoundary>
        </div>

        {/* Right Workbench Panel (Sec. 4.2) */}
        <WorkbenchPane
          open={paneOpen}
          onClose={() => setPaneOpen(false)}
          openTabs={openTabs}
          activeTabId={activeTabId}
          onSelectTab={setActiveTabId}
          onCloseTab={handleCloseTab}
          article={currentArticle}
          articleLoading={articleLoading}
          articleError={articleError}
          onRetryArticle={() => {
            if (selectedArticleRef) {
              setArticleLoading(true)
              setArticleError(null)
              setArticleFetchNonce((n) => n + 1)
            }
          }}
          selectedVersionId={selectedVersionId}
          onSelectVersion={setSelectedVersionId}
          onOpenArticleRef={(ref, opts = {}) =>
            handleOpenPaneTab('citation', { ref, ...opts })
          }
          onCompareVersions={({ fromVersionId, toVersionId }) => {
            setComparePreset({ fromVersionId, toVersionId })
            handleOpenPaneTab('comparatif')
          }}
          comparePreset={comparePreset}
          turn={currentPrimaryTurn}
          activeClaimMarker={activeClaimMarker}
          onSelectClaimMarker={setActiveClaimMarker}
          routeKey={routeKey}
        />
      </div>

      {/* Command Palette (Cmd/Ctrl+K) */}
      <CommandPalette
        open={commandPaletteOpen}
        onClose={() => setCommandPaletteOpen(false)}
        questions={starterQuestions}
        recents={recents}
        texts={liveTexts}
        onSelectTurn={handleSelectTurn}
        onSelectQuestion={(dq) => submitPrompt(dq.prompt, dq.asOf || null)}
        onOpenText={(refKey) => {
          setLibraryInitialTextRefKey(refKey)
          setActivePage('bibliotheque')
        }}
        onSelectPage={(p) => {
          if (p === 'bibliotheque') setLibraryInitialTextRefKey(null)
          setActivePage(p)
        }}
        onToggleTheme={() =>
          handleSetThemeMode(resolvedTheme === 'dark' ? 'light' : 'dark')
        }
        routeKey={routeKey}
      />
    </div>
  )
}

// @feature F6.1  Home - main Jurideazor application workspace wrapped in LocaleProvider
// @tests   frontend/tests/Home.test.jsx
// @demo    npm run dev
export function Home() {
  return (
    <ErrorBoundary scope="shell">
      <LocaleProvider defaultLocale="en">
        <HomeWorkspace />
      </LocaleProvider>
    </ErrorBoundary>
  )
}

export default Home
