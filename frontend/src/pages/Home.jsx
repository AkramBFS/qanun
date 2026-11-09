import { useState, useEffect, useCallback } from 'react'
import { getHealth } from '../api/client'
import fakeCorpus from '../../../data/fixtures/fake_ui_corpus.json'
import fakeTurnsData from '../../../data/fixtures/fake_ui_turns.json'
import fakeAtelierData from '../../../data/fixtures/fake_ui_atelier.json'

import {
  Sidebar,
  TopBar,
  PromptRail,
  CommandPalette,
  SettingsModal,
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
import { GalleryPage } from '../components/pages/GalleryPage'
import { SignatureScrollPane } from '../components/primitives/Primitives'

// @feature F6.1  Home - main Jurideazor application workspace integrating Ask, Workbench Pane, Bibliothèque, Graphe, and Atelier
// @tests   frontend/tests/Home.test.jsx
// @demo    npm run dev
export function Home() {
  /* Theme, Soutenance mode, Greyscale audit, and Under the hood state */
  const urlParams = new URLSearchParams(
    typeof window !== 'undefined' ? window.location.search : ''
  )
  const initialTheme =
    urlParams.get('theme') ||
    (() => {
      try {
        return localStorage.getItem('juri_theme') || 'light'
      } catch {
        return 'light'
      }
    })()
  const initialPage = urlParams.get('page') || 'ask'
  const initialTurn = urlParams.get('turn')
  const initialPane = urlParams.get('pane')

  const [theme, setTheme] = useState(initialTheme)
  const [density, setDensity] = useState('confortable')
  const [soutenanceMode, setSoutenanceMode] = useState(
    urlParams.get('soutenance') === '1'
  )
  const [greyscaleMode, setGreyscaleMode] = useState(
    urlParams.get('greyscale') === '1'
  )
  const [underTheHood, setUnderTheHood] = useState(
    urlParams.get('capot') === '1'
  )

  /* Navigation & Shell state */
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false)
  const [activePage, setActivePage] = useState(initialPage) // 'ask' | 'bibliotheque' | 'graphe' | 'collecte' | 'revue' | 'evaluation' | 'galerie'
  const [commandPaletteOpen, setCommandPaletteOpen] = useState(false)
  const [settingsOpen, setSettingsOpen] = useState(false)

  /* Honest System State Simulators (§10.3, §10.4) */
  const [simState, setSimState] = useState({
    retrievalOnly: false,
    networkLost: false,
    maintenance: false,
    corpusEmpty: false,
  })

  /* Conversation & Composer state */
  const [dossiers, setDossiers] = useState(fakeTurnsData.dossiers || [])
  const [recents, setRecents] = useState(fakeTurnsData.recents || [])
  const [turnsMap, setTurnsMap] = useState(fakeTurnsData.turns || {})
  const [activeTurnIds, setActiveTurnIds] = useState(
    initialTurn ? [initialTurn] : []
  ) // empty array = Empty State « Que disent les textes ? »
  const [composerValue, setComposerValue] = useState('')
  const [retainedDate, setRetainedDate] = useState("aujourd'hui")
  const [scopeText, setScopeText] = useState(null)
  const [isRunning, setIsRunning] = useState(false)
  const [expandedLogs, setExpandedLogs] = useState({})
  const [selectedStages, setSelectedStages] = useState({})
  const [activeClaimMarker, setActiveClaimMarker] = useState(null)

  /* Workbench Pane state (§6.4) */
  const [paneOpen, setPaneOpen] = useState(Boolean(initialPane))
  const [openTabs, setOpenTabs] = useState([
    'citation',
    'timemachine',
    'comparatif',
    'preuve',
    'capot',
    'source',
  ])
  const [activeTabId, setActiveTabId] = useState(initialPane || 'citation')
  const [selectedArtId, setSelectedArtId] = useState('fake-art-1')
  const [selectedVersionId, setSelectedVersionId] = useState('fake-ver-1-v3')

  /* Backend health check */
  const [backendOnline, setBackendOnline] = useState(true)

  useEffect(() => {
    let mounted = true
    getHealth()
      .then(() => {
        if (mounted) setBackendOnline(true)
      })
      .catch(() => {
        if (mounted) setBackendOnline(true) // fallback to fixture display when offline
      })
    return () => {
      mounted = false
    }
  }, [])

  /* Sync theme, soutenance, and greyscale attributes to document root */
  useEffect(() => {
    const root = document.documentElement
    root.setAttribute('data-theme', theme)
    root.setAttribute('data-soutenance', soutenanceMode ? 'true' : 'false')
    root.setAttribute('data-greyscale', greyscaleMode ? 'true' : 'false')
    try {
      localStorage.setItem('juri_theme', theme)
    } catch {
      /* ignore storage errors */
    }
  }, [theme, soutenanceMode, greyscaleMode])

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
        setUnderTheHood(true)
      }
      return next
    })
  }

  const handleSelectTurn = (turnId) => {
    setActivePage('ask')
    if (turnId === 'turn-direct') {
      /* Load a 2-turn thread so the Prompt Rail (§6.5) and Scrollbar Ticks (§5.6) can be inspected */
      setActiveTurnIds(['turn-direct', 'turn-dated'])
    } else {
      setActiveTurnIds([turnId])
    }
    if (underTheHood) {
      setExpandedLogs((prev) => ({ ...prev, [turnId]: true }))
    }
  }

  const handleSubmitQuestion = () => {
    if (!composerValue.trim()) return
    const q = composerValue.toLowerCase()
    let targetTurnId = 'turn-direct'
    if (q.includes('1993')) targetTurnId = 'turn-dated'
    else if (q.includes('calcul') || q.includes('contrat') || q.includes('ancienneté'))
      targetTurnId = 'turn-practical'
    else if (q.includes('circulaire') || q.includes('instruction'))
      targetTurnId = 'turn-circulaire'
    else if (q.includes('étrangère') || q.includes('france'))
      targetTurnId = 'turn-refusal'
    else if (q.includes('mon dossier')) targetTurnId = 'turn-clarify'

    setIsRunning(true)
    setExpandedLogs((prev) => ({ ...prev, [targetTurnId]: true }))
    setActiveTurnIds((prev) =>
      prev.includes(targetTurnId) ? prev : [...prev, targetTurnId]
    )
    setComposerValue('')

    setTimeout(() => {
      setIsRunning(false)
      if (!underTheHood) {
        setTimeout(() => {
          setExpandedLogs((prev) => ({ ...prev, [targetTurnId]: false }))
        }, 600)
      }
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
    if (window.innerWidth >= 1024 && window.innerWidth < 1280) {
      setSidebarCollapsed(true)
    }
  }

  const handleCloseTab = (tabId) => {
    const remaining = openTabs.filter((t) => t !== tabId)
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

  const engineState = simState.maintenance
    ? 'offline'
    : simState.retrievalOnly
      ? 'retrieval_only'
      : backendOnline
        ? 'healthy'
        : 'offline'

  const conversationTicks = activeTurns.map((t, idx) => ({
    id: `tick-${idx}`,
    label: t.title,
    percent: activeTurns.length === 1 ? 25 : 18 + idx * 45,
  }))

  return (
    <div className="min-h-screen h-screen w-full overflow-hidden flex flex-col bg-[var(--canvas)] text-[var(--text-1)]">
      {/* 2px top accent line when Under the hood is active (§8.6) */}
      {underTheHood && (
        <div className="h-[2px] w-full bg-[var(--accent)] shrink-0 z-50" />
      )}

      {/* Slim ambre network-lost bar under top bar when triggered (§10.4) */}
      {simState.networkLost && (
        <div className="bg-[var(--ambre-wash)] border-b border-[var(--ambre-border)] px-4 py-1 text-center text-[12.5px] text-[var(--ambre)] font-medium shrink-0">
          Connexion réseau interrompue — consultation locale depuis le cache du navigateur.
        </div>
      )}

      <div className="flex-1 flex min-h-0 overflow-hidden relative">
        {/* Left Sidebar (§6.1) */}
        <Sidebar
          collapsed={sidebarCollapsed}
          onToggleCollapse={() => setSidebarCollapsed((v) => !v)}
          activePage={activePage}
          onSelectPage={(page) => setActivePage(page)}
          onNewQuestion={handleNewQuestion}
          onOpenCommandPalette={() => setCommandPaletteOpen(true)}
          onOpenSettings={() => setSettingsOpen(true)}
          dossiers={dossiers}
          recents={recents}
          activeTurnId={activeTurnIds[0]}
          onSelectTurn={handleSelectTurn}
          onCreateDossier={() => {
            setDossiers((prev) => [
              ...prev,
              {
                id: `dossier-${Date.now()}`,
                name: `Nouveau dossier ‹${prev.length + 1}›`,
                questions: [],
              },
            ])
          }}
          onDeleteTurn={(id) => {
            setRecents((prev) => prev.filter((r) => r.id !== id))
            setActiveTurnIds((prev) => prev.filter((tid) => tid !== id))
          }}
          reviewPendingCount={(fakeAtelierData.revue?.items || []).length}
          theme={theme}
          onSetTheme={setTheme}
          engineState={engineState}
          corpusStats={fakeCorpus.corpus_stats}
        />

        {/* Center Main Region (TopBar + Canvas) */}
        <div className="flex-1 flex flex-col min-w-0 min-h-0">
          <TopBar
            sidebarCollapsed={sidebarCollapsed}
            onToggleSidebar={() => setSidebarCollapsed((v) => !v)}
            dossierTitle={
              activePage === 'ask'
                ? currentPrimaryTurn?.dossier || 'Récents'
                : 'Navigation'
            }
            questionTitle={
              activePage === 'ask'
                ? activeTurns.length > 0
                  ? currentPrimaryTurn?.title
                  : 'Nouvelle question'
                : activePage === 'bibliotheque'
                  ? 'Bibliothèque'
                  : activePage === 'graphe'
                    ? 'Graphe des textes'
                    : activePage === 'collecte'
                      ? 'Atelier › Collecte'
                      : activePage === 'revue'
                        ? 'Atelier › Revue'
                        : activePage === 'evaluation'
                          ? 'Atelier › Évaluation'
                          : 'Galerie du système de design'
            }
            onTitleChange={(newTitle) => {
              if (currentPrimaryTurn) {
                setTurnsMap((prev) => ({
                  ...prev,
                  [currentPrimaryTurn.id]: {
                    ...prev[currentPrimaryTurn.id],
                    title: newTitle,
                  },
                }))
              }
            }}
            underTheHood={underTheHood}
            onToggleUnderTheHood={() => setUnderTheHood((v) => !v)}
            soutenanceMode={soutenanceMode}
            paneOpen={paneOpen}
            onTogglePane={() => setPaneOpen((v) => !v)}
            onOpenSettings={() => setSettingsOpen(true)}
            simState={simState}
            onSimStateChange={(key, val) =>
              setSimState((prev) => ({ ...prev, [key]: val }))
            }
          />

          {/* Main Canvas Area */}
          <main className="flex-1 min-h-0 flex flex-col relative">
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
                  onTickClick={(t) => {
                    const idx = t.id.split('-')[1]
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
                    underTheHood={underTheHood}
                    onToggleUnderTheHood={() => setUnderTheHood((v) => !v)}
                    soutenanceMode={soutenanceMode}
                    retrievalOnly={simState.retrievalOnly}
                    maintenanceMode={simState.maintenance}
                    corpusEmptyMode={simState.corpusEmpty}
                    corpusStats={fakeCorpus.corpus_stats}
                    corpusTexts={fakeCorpus.texts}
                    demoQuestions={fakeTurnsData.demo_questions}
                    onSelectDemoTurn={handleSelectTurn}
                    onOpenPage={(p) => setActivePage(p)}
                    onEditUserPrompt={(txt) => setComposerValue(txt)}
                    renderTurn={(turn) => {
                      const isExpanded =
                        underTheHood || (expandedLogs[turn.id] ?? false)
                      return (
                        <div className="space-y-3">
                          <WorkLog
                            workLog={turn.work_log}
                            isRunning={isRunning}
                            underTheHood={underTheHood}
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
                            onOpenUnderHoodTab={() => handleOpenPaneTab('capot')}
                          />

                          {/* Outcome 1: Retrieval-only mode (E12, §10.3) */}
                          {simState.retrievalOnly ? (
                            <RetrievalOnlyTurn
                              articles={fakeCorpus.articles}
                              onOpenCitation={(artId) =>
                                handleOpenPaneTab('citation', { artId })
                              }
                              onRetry={() =>
                                setSimState((prev) => ({
                                  ...prev,
                                  retrievalOnly: false,
                                }))
                              }
                            />
                          ) : turn.outcome === 'clarifying' ? (
                            /* Outcome 2: Clarifying question (E17, §10.1) */
                            <ClarificationCard
                              clarification={turn.clarification}
                              onSubmitClarification={() =>
                                handleSelectTurn('turn-practical')
                              }
                            />
                          ) : turn.outcome === 'refusal' ? (
                            /* Outcome 3: Dignified Refusal (UC10, §10.2) */
                            <RefusalCard
                              refusal={turn.refusal}
                              onOpenCitation={(artId) =>
                                handleOpenPaneTab('citation', { artId })
                              }
                              onReformulate={() =>
                                setComposerValue(
                                  'Que prévoit ‹le texte› au sujet de ‹notion› ?'
                                )
                              }
                              onSpecifyDate={() => setRetainedDate('12 mars 1993')}
                            />
                          ) : (
                            /* Outcome 4: Verified Answer Sheet (§8.2) */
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
              />
            )}

            {activePage === 'collecte' && (
              <CollectePage
                collecteData={fakeAtelierData.collecte}
                onOpenRevue={() => setActivePage('revue')}
              />
            )}

            {activePage === 'revue' && (
              <RevuePage revueData={fakeAtelierData.revue} />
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

            {activePage === 'galerie' && (
              <GalleryPage
                theme={theme}
                onToggleTheme={() =>
                  setTheme((t) => (t === 'dark' ? 'light' : 'dark'))
                }
                greyscaleMode={greyscaleMode}
                onToggleGreyscale={() => setGreyscaleMode((v) => !v)}
              />
            )}
          </main>
        </div>

        {/* Right Workbench Split Pane (§6.4, §11) */}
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
        />
      </div>

      {/* Command Palette (Cmd/Ctrl+K, §6.6) */}
      <CommandPalette
        open={commandPaletteOpen}
        onClose={() => setCommandPaletteOpen(false)}
        questions={fakeTurnsData.demo_questions}
        articles={fakeCorpus.articles}
        texts={fakeCorpus.texts}
        onSelectTurn={handleSelectTurn}
        onOpenCitation={(artId) => handleOpenPaneTab('citation', { artId })}
        onSelectPage={(p) => setActivePage(p)}
        onToggleTheme={() => setTheme((t) => (t === 'dark' ? 'light' : 'dark'))}
        onToggleUnderTheHood={() => setUnderTheHood((v) => !v)}
      />

      {/* Settings Modal (§6.7, §17) */}
      <SettingsModal
        open={settingsOpen}
        onClose={() => setSettingsOpen(false)}
        theme={theme}
        onSetTheme={setTheme}
        density={density}
        onSetDensity={setDensity}
        underTheHood={underTheHood}
        onToggleUnderTheHood={() => setUnderTheHood((v) => !v)}
        soutenanceMode={soutenanceMode}
        onToggleSoutenanceMode={handleToggleSoutenance}
        onClearLocalHistory={() => {
          setActiveTurnIds([])
          setSettingsOpen(false)
        }}
        corpusStats={fakeCorpus.corpus_stats}
      />
    </div>
  )
}

export default Home
