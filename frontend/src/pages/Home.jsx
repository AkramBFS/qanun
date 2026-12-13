import { useState, useEffect, useCallback, useRef, useMemo } from 'react'
import {
  ApiError,
  askQuestionStream,
  getArticleDetail,
  getHealth,
  getTextDetail,
  listTexts,
  parseArticleRef,
} from '../api/client'
import {
  answerToTurn,
  buildCitationView,
  buildLiveWorkLog,
} from '../api/adapters'
import {
  STORAGE_KEY_V1,
  STORAGE_KEY_V2,
  buildHistory,
  findConversationForTurn,
  formatClarificationReply,
  loadConversationsState,
  newConversationId,
  resolvePaneTurn,
  saveConversationsState,
} from '../api/history'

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

const DEV_MODE_STORAGE_KEY = 'juri_developer_mode'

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

  const initialDeveloperMode = (() => {
    try {
      return localStorage.getItem(DEV_MODE_STORAGE_KEY) === 'true'
    } catch {
      return false
    }
  })()

  const initialPage = urlParams.get('page') || 'ask'
  const initialConvParam = urlParams.get('conv') || urlParams.get('conversation')
  const initialTurnParam = urlParams.get('turn')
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
  const [developerMode, setDeveloperMode] = useState(initialDeveloperMode)
  const [storageErrorToast, setStorageErrorToast] = useState(false)

  const showDevDetails = developerMode || soutenanceMode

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

  const handleToggleDeveloperMode = () => {
    setDeveloperMode((prev) => {
      const next = !prev
      try {
        localStorage.setItem(DEV_MODE_STORAGE_KEY, next ? 'true' : 'false')
      } catch {
        setStorageErrorToast(true)
      }
      return next
    })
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

  const healthStatus =
    healthLoading && !health && !healthError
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

  /* Conversation state persisted in v2 localStorage with one-time v1 migration */
  const [convState, setConvState] = useState(() => loadConversationsState())
  const conversations = convState.conversations
  const turnsMap = convState.turnsMap

  const updateConvState = useCallback((updater) => {
    setConvState((prev) => {
      const next = updater(prev)
      if (!saveConversationsState(next)) {
        setStorageErrorToast(true)
      }
      return next
    })
  }, [])

  const [activeConversationId, setActiveConversationId] = useState(() => {
    if (
      initialConvParam &&
      convState.conversations.some((c) => c.id === initialConvParam)
    ) {
      return initialConvParam
    }
    if (initialTurnParam) {
      const ownerId = findConversationForTurn(
        convState.conversations,
        initialTurnParam
      )
      if (ownerId) return ownerId
    }
    return newConversationId()
  })

  const [composerValue, setComposerValue] = useState('')
  const [retainedDate, setRetainedDate] = useState('today')
  const [scopeText, setScopeText] = useState(null)
  const [replyLanguage, setReplyLanguage] = useState(null)
  const [isRunning, setIsRunning] = useState(false)
  const [pendingQuestion, setPendingQuestion] = useState(null)
  const [pendingStages, setPendingStages] = useState([])
  const [pendingCurrentStage, setPendingCurrentStage] = useState(null)
  const [pendingLogExpanded, setPendingLogExpanded] = useState(false)
  const [pendingSelectedStage, setPendingSelectedStage] = useState(null)
  const [transientErrorTurn, setTransientErrorTurn] = useState(null)
  const [validationError, setValidationError] = useState(null)
  const [expandedLogs, setExpandedLogs] = useState({})
  const [selectedStages, setSelectedStages] = useState({})
  const [focusedTurnId, setFocusedTurnId] = useState(initialTurnParam || null)
  const [activeClaimMarker, setActiveClaimMarker] = useState(null)
  const askAbortRef = useRef(null)

  const activeConversation = useMemo(
    () => conversations.find((c) => c.id === activeConversationId) || null,
    [conversations, activeConversationId]
  )

  const activeTurns = useMemo(
    () =>
      (activeConversation?.turnIds || [])
        .map((id) => turnsMap[id])
        .filter(Boolean),
    [activeConversation, turnsMap]
  )

  const focusedTurn = useMemo(
    () => resolvePaneTurn(activeTurns, focusedTurnId),
    [activeTurns, focusedTurnId]
  )

  const focusedTurnIdx = useMemo(() => {
    if (!focusedTurn || activeTurns.length === 0) return 0
    const idx = activeTurns.findIndex((turn) => turn.id === focusedTurn.id)
    return idx === -1 ? Math.max(0, activeTurns.length - 1) : idx
  }, [activeTurns, focusedTurn])

  const focusTurnByIndex = useCallback(
    (idx) => {
      const target = activeTurns[idx]
      if (target) {
        setFocusedTurnId(target.id)
      }
      const el = document.getElementById(`prompt-turn-${idx}`)
      el?.scrollIntoView?.({ behavior: 'smooth', block: 'start' })
    },
    [activeTurns]
  )

  const activeTurnsRef = useRef(activeTurns)
  const activeConvIdRef = useRef(activeConversationId)
  useEffect(() => {
    activeTurnsRef.current = activeTurns
    activeConvIdRef.current = activeConversationId
  }, [activeTurns, activeConversationId])

  /* Keep URL ?conv= synced with persisted active conversation (drop legacy ?turn=) */
  useEffect(() => {
    if (typeof window === 'undefined' || !window.history?.replaceState) return
    try {
      const url = new URL(window.location.href)
      url.searchParams.delete('turn')
      if (activeConversation) {
        url.searchParams.set('conv', activeConversation.id)
      } else {
        url.searchParams.delete('conv')
      }
      const nextSearch = url.searchParams.toString()
      const nextUrl = `${url.pathname}${nextSearch ? `?${nextSearch}` : ''}${url.hash}`
      window.history.replaceState(null, '', nextUrl)
    } catch {
      /* ignore history API restrictions */
    }
  }, [activeConversation])

  /* Smoothly scroll to a newly appended turn without jumping to top */
  const prevThreadRef = useRef({ convId: activeConversationId, count: activeTurns.length })
  useEffect(() => {
    const prev = prevThreadRef.current
    if (prev.convId === activeConversationId && activeTurns.length > prev.count) {
      const targetIdx = activeTurns.length - 1
      const scrollNow = () => {
        const el = document.getElementById(`prompt-turn-${targetIdx}`)
        if (el && typeof el.scrollIntoView === 'function') {
          el.scrollIntoView({ behavior: 'smooth', block: 'start' })
        }
      }
      if (typeof window !== 'undefined' && window.requestAnimationFrame) {
        window.requestAnimationFrame(scrollNow)
      } else {
        scrollNow()
      }
    }
    prevThreadRef.current = { convId: activeConversationId, count: activeTurns.length }
  }, [activeConversationId, activeTurns.length])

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
    setPendingStages([])
    setPendingCurrentStage(null)
    setPendingLogExpanded(false)
    setPendingSelectedStage(null)
    setTransientErrorTurn(null)
    setValidationError(null)
    setActivePage('ask')
    setActiveConversationId(newConversationId())
    setFocusedTurnId(null)
    setActiveClaimMarker(null)
    setComposerValue('')
    setRetainedDate('today')
  }, [])

  /* Global keyboard shortcuts: Cmd/Ctrl+K (Search Palette), Cmd/Ctrl+Shift+O (New Chat), Alt+Up/Down (Prompt Rail) */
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
        if (activeTurns.length > 1) {
          e.preventDefault()
          const targetIdx =
            e.key === 'ArrowUp'
              ? Math.max(0, focusedTurnIdx - 1)
              : Math.min(activeTurns.length - 1, focusedTurnIdx + 1)
          focusTurnByIndex(targetIdx)
        }
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [activeTurns.length, focusedTurnIdx, focusTurnByIndex, handleNewQuestion])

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
      asOf: '1993-01-01',
      primary: true,
    },
    {
      id: 'starter-2',
      label: t('starter.q2.label'),
      prompt: t('starter.q2.prompt'),
      asOf: '2000-01-01',
      primary: true,
    },
    {
      id: 'starter-3',
      label: t('starter.q3.label'),
      prompt: t('starter.q3.prompt'),
      asOf: null,
      primary: true,
    },
    {
      id: 'starter-4',
      label: t('starter.q4.label'),
      prompt: t('starter.q4.prompt'),
      asOf: null,
      primary: true,
    },
    {
      id: 'starter-5',
      label: t('starter.q5.label'),
      prompt: t('starter.q5.prompt'),
      asOf: null,
      primary: false,
    },
    {
      id: 'starter-6',
      label: t('starter.q6.label'),
      prompt: t('starter.q6.prompt'),
      asOf: '1995-01-01',
      primary: false,
    },
    {
      id: 'starter-7',
      label: t('starter.q7.label'),
      prompt: t('starter.q7.prompt'),
      asOf: '1998-01-01',
      primary: false,
    },
    {
      id: 'starter-8',
      label: t('starter.q8.label'),
      prompt: t('starter.q8.prompt'),
      asOf: null,
      primary: false,
    },
  ]

  const handleSelectConversation = (convOrTurnId) => {
    setActivePage('ask')
    setValidationError(null)
    setTransientErrorTurn(null)
    const matched = findConversationForTurn(conversations, convOrTurnId)
    if (matched) {
      if (matched !== activeConversationId) {
        setFocusedTurnId(null)
        setActiveClaimMarker(null)
      }
      setActiveConversationId(matched)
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

      const targetConvId = activeConvIdRef.current
      const historyPayload = buildHistory(activeTurnsRef.current)

      setValidationError(null)
      setTransientErrorTurn(null)
      setIsRunning(true)
      setPendingQuestion(trimmed)
      setPendingStages([])
      setPendingCurrentStage(null)
      setPendingLogExpanded(false)
      setPendingSelectedStage(null)
      setComposerValue('')

      const handleStreamEvent = (ev) => {
        if (controller.signal.aborted) return
        if (ev.type === 'stage_started') {
          setPendingCurrentStage({ stage: ev.stage, name: ev.name })
        } else if (ev.type === 'stage' && ev.trace) {
          setPendingStages((prev) => {
            const idx = prev.findIndex((s) => s.stage === ev.trace.stage)
            if (idx === -1) return [...prev, ev.trace]
            const copy = [...prev]
            copy[idx] = ev.trace
            return copy
          })
          setPendingCurrentStage((cur) =>
            cur && cur.stage === ev.trace.stage ? null : cur
          )
        }
      }

      const matchedScope = scopeText
        ? liveTexts.find(
            (txt) =>
              txt.ref_key === scopeText ||
              txt.title === scopeText ||
              txt.short_title === scopeText
          )
        : null
      const scopeRefKeys = matchedScope?.ref_key ? [matchedScope.ref_key] : null

      try {
        const { answer, personalDataWarning, personalDataCategories } =
          await askQuestionStream(
            {
              question: trimmed,
              as_of_date: asOfDate,
              language: replyLanguage,
              scope_ref_keys: scopeRefKeys,
              history: historyPayload,
              conversation_id: targetConvId,
              debug: true,
            },
            { signal: controller.signal, onEvent: handleStreamEvent }
          )

        if (controller.signal.aborted) return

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

        if (isUnsupportedLangRefusal || answer?.status === 'error') {
          setTransientErrorTurn({
            ...turn,
            outcome: isUnsupportedLangRefusal ? 'unsupported_language' : 'error',
            errorMessage: answer?.refusal_reason || t('state.turnErrorBody'),
          })
          return
        }

        updateConvState((prev) => {
          const existing = prev.conversations.find((c) => c.id === targetConvId)
          const updatedConv = existing
            ? {
                ...existing,
                updated_at: turn.created_at,
                turnIds: [...existing.turnIds, turn.id],
              }
            : {
                id: targetConvId,
                title: turn.title,
                created_at: turn.created_at,
                updated_at: turn.created_at,
                turnIds: [turn.id],
              }
          const otherConvs = prev.conversations.filter((c) => c.id !== targetConvId)
          return {
            conversations: [updatedConv, ...otherConvs],
            turnsMap: {
              ...prev.turnsMap,
              [turn.id]: turn,
            },
          }
        })
        if (targetConvId === activeConvIdRef.current) {
          setFocusedTurnId(null)
          setActiveClaimMarker(null)
        }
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
          setTransientErrorTurn({
            id: `err-${Date.now()}`,
            user_prompt: trimmed,
            retained_date: asOfDate,
            outcome: 'unsupported_language',
            errorMessage: msg,
          })
        } else if (err instanceof ApiError && err.isValidation) {
          setComposerValue(trimmed)
          setValidationError(msg || t('composer.validationErrorTitle'))
        } else {
          setTransientErrorTurn({
            id: `err-${Date.now()}`,
            user_prompt: trimmed,
            retained_date: asOfDate,
            outcome: 'error',
            errorMessage: msg || t('state.turnErrorBody'),
          })
          refreshHealth()
        }
      } finally {
        setIsRunning(false)
        setPendingQuestion(null)
        setPendingStages([])
        setPendingCurrentStage(null)
        if (askAbortRef.current === controller) {
          askAbortRef.current = null
        }
      }
    },
    [retainedDate, scopeText, liveTexts, replyLanguage, updateConvState, t, refreshHealth]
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
    setPendingStages([])
    setPendingCurrentStage(null)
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
    if (opts.turnId !== undefined) {
      setFocusedTurnId(opts.turnId || null)
    }
    if (opts.claimMarker !== undefined) {
      const markerTurnId = opts.turnId ?? focusedTurn?.id ?? null
      setActiveClaimMarker(
        opts.claimMarker != null && markerTurnId
          ? { turnId: markerTurnId, marker: opts.claimMarker }
          : null
      )
    } else if (
      opts.turnId &&
      activeClaimMarker &&
      activeClaimMarker.turnId !== opts.turnId
    ) {
      setActiveClaimMarker(null)
    }
    if (!openTabs.includes(tabId)) {
      setOpenTabs((prev) => [...prev, tabId])
    }
    setActiveTabId(tabId)
    setPaneOpen(true)
    if (typeof window !== 'undefined' && window.innerWidth < 1280) {
      setSidebarCollapsed(true)
    }
  }

  const handleSelectPaneTab = (tabId) => {
    if (!openTabs.includes(tabId)) {
      setOpenTabs((prev) => [...prev, tabId])
    }
    setActiveTabId(tabId)
  }

  const handleCloseTab = (tabId) => {
    const coreTabs = ['citation', 'timemachine', 'comparatif', 'preuve']
    if (coreTabs.includes(tabId)) {
      return
    }
    const remaining = openTabs.filter((tab) => tab !== tabId)
    setOpenTabs(remaining)
    if (activeTabId === tabId && remaining.length > 0) {
      setActiveTabId(remaining[0])
    }
  }

  const currentArticle = buildCitationView(
    articleDetail,
    articleTextDetail,
    selectedVersionId,
    highlightQuote
  )

  const sidebarRecents = useMemo(
    () =>
      conversations.map((conv) => {
        const lastTurnId = conv.turnIds[conv.turnIds.length - 1]
        const lastTurn = turnsMap[lastTurnId]
        return {
          id: conv.id,
          title: conv.title,
          created_at: conv.updated_at || conv.created_at,
          outcome: lastTurn?.outcome,
        }
      }),
    [conversations, turnsMap]
  )

  const handleRenameConversation = (convId, newTitle) => {
    updateConvState((prev) => ({
      ...prev,
      conversations: prev.conversations.map((c) =>
        c.id === convId ? { ...c, title: newTitle } : c
      ),
    }))
  }

  const handleDeleteConversation = (convId) => {
    const targetConv = conversations.find((c) => c.id === convId)
    const deletedTurnIds = new Set(targetConv?.turnIds || [])
    updateConvState((prev) => {
      const target = prev.conversations.find((c) => c.id === convId)
      const nextTurns = { ...prev.turnsMap }
      ;(target?.turnIds || []).forEach((tid) => {
        delete nextTurns[tid]
      })
      return {
        conversations: prev.conversations.filter((c) => c.id !== convId),
        turnsMap: nextTurns,
      }
    })
    if (convId === activeConversationId || (focusedTurnId && deletedTurnIds.has(focusedTurnId))) {
      setFocusedTurnId(null)
    }
    if (
      convId === activeConversationId ||
      (activeClaimMarker?.turnId && deletedTurnIds.has(activeClaimMarker.turnId))
    ) {
      setActiveClaimMarker(null)
    }
    if (convId === activeConversationId) {
      setActiveConversationId(newConversationId())
      setTransientErrorTurn(null)
    }
  }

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
        .map(
          (c, idx) =>
            `- [${idx + 1}] ${c.ref} (${c.valid_from || '—'} -> ${c.valid_to || 'in force'})`
        )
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
        a.download = 'jurideazor-conversation.md'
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
    percent:
      activeTurns.length === 1
        ? 25
        : 12 + (idx / (activeTurns.length - 1)) * 76,
  }))

  /* Dismiss key closes floating layers on page or conversation switch, never on turn append */
  const dismissRouteKey = `${activePage}-${activeConversationId}`

  const liveWorkLog = useMemo(
    () => buildLiveWorkLog(pendingStages, pendingCurrentStage),
    [pendingStages, pendingCurrentStage]
  )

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
      return activeConversation
        ? localize(activeConversation.title)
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
    <div className="min-h-screen h-screen w-full overflow-clip flex flex-col bg-[var(--canvas)] text-[var(--text-1)]">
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

      <div className="flex-1 flex min-h-0 overflow-clip relative">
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
          recents={sidebarRecents}
          activeTurnId={activeConversation?.id || null}
          onSelectTurn={handleSelectConversation}
          onRenameTurn={handleRenameConversation}
          onDeleteTurn={handleDeleteConversation}
          reviewPendingCount={0}
          palette={palette}
          onSetPalette={handleSetPalette}
          themeMode={themeMode}
          onSetThemeMode={handleSetThemeMode}
          developerMode={developerMode}
          onToggleDeveloperMode={handleToggleDeveloperMode}
          onClearLocalHistory={() => {
            setConvState({ conversations: [], turnsMap: {} })
            setActiveConversationId(newConversationId())
            setFocusedTurnId(null)
            setActiveClaimMarker(null)
            setTransientErrorTurn(null)
            try {
              localStorage.removeItem(STORAGE_KEY_V2)
              localStorage.removeItem(STORAGE_KEY_V1)
            } catch {
              setStorageErrorToast(true)
            }
          }}
          routeKey={dismissRouteKey}
        />

        {/* Center Main Region (TopBar + Canvas, min-w-0 flex-1) */}
        <div className="flex-1 flex flex-col min-w-0 min-h-0 overflow-clip bg-[var(--canvas)]">
          <TopBar
            sidebarCollapsed={sidebarCollapsed}
            onToggleSidebar={() => setSidebarCollapsed((v) => !v)}
            onOpenMobileDrawer={() => setMobileDrawerOpen(true)}
            breadcrumbGroup={getBreadcrumbSection()}
            questionTitle={getQuestionTitle()}
            onTitleChange={(newTitle) => {
              if (activeConversation) {
                handleRenameConversation(activeConversation.id, newTitle)
              }
            }}
            canExport={activePage === 'ask' && activeTurns.length > 0}
            onExportAction={handleExportAction}
            onDeleteActiveTurn={() => {
              if (activeConversation) {
                handleDeleteConversation(activeConversation.id)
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
            routeKey={dismissRouteKey}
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

          {/* Main Canvas Area — keyed only by activePage so appending turns never remounts */}
          <ErrorBoundary key={activePage} scope="route">
            <main className="page-fade-in flex-1 min-h-0 overflow-clip flex flex-col relative">
              {activePage === 'ask' && (
                <>
                  <PromptRail
                    turns={activeTurns}
                    activeTurnIdx={focusedTurnIdx}
                    onJumpToTurn={focusTurnByIndex}
                  />

                  <SignatureScrollPane
                    ticks={conversationTicks}
                    activeTickId={`tick-${focusedTurnIdx}`}
                    onTickClick={(tick) => {
                      const idx = Number(tick.id.split('-')[1])
                      if (!Number.isNaN(idx)) focusTurnByIndex(idx)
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
                      replyLanguage={replyLanguage}
                      onReplyLanguageChange={setReplyLanguage}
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
                      routeKey={dismissRouteKey}
                      transientErrorTurn={transientErrorTurn}
                      renderTransientError={(errTurn) =>
                        errTurn.outcome === 'unsupported_language' ? (
                          <UnsupportedLanguageCard
                            detail={errTurn.errorMessage}
                            onReformulate={() => {
                              setComposerValue(errTurn.user_prompt)
                              setTransientErrorTurn(null)
                            }}
                          />
                        ) : (
                          <TurnErrorCard
                            message={errTurn.errorMessage}
                            onRetry={() =>
                              submitPrompt(errTurn.user_prompt, errTurn.retained_date)
                            }
                          />
                        )
                      }
                      renderPending={() => (
                        <WorkLog
                          workLog={liveWorkLog}
                          isRunning={true}
                          developerMode={showDevDetails}
                          expanded={pendingLogExpanded}
                          onToggleExpand={() => setPendingLogExpanded((v) => !v)}
                          selectedStageId={pendingSelectedStage}
                          onSelectStage={setPendingSelectedStage}
                          onOpenCitation={(ref) =>
                            handleOpenPaneTab('citation', { ref })
                          }
                        />
                      )}
                      renderTurn={(turn) => {
                        const isExpanded = expandedLogs[turn.id] ?? false
                        const interpreted =
                          turn.rawAnswer?.follow_up &&
                          turn.rawAnswer?.standalone_question
                            ? turn.rawAnswer.standalone_question
                            : null
                        return (
                          <div className="space-y-4">
                            {turn.work_log && (
                              <WorkLog
                                workLog={turn.work_log}
                                questionType={turn.question_type}
                                retainedDate={turn.retained_date}
                                isRunning={false}
                                developerMode={showDevDetails}
                                expanded={isExpanded}
                                onToggleExpand={() => {
                                  setFocusedTurnId(turn.id)
                                  setExpandedLogs((prev) => ({
                                    ...prev,
                                    [turn.id]: !isExpanded,
                                  }))
                                }}
                                selectedStageId={selectedStages[turn.id]}
                                onSelectStage={(stId) => {
                                  setFocusedTurnId(turn.id)
                                  setSelectedStages((prev) => ({
                                    ...prev,
                                    [turn.id]: stId,
                                  }))
                                }}
                                onOpenCitation={(ref) =>
                                  handleOpenPaneTab('citation', { ref, turnId: turn.id })
                                }
                              />
                            )}

                            {interpreted && (
                              <div
                                data-testid="interpreted-as-line"
                                className="text-[12.5px] text-[var(--text-3)] flex items-baseline gap-1.5 flex-wrap"
                              >
                                <span className="shrink-0">
                                  {t('turn.interpretedAs')}
                                </span>
                                <span
                                  dir="auto"
                                  className="text-[var(--text-2)] italic break-words [overflow-wrap:anywhere]"
                                >
                                  {interpreted}
                                </span>
                              </div>
                            )}

                            {/* Outcome 1: Retrieval-only mode (E12) */}
                            {turn.outcome === 'retrieval_only' ? (
                              <RetrievalOnlyTurn
                                articles={turn.rawAnswer?.retrieved || []}
                                language={turn.rawAnswer?.language}
                                explanation={turn.rawAnswer?.explanation}
                                onOpenCitation={(ref, versionId) =>
                                  handleOpenPaneTab('citation', {
                                    ref,
                                    versionId,
                                    turnId: turn.id,
                                  })
                                }
                                onRetry={() =>
                                  submitPrompt(turn.user_prompt, turn.retained_date)
                                }
                              />
                            ) : turn.outcome === 'clarifying' ? (
                              /* Outcome 2: Clarifying question (E17) — server-side condensation */
                              <ClarificationCard
                                language={turn.rawAnswer?.language}
                                clarificationQuestion={
                                  turn.rawAnswer?.clarification_question
                                }
                                onSubmitClarification={(vals) => {
                                  const reply = formatClarificationReply(vals)
                                  if (reply) {
                                    submitPrompt(reply, turn.retained_date)
                                  }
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
                                  handleOpenPaneTab('citation', {
                                    ref,
                                    versionId,
                                    turnId: turn.id,
                                  })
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
                                activeClaimMarker={
                                  activeClaimMarker && activeClaimMarker.turnId === turn.id
                                    ? activeClaimMarker.marker
                                    : null
                                }
                                onOpenPaneTab={(tabId, opts = {}) =>
                                  handleOpenPaneTab(tabId, {
                                    ...opts,
                                    turnId: opts.turnId ?? turn.id,
                                  })
                                }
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
                  onCompareVersions={(preset, ref) => {
                    setComparePreset(preset)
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
                  routeKey={dismissRouteKey}
                />
              )}

              {activePage === 'collecte' && (
                <CollectePage
                  onOpenRevue={() => setActivePage('revue')}
                />
              )}

              {activePage === 'revue' && (
                <RevuePage paneOpen={paneOpen} />
              )}

              {activePage === 'evaluation' && <EvaluationPage />}
            </main>
          </ErrorBoundary>
        </div>

        {/* Right Workbench Panel (Sec. 4.2) */}
        <WorkbenchPane
          open={paneOpen}
          onClose={() => setPaneOpen(false)}
          openTabs={openTabs}
          activeTabId={activeTabId}
          onSelectTab={handleSelectPaneTab}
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
          onCompareVersions={(preset) => {
            setComparePreset(preset)
            handleOpenPaneTab('comparatif')
          }}
          comparePreset={comparePreset}
          turn={focusedTurn}
          developerMode={showDevDetails}
          activeClaimMarker={
            activeClaimMarker &&
            focusedTurn &&
            activeClaimMarker.turnId === focusedTurn.id
              ? activeClaimMarker.marker
              : null
          }
          onSelectClaimMarker={(marker) =>
            setActiveClaimMarker(
              marker != null && focusedTurn
                ? { turnId: focusedTurn.id, marker }
                : null
            )
          }
          routeKey={dismissRouteKey}
        />
      </div>

      {/* Command Palette (Cmd/Ctrl+K) */}
      <CommandPalette
        open={commandPaletteOpen}
        onClose={() => setCommandPaletteOpen(false)}
        questions={starterQuestions}
        recents={sidebarRecents}
        texts={liveTexts}
        onSelectTurn={handleSelectConversation}
        onSelectQuestion={(dq) => submitPrompt(dq.prompt, dq.asOf || null)}
        onOpenText={(refKey) => {
          setLibraryInitialTextRefKey(refKey)
          setActivePage('bibliotheque')
        }}
        onOpenCitation={(ref) => {
          handleOpenPaneTab('citation', { ref })
        }}
        onSelectPage={(p) => {
          if (p === 'bibliotheque') setLibraryInitialTextRefKey(null)
          setActivePage(p)
        }}
        onToggleTheme={() =>
          handleSetThemeMode(resolvedTheme === 'dark' ? 'light' : 'dark')
        }
        routeKey={dismissRouteKey}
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
