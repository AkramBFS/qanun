import { useState, useEffect, useCallback } from 'react'
import { getHealth } from '../api/client'
import fakeCorpus from '../../../data/fixtures/fake_ui_corpus.json'
import fakeTurnsData from '../../../data/fixtures/fake_ui_turns.json'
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

  /* Conversation & Composer state */
  const [recents, setRecents] = useState(fakeTurnsData.recents || [])
  const [turnsMap, setTurnsMap] = useState(fakeTurnsData.turns || {})
  const [activeTurnIds, setActiveTurnIds] = useState(
    initialTurn ? [initialTurn] : []
  )
  const [composerValue, setComposerValue] = useState('')
  const [retainedDate, setRetainedDate] = useState("aujourd'hui")
  const [scopeText, setScopeText] = useState(null)
  const [isRunning, setIsRunning] = useState(false)
  const [expandedLogs, setExpandedLogs] = useState({})
  const [selectedStages, setSelectedStages] = useState({})
  const [activeClaimMarker, setActiveClaimMarker] = useState(null)

  /* Right Panel (WorkbenchPane) state (Sec. 4.2) */
  const [paneOpen, setPaneOpen] = useState(Boolean(initialPane))
  const [openTabs, setOpenTabs] = useState([
    'citation',
    'timemachine',
    'comparatif',
    'preuve',
  ])
  const [activeTabId, setActiveTabId] = useState(initialPane || 'citation')
  const [selectedArtId, setSelectedArtId] = useState('fake-art-1')
  const [selectedVersionId, setSelectedVersionId] = useState('fake-ver-1-v3')

  const handleNewQuestion = useCallback(() => {
    setActivePage('ask')
    setActiveTurnIds([])
    setComposerValue('')
    setRetainedDate("aujourd'hui")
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

  const handleSelectTurn = (turnId) => {
    setActivePage('ask')
    if (turnId === 'turn-direct') {
      setActiveTurnIds(['turn-direct', 'turn-dated'])
    } else {
      setActiveTurnIds([turnId])
    }
  }

  const handleSubmitQuestion = () => {
    if (!composerValue.trim()) return
    const q = composerValue.toLowerCase()
    let targetTurnId = 'turn-direct'
    if (q.includes('1993')) targetTurnId = 'turn-dated'
    else if (
      q.includes('calcul') ||
      q.includes('contrat') ||
      q.includes('ancienneté') ||
      q.includes('seniority')
    )
      targetTurnId = 'turn-practical'
    else if (q.includes('circulaire') || q.includes('instruction') || q.includes('circular'))
      targetTurnId = 'turn-circulaire'
    else if (q.includes('étrangère') || q.includes('france') || q.includes('foreign'))
      targetTurnId = 'turn-refusal'
    else if (q.includes('situation') || q.includes('precisely'))
      targetTurnId = 'turn-clarify'

    setIsRunning(true)
    setExpandedLogs((prev) => ({ ...prev, [targetTurnId]: true }))
    setActiveTurnIds((prev) =>
      prev.includes(targetTurnId) ? prev : [...prev, targetTurnId]
    )
    setComposerValue('')

    setTimeout(() => {
      setIsRunning(false)
      setTimeout(() => {
        setExpandedLogs((prev) => ({ ...prev, [targetTurnId]: false }))
      }, 600)
    }, 550)
  }

  const handleOpenPaneTab = (tabId, opts = {}) => {
    if (opts.artId) setSelectedArtId(opts.artId)
    if (opts.versionId) setSelectedVersionId(opts.versionId)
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
  const currentPrimaryTurn =
    activeTurns[activeTurns.length - 1] || turnsMap['turn-direct']
  const currentArticle =
    (fakeCorpus.articles || []).find((a) => a.id === selectedArtId) ||
    fakeCorpus.articles[0]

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
            setRecents((prev) =>
              prev.map((r) => (r.id === id ? { ...r, title: newTitle } : r))
            )
            if (turnsMap[id]) {
              setTurnsMap((prev) => ({
                ...prev,
                [id]: { ...prev[id], title: newTitle },
              }))
            }
          }}
          onDeleteTurn={(id) => {
            setRecents((prev) => prev.filter((r) => r.id !== id))
            setActiveTurnIds((prev) => prev.filter((tid) => tid !== id))
          }}
          reviewPendingCount={(fakeAtelierData.revue?.items || []).length}
          palette={palette}
          onSetPalette={handleSetPalette}
          themeMode={themeMode}
          onSetThemeMode={handleSetThemeMode}
          onClearLocalHistory={() => setActiveTurnIds([])}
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
                setTurnsMap((prev) => ({
                  ...prev,
                  [currentPrimaryTurn.id]: {
                    ...prev[currentPrimaryTurn.id],
                    title: newTitle,
                  },
                }))
                setRecents((prev) =>
                  prev.map((r) =>
                    r.id === currentPrimaryTurn.id
                      ? { ...r, title: newTitle }
                      : r
                  )
                )
              }
            }}
            canExport={activePage === 'ask' && activeTurns.length > 0}
            onDeleteActiveTurn={() => {
              if (currentPrimaryTurn) {
                setRecents((prev) =>
                  prev.filter((r) => r.id !== currentPrimaryTurn.id)
                )
                setActiveTurnIds((prev) =>
                  prev.filter((tid) => tid !== currentPrimaryTurn.id)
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
                      onStopRunning={() => setIsRunning(false)}
                      retainedDate={retainedDate}
                      onDateChange={setRetainedDate}
                      scopeText={scopeText}
                      onScopeChange={setScopeText}
                      retrievalOnly={false}
                      maintenanceMode={maintenanceMode}
                      corpusEmptyMode={corpusEmptyMode}
                      corpusTexts={fakeCorpus.texts}
                      demoQuestions={fakeTurnsData.demo_questions}
                      onSelectDemoTurn={handleSelectTurn}
                      onOpenPage={(p) => setActivePage(p)}
                      routeKey={routeKey}
                      renderTurn={(turn) => {
                        const isExpanded = expandedLogs[turn.id] ?? false
                        return (
                          <div className="space-y-4">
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
                            />

                            {/* Outcome 1: Retrieval-only mode */}
                            {turn.outcome === 'retrieval_only' ? (
                              <RetrievalOnlyTurn
                                articles={fakeCorpus.articles}
                                onOpenCitation={(artId) =>
                                  handleOpenPaneTab('citation', { artId })
                                }
                              />
                            ) : turn.outcome === 'clarifying' ? (
                              /* Outcome 2: Clarifying question */
                              <ClarificationCard
                                clarification={turn.clarification}
                                onSubmitClarification={() =>
                                  handleSelectTurn('turn-practical')
                                }
                              />
                            ) : turn.outcome === 'refusal' ? (
                              /* Outcome 3: Dignified Refusal */
                              <RefusalCard
                                refusal={turn.refusal}
                                onOpenCitation={(artId) =>
                                  handleOpenPaneTab('citation', { artId })
                                }
                                onReformulate={() =>
                                  setComposerValue(
                                    'What does ‹the statute› provide regarding ‹concept›?'
                                  )
                                }
                                onSpecifyDate={() => setRetainedDate('12 mars 1993')}
                              />
                            ) : (
                              /* Outcome 4: Unboxed Verified Answer Document (Sec. 6.2) */
                              <AnswerSheet
                                turn={turn}
                                activeClaimMarker={activeClaimMarker}
                                onOpenPaneTab={handleOpenPaneTab}
                                onReplayTurn={(tid) => handleSelectTurn(tid)}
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
                  corpusTexts={fakeCorpus.texts}
                  articles={fakeCorpus.articles}
                  onOpenPaneTab={handleOpenPaneTab}
                />
              )}

              {activePage === 'graphe' && (
                <GraphePage
                  graphData={fakeCorpus.graph}
                  onOpenBibliotheque={() => setActivePage('bibliotheque')}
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
          selectedVersionId={selectedVersionId}
          onSelectVersion={setSelectedVersionId}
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
        questions={fakeTurnsData.demo_questions}
        recents={recents}
        articles={fakeCorpus.articles}
        texts={fakeCorpus.texts}
        onSelectTurn={handleSelectTurn}
        onOpenCitation={(artId) => handleOpenPaneTab('citation', { artId })}
        onSelectPage={(p) => setActivePage(p)}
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
