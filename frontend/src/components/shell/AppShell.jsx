import { useState } from 'react'
import { Icon } from '../primitives/Icons'
import { RankDot, SignatureScrollPane } from '../primitives/Primitives'
import { UI_STRINGS } from '../../i18n/fr'

/* Helper to map question outcome to bespoke sidebar glyph (§6.1) */
function outcomeIconName(outcome) {
  switch (outcome) {
    case 'calculated':
      return 'calculator'
    case 'dated':
      return 'time-machine'
    case 'refusal':
      return 'refusal'
    case 'clarifying':
      return 'clarifying'
    case 'running':
      return 'section'
    default:
      return 'section'
  }
}

// @feature F6.1  Sidebar - 268px collapsible sidebar (56px icon rail) with Nouvelle question, Navigation, Atelier, Dossiers, and Health footer (§6.1)
// @tests   frontend/tests/AppShell.test.jsx
// @demo    npm run dev
export function Sidebar({
  collapsed,
  onToggleCollapse,
  activePage,
  onSelectPage,
  onNewQuestion,
  onOpenCommandPalette,
  onOpenSettings,
  dossiers = [],
  recents = [],
  activeTurnId,
  onSelectTurn,
  onCreateDossier,
  onDeleteTurn,
  reviewPendingCount = 5,
  theme,
  onSetTheme,
  engineState = 'healthy', // 'healthy' | 'retrieval_only' | 'offline'
  corpusStats,
}) {
  const [atelierOpen, setAtelierOpen] = useState(true)
  const [openDossiers, setOpenDossiers] = useState({
    'dossier-rupture': true,
    'dossier-normes': true,
  })
  const [showHealthPopover, setShowHealthPopover] = useState(false)
  const [menuTurnId, setMenuTurnId] = useState(null)

  const toggleDossier = (id) => {
    setOpenDossiers((prev) => ({ ...prev, [id]: !prev[id] }))
  }

  const statusDotColor =
    engineState === 'healthy'
      ? 'var(--accent)'
      : engineState === 'retrieval_only'
        ? 'var(--ambre)'
        : 'var(--rouille)'

  const statusLabel =
    engineState === 'healthy'
      ? 'Corpus à jour · API en ligne'
      : engineState === 'retrieval_only'
        ? 'Recherche seule (E12)'
        : 'Base ou API indisponible'

  return (
    <aside
      aria-label="Navigation principale"
      className={`shrink-0 h-screen bg-[var(--sidebar)] border-e border-[var(--hairline)] flex flex-col transition-all duration-200 select-none ${
        collapsed ? 'w-[56px]' : 'w-[268px]'
      }`}
    >
      {/* 1. Header: sidebar toggle icon, § mark, "Jurideazor" wordmark in serif (§6.1) */}
      <div className="h-12 px-3 flex items-center justify-between gap-2 shrink-0">
        <div className="flex items-center gap-2 min-w-0">
          <button
            type="button"
            onClick={onToggleCollapse}
            aria-label={collapsed ? 'Déployer la barre latérale' : 'Réduire la barre latérale'}
            title={collapsed ? 'Déployer la barre latérale' : 'Réduire la barre latérale'}
            className="w-8 h-8 rounded-[8px] hover:bg-[var(--hover-wash)] flex items-center justify-center text-[var(--text-2)] hover:text-[var(--text-1)] cursor-pointer shrink-0"
          >
            <Icon name="sidebar-toggle" size={18} />
          </button>

          {!collapsed && (
            <button
              type="button"
              onClick={onNewQuestion}
              className="flex items-center gap-2 min-w-0 cursor-pointer"
            >
              <Icon name="section" size={20} />
              <span className="font-serif-law text-[20px] font-medium tracking-tight text-[var(--text-1)] truncate">
                {UI_STRINGS.appName}
              </span>
            </button>
          )}
        </div>
      </div>

      {/* 2. Nouvelle question button (outlined, raised, 40px high, §6.1) */}
      <div className="px-2.5 pb-2 shrink-0">
        <button
          type="button"
          onClick={onNewQuestion}
          title="Nouvelle question (Ctrl+Shift+O)"
          className={`w-full h-10 rounded-[10px] bg-[var(--raised)] hover:bg-[var(--hover-wash)] border border-[var(--hairline)] flex items-center ${
            collapsed ? 'justify-center px-0' : 'justify-between px-3'
          } text-[13.5px] font-medium text-[var(--text-1)] transition-colors cursor-pointer group`}
        >
          <span className="flex items-center gap-2.5 truncate">
            <Icon name="new-question" size={17} />
            {!collapsed && <span>Nouvelle question</span>}
          </span>
          {!collapsed && (
            <kbd className="opacity-0 group-hover:opacity-100 transition-opacity text-[10.5px] font-mono-code text-[var(--text-3)] px-1.5 py-0.5 rounded bg-[var(--sunken)]">
              ⌃⇧O
            </kbd>
          )}
        </button>
      </div>

      {/* Scrollable Navigation + Dossiers */}
      <SignatureScrollPane showChevrons={!collapsed} className="px-2.5 py-1 space-y-4">
        {/* 3. Primary Navigation rows */}
        <nav className="space-y-0.5">
          {[
            {
              id: 'search',
              icon: 'search',
              label: 'Rechercher',
              shortcut: '⌘K',
              onClick: onOpenCommandPalette,
            },
            {
              id: 'bibliotheque',
              icon: 'library',
              label: 'Bibliothèque',
              onClick: () => onSelectPage('bibliotheque'),
            },
            {
              id: 'graphe',
              icon: 'graph',
              label: 'Graphe des textes',
              onClick: () => onSelectPage('graphe'),
            },
            {
              id: 'galerie',
              icon: 'seal-verified',
              label: 'Galerie de design',
              onClick: () => onSelectPage('galerie'),
            },
          ].map((nav) => {
            const active = activePage === nav.id
            return (
              <button
                key={nav.id}
                type="button"
                onClick={nav.onClick}
                title={collapsed ? nav.label : undefined}
                className={`w-full h-9 rounded-[8px] flex items-center ${
                  collapsed ? 'justify-center px-0' : 'justify-between px-2.5'
                } text-[13.5px] transition-colors cursor-pointer ${
                  active
                    ? 'bg-[var(--sunken)] text-[var(--text-1)] font-medium'
                    : 'text-[var(--text-2)] hover:bg-[var(--hover-wash)] hover:text-[var(--text-1)]'
                }`}
              >
                <span className="flex items-center gap-2.5 truncate">
                  <Icon name={nav.icon} size={17} filled={active} />
                  {!collapsed && <span className="truncate">{nav.label}</span>}
                </span>
                {!collapsed && nav.shortcut && (
                  <span className="text-[11px] font-mono-code text-[var(--text-3)]">
                    {nav.shortcut}
                  </span>
                )}
              </button>
            )
          })}

          {/* Collapsible Section: ATELIER (Collecte · Revue · Évaluation) */}
          <div className="pt-3">
            {!collapsed && (
              <button
                type="button"
                onClick={() => setAtelierOpen((v) => !v)}
                className="w-full px-2.5 py-1 flex items-center justify-between small-caps-label hover:text-[var(--text-1)] cursor-pointer"
              >
                <span>ATELIER</span>
                <Icon
                  name="chevron-down"
                  size={12}
                  className={`transition-transform ${atelierOpen ? '' : '-rotate-90'}`}
                />
              </button>
            )}

            {(atelierOpen || collapsed) && (
              <div className="mt-0.5 space-y-0.5">
                {[
                  { id: 'collecte', icon: 'collect', label: 'Collecte' },
                  {
                    id: 'revue',
                    icon: 'review',
                    label: 'Revue',
                    badge: reviewPendingCount,
                  },
                  { id: 'evaluation', icon: 'eval', label: 'Évaluation' },
                ].map((item) => {
                  const active = activePage === item.id
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => onSelectPage(item.id)}
                      title={collapsed ? item.label : undefined}
                      className={`w-full h-9 rounded-[8px] flex items-center ${
                        collapsed ? 'justify-center px-0' : 'justify-between px-2.5'
                      } text-[13.5px] transition-colors cursor-pointer ${
                        active
                          ? 'bg-[var(--sunken)] text-[var(--text-1)] font-medium'
                          : 'text-[var(--text-2)] hover:bg-[var(--hover-wash)] hover:text-[var(--text-1)]'
                      }`}
                    >
                      <span className="flex items-center gap-2.5 truncate">
                        <Icon name={item.icon} size={17} filled={active} />
                        {!collapsed && <span className="truncate">{item.label}</span>}
                      </span>
                      {!collapsed && item.badge > 0 && (
                        <span className="px-1.5 py-0.2 rounded-full bg-[var(--ambre-wash)] border border-[var(--ambre-border)] text-[var(--ambre)] text-[11px] font-mono-code tabular-nums">
                          {item.badge}
                        </span>
                      )}
                    </button>
                  )
                })}
              </div>
            )}
          </div>
        </nav>

        {/* 4. Récents & Dossiers (§6.1) */}
        {!collapsed && (
          <div className="space-y-3 pt-2 border-t border-[var(--hairline)]">
            {/* Récents group */}
            <div className="space-y-1">
              <div className="px-2.5 small-caps-label">RÉCENTS</div>
              {recents.map((q) => {
                const active = activePage === 'ask' && activeTurnId === q.id
                return (
                  <div
                    key={q.id}
                    className={`group relative flex items-center justify-between gap-1.5 h-8 px-2.5 rounded-[8px] text-[13px] transition-colors ${
                      active
                        ? 'bg-[var(--sunken)] text-[var(--text-1)] font-medium'
                        : 'text-[var(--text-2)] hover:bg-[var(--hover-wash)] hover:text-[var(--text-1)]'
                    }`}
                  >
                    <button
                      type="button"
                      onClick={() => onSelectTurn(q.id)}
                      className="flex items-center gap-2 min-w-0 flex-1 text-start cursor-pointer"
                    >
                      <Icon name={outcomeIconName(q.outcome)} size={14} />
                      <span className="truncate">{q.title}</span>
                    </button>
                    <span className="text-[11px] text-[var(--text-3)] tabular-nums shrink-0 group-hover:hidden">
                      {q.time}
                    </span>
                    <button
                      type="button"
                      onClick={() =>
                        setMenuTurnId(menuTurnId === q.id ? null : q.id)
                      }
                      aria-label="Actions de la question"
                      className="hidden group-hover:flex w-5 h-5 items-center justify-center rounded hover:bg-[var(--raised)] text-[var(--text-2)] cursor-pointer"
                    >
                      <Icon name="dots" size={13} />
                    </button>

                    {menuTurnId === q.id && (
                      <div
                        className="absolute end-2 top-full mt-1 z-40 w-36 rounded-[10px] bg-[var(--raised)] border border-[var(--hairline)] p-1 text-[12px]"
                        style={{ boxShadow: 'var(--float-shadow)' }}
                      >
                        <button
                          type="button"
                          onClick={() => {
                            setMenuTurnId(null)
                            onSelectTurn(q.id)
                          }}
                          className="w-full text-start px-2 py-1 rounded hover:bg-[var(--hover-wash)] cursor-pointer"
                        >
                          Ouvrir
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setMenuTurnId(null)
                            onDeleteTurn && onDeleteTurn(q.id)
                          }}
                          className="w-full text-start px-2 py-1 rounded hover:bg-[var(--rouille-wash)] text-[var(--rouille)] cursor-pointer"
                        >
                          Supprimer
                        </button>
                      </div>
                    )}
                  </div>
                )
              })}
            </div>

            {/* Dossiers section with filter and new-dossier icons */}
            <div className="space-y-1">
              <div className="px-2.5 flex items-center justify-between">
                <span className="small-caps-label">DOSSIERS</span>
                <button
                  type="button"
                  onClick={onCreateDossier}
                  title="Nouveau dossier"
                  className="text-[var(--text-3)] hover:text-[var(--text-1)] cursor-pointer"
                >
                  <Icon name="plus" size={13} />
                </button>
              </div>

              {dossiers.map((dos) => {
                const isOpen = openDossiers[dos.id] ?? true
                return (
                  <div key={dos.id} className="space-y-0.5">
                    <button
                      type="button"
                      onClick={() => toggleDossier(dos.id)}
                      className="w-full h-8 px-2.5 rounded-[8px] flex items-center justify-between gap-2 text-[13px] text-[var(--text-2)] hover:bg-[var(--hover-wash)] hover:text-[var(--text-1)] cursor-pointer"
                    >
                      <span className="flex items-center gap-2 truncate">
                        <Icon name="dossier" size={15} filled={isOpen} />
                        <span className="truncate font-medium">{dos.name}</span>
                      </span>
                      <Icon
                        name="chevron-right"
                        size={12}
                        className={`transition-transform ${isOpen ? 'rotate-90' : ''}`}
                      />
                    </button>

                    {isOpen && (
                      <div className="ps-3 ms-2.5 border-s border-[var(--hairline)] space-y-0.5">
                        {(dos.questions || []).map((q) => {
                          const active = activePage === 'ask' && activeTurnId === q.id
                          return (
                            <button
                              key={q.id}
                              type="button"
                              onClick={() => onSelectTurn(q.id)}
                              className={`w-full h-8 px-2 rounded-[7px] flex items-center justify-between gap-1.5 text-[12.5px] text-start transition-colors cursor-pointer ${
                                active
                                  ? 'bg-[var(--sunken)] text-[var(--text-1)] font-medium'
                                  : 'text-[var(--text-2)] hover:bg-[var(--hover-wash)] hover:text-[var(--text-1)]'
                              }`}
                            >
                              <span className="flex items-center gap-2 min-w-0 truncate">
                                <Icon name={outcomeIconName(q.outcome)} size={13} />
                                <span className="truncate">{q.title}</span>
                              </span>
                              <span className="text-[11px] text-[var(--text-3)] tabular-nums shrink-0">
                                {q.time}
                              </span>
                            </button>
                          )
                        })}
                      </div>
                    )}
                  </div>
                )
              })}
            </div>
          </div>
        )}
      </SignatureScrollPane>

      {/* 5. Footer: Réglages + segmented Sun/Moon + Status pill with popover (§6.1) */}
      <div className="p-2.5 border-t border-[var(--hairline)] space-y-1.5 shrink-0 relative">
        <div className="flex items-center justify-between gap-1">
          <button
            type="button"
            onClick={onOpenSettings}
            title="Réglages"
            className={`h-8 rounded-[8px] hover:bg-[var(--hover-wash)] flex items-center gap-2 text-[13px] text-[var(--text-2)] hover:text-[var(--text-1)] cursor-pointer ${
              collapsed ? 'w-full justify-center px-0' : 'px-2.5 flex-1'
            }`}
          >
            <Icon name="settings" size={16} />
            {!collapsed && <span>Réglages</span>}
          </button>

          {/* Segmented sun/moon quick control (R3 style, §6.3) */}
          {!collapsed && (
            <div className="inline-flex rounded-[7px] p-0.5 bg-[var(--sunken)] border border-[var(--hairline)]">
              <button
                type="button"
                onClick={() => onSetTheme('light')}
                aria-label="Thème clair"
                className={`w-6 h-6 rounded-[5px] flex items-center justify-center cursor-pointer ${
                  theme === 'light'
                    ? 'bg-[var(--raised)] text-[var(--text-1)] shadow-2xs'
                    : 'text-[var(--text-3)]'
                }`}
              >
                <Icon name="sun" size={13} />
              </button>
              <button
                type="button"
                onClick={() => onSetTheme('dark')}
                aria-label="Thème sombre"
                className={`w-6 h-6 rounded-[5px] flex items-center justify-center cursor-pointer ${
                  theme === 'dark'
                    ? 'bg-[var(--raised)] text-[var(--text-1)] shadow-2xs'
                    : 'text-[var(--text-3)]'
                }`}
              >
                <Icon name="moon" size={13} />
              </button>
            </div>
          )}
        </div>

        {/* Status pill: dot + "Corpus à jour · API en ligne" */}
        <button
          type="button"
          onClick={() => setShowHealthPopover((v) => !v)}
          className={`w-full h-8 rounded-[8px] bg-[var(--sunken)] hover:bg-[var(--hover-wash)] border border-[var(--hairline)] flex items-center ${
            collapsed ? 'justify-center px-0' : 'px-2.5 gap-2'
          } text-[12px] text-[var(--text-2)] cursor-pointer`}
          title={statusLabel}
        >
          <span
            className="w-2 h-2 rounded-full shrink-0"
            style={{ backgroundColor: statusDotColor }}
          />
          {!collapsed && <span className="truncate">{statusLabel}</span>}
        </button>

        {/* Health popover */}
        {showHealthPopover && (
          <div
            className="absolute bottom-full start-2 mb-2 z-50 w-64 rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-3 text-[12.5px] space-y-2"
            style={{ boxShadow: 'var(--float-shadow)' }}
          >
            <div className="flex items-center justify-between">
              <span className="small-caps-label">ÉTAT DU SYSTÈME (/API/HEALTH)</span>
              <button
                type="button"
                onClick={() => setShowHealthPopover(false)}
                className="text-[var(--text-3)] hover:text-[var(--text-1)] cursor-pointer"
              >
                ×
              </button>
            </div>
            <div className="space-y-1 text-[var(--text-2)] tabular-nums">
              <div className="flex justify-between">
                <span>Statut API :</span>
                <span className="font-medium text-[var(--accent)]">En ligne (v0.1.0)</span>
              </div>
              <div className="flex justify-between">
                <span>Textes indexés :</span>
                <span className="font-medium text-[var(--text-1)]">
                  {corpusStats?.texts_count || '‹n›'}
                </span>
              </div>
              <div className="flex justify-between">
                <span>Versions suivies :</span>
                <span className="font-medium text-[var(--text-1)]">
                  {corpusStats?.versions_count || '‹n›'}
                </span>
              </div>
              <div className="flex justify-between">
                <span>Appels au modèle :</span>
                <span className="font-mono-code text-[var(--text-1)]">
                  {corpusStats?.model_calls_session ?? 4} (cache actif)
                </span>
              </div>
            </div>
          </div>
        )}
      </div>
    </aside>
  )
}

// @feature F6.1  TopBar - 48px top bar with editable breadcrumb, "Enregistré sur ce navigateur", Export dropdown, Sous le capot pill, and pane toggle (§6.3)
// @tests   frontend/tests/AppShell.test.jsx
// @demo    npm run dev
export function TopBar({
  sidebarCollapsed,
  onToggleSidebar,
  dossierTitle,
  questionTitle,
  onTitleChange,
  underTheHood,
  onToggleUnderTheHood,
  soutenanceMode,
  paneOpen,
  onTogglePane,
  onOpenSettings,
  onSimStateChange,
  simState,
}) {
  const [editingTitle, setEditingTitle] = useState(false)
  const [draftTitle, setDraftTitle] = useState(questionTitle)
  const [showExportMenu, setShowExportMenu] = useState(false)
  const [showMoreMenu, setShowMoreMenu] = useState(false)
  const [exportNotice, setExportNotice] = useState('')

  const handleExport = (kind) => {
    setShowExportMenu(false)
    setExportNotice(`Exporté (${kind})`)
    setTimeout(() => setExportNotice(''), 1800)
  }

  return (
    <header className="h-12 px-4 border-b border-[var(--hairline)] bg-[var(--canvas)] flex items-center justify-between gap-3 shrink-0 z-20">
      {/* Start: sidebar toggle (when collapsed) + breadcrumb "Dossier / Titre de la question" */}
      <div className="flex items-center gap-2 min-w-0">
        {sidebarCollapsed && (
          <button
            type="button"
            onClick={onToggleSidebar}
            aria-label="Afficher la barre latérale"
            className="w-8 h-8 rounded-[8px] hover:bg-[var(--hover-wash)] flex items-center justify-center text-[var(--text-2)] cursor-pointer shrink-0"
          >
            <Icon name="sidebar-toggle" size={17} />
          </button>
        )}

        <div className="flex items-center gap-1.5 text-[13.5px] min-w-0">
          <span className="text-[var(--text-3)] truncate hidden sm:inline">
            {dossierTitle || 'Récents'}
          </span>
          <span className="text-[var(--text-3)] hidden sm:inline">/</span>

          {editingTitle ? (
            <input
              type="text"
              value={draftTitle}
              onChange={(e) => setDraftTitle(e.target.value)}
              onBlur={() => {
                setEditingTitle(false)
                if (draftTitle.trim() && onTitleChange) onTitleChange(draftTitle.trim())
              }}
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  setEditingTitle(false)
                  if (draftTitle.trim() && onTitleChange) onTitleChange(draftTitle.trim())
                }
              }}
              autoFocus
              className="h-7 px-2 rounded bg-[var(--raised)] border border-[var(--hairline)] text-[13.5px] text-[var(--text-1)]"
            />
          ) : (
            <button
              type="button"
              onClick={() => {
                setDraftTitle(questionTitle)
                setEditingTitle(true)
              }}
              title="Cliquer pour renommer la question"
              className="font-medium text-[var(--text-1)] hover:underline truncate max-w-[260px] sm:max-w-[380px] cursor-pointer"
            >
              {questionTitle || 'Nouvelle question'}
            </button>
          )}
        </div>

        {/* Quiet Soutenance badge when Defence Mode is active (§17) */}
        {soutenanceMode && (
          <span className="px-2 py-0.5 rounded-full bg-[var(--accent-wash)] border border-[var(--accent-border)] text-[11px] font-semibold uppercase tracking-wider text-[var(--accent)]">
            Soutenance
          </span>
        )}
      </div>

      {/* End: Enregistré sur ce navigateur · Export dropdown · Sous le capot pill · Pane toggle · "…" menu (§6.3) */}
      <div className="flex items-center gap-2 shrink-0">
        {exportNotice && (
          <span className="text-[12px] text-[var(--accent)] font-medium">{exportNotice}</span>
        )}

        {/* Save status: Enregistré sur ce navigateur */}
        <span className="hidden md:inline-flex items-center gap-1.5 text-[12px] text-[var(--text-3)]">
          <Icon name="seal-verified" size={13} filled={false} />
          <span>{UI_STRINGS.savedToBrowser}</span>
        </span>

        {/* Export dropdown (R3 style) */}
        <div className="relative">
          <button
            type="button"
            onClick={() => {
              setShowExportMenu((v) => !v)
              setShowMoreMenu(false)
            }}
            className="h-8 px-2.5 rounded-[8px] hover:bg-[var(--hover-wash)] border border-transparent hover:border-[var(--hairline)] inline-flex items-center gap-1.5 text-[12.5px] text-[var(--text-2)] hover:text-[var(--text-1)] cursor-pointer"
          >
            <Icon name="export" size={14} />
            <span className="hidden sm:inline">Exporter</span>
            <Icon name="chevron-down" size={11} />
          </button>

          {showExportMenu && (
            <div
              className="absolute end-0 top-full mt-1.5 z-50 w-56 rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-1.5 text-[13px]"
              style={{ boxShadow: 'var(--float-shadow)' }}
            >
              {[
                'PDF avec citations',
                'Markdown',
                'Copier avec notes de bas de page',
              ].map((opt) => (
                <button
                  key={opt}
                  type="button"
                  onClick={() => handleExport(opt)}
                  className="w-full text-start px-2.5 py-1.5 rounded-[8px] text-[var(--text-1)] hover:bg-[var(--hover-wash)] cursor-pointer"
                >
                  {opt}
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Sous le capot toggle (becomes filled pill when on, §6.3 & §8.6) */}
        <button
          type="button"
          onClick={onToggleUnderTheHood}
          className={`h-8 px-3 rounded-full inline-flex items-center gap-1.5 text-[12.5px] border transition-colors cursor-pointer ${
            underTheHood
              ? 'bg-[var(--accent)] text-[#FAF9F6] border-[var(--accent)] font-medium'
              : 'bg-transparent text-[var(--text-2)] border-[var(--hairline)] hover:text-[var(--text-1)] hover:bg-[var(--hover-wash)]'
          }`}
        >
          <Icon name="under-hood" size={14} filled={underTheHood} />
          <span className="hidden sm:inline">{UI_STRINGS.underTheHood}</span>
        </button>

        {/* Workbench Pane toggle icon */}
        <button
          type="button"
          onClick={onTogglePane}
          aria-label="Basculer le panneau de preuve (droite)"
          title="Ouvrir / fermer le panneau de travail"
          className={`w-8 h-8 rounded-[8px] flex items-center justify-center border transition-colors cursor-pointer ${
            paneOpen
              ? 'bg-[var(--sunken)] text-[var(--text-1)] border-[var(--hairline)]'
              : 'text-[var(--text-2)] border-transparent hover:bg-[var(--hover-wash)]'
          }`}
        >
          <Icon name="pane-toggle" size={17} />
        </button>

        {/* "…" menu (includes honest system state simulators for demo/testing) */}
        <div className="relative">
          <button
            type="button"
            onClick={() => {
              setShowMoreMenu((v) => !v)
              setShowExportMenu(false)
            }}
            aria-label="Menu d'options et états système"
            className="w-8 h-8 rounded-[8px] hover:bg-[var(--hover-wash)] flex items-center justify-center text-[var(--text-2)] cursor-pointer"
          >
            <Icon name="dots" size={16} />
          </button>

          {showMoreMenu && (
            <div
              className="absolute end-0 top-full mt-1.5 z-50 w-64 rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-1.5 text-[12.5px] space-y-1"
              style={{ boxShadow: 'var(--float-shadow)' }}
            >
              <div className="px-2.5 py-1 small-caps-label">SIMULATEUR D&apos;ÉTATS HONNÊTES (§10)</div>
              {[
                { key: 'retrievalOnly', label: 'Mode Recherche seule (E12)' },
                { key: 'networkLost', label: 'Bannière réseau perdu (§10.4)' },
                { key: 'maintenance', label: 'État Maintenance SQLite (E24)' },
                { key: 'corpusEmpty', label: 'État Corpus vide (§10.4)' },
              ].map((st) => (
                <button
                  key={st.key}
                  type="button"
                  onClick={() => {
                    onSimStateChange(st.key, !simState?.[st.key])
                  }}
                  className="w-full flex items-center justify-between px-2.5 py-1.5 rounded-[8px] hover:bg-[var(--hover-wash)] text-[var(--text-1)] cursor-pointer"
                >
                  <span>{st.label}</span>
                  <span className="font-mono-code text-[11px] text-[var(--accent)]">
                    {simState?.[st.key] ? 'ACTIF' : 'off'}
                  </span>
                </button>
              ))}
              <div className="border-t border-[var(--hairline)] pt-1">
                <button
                  type="button"
                  onClick={() => {
                    setShowMoreMenu(false)
                    onOpenSettings()
                  }}
                  className="w-full text-start px-2.5 py-1.5 rounded-[8px] hover:bg-[var(--hover-wash)] text-[var(--text-1)] cursor-pointer"
                >
                  Ouvrir les Réglages…
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </header>
  )
}

// @feature F6.1  PromptRail - outcome-aware vertical dot guide with floating hover index card and Alt+Up/Down navigation (§6.5)
// @tests   frontend/tests/AppShell.test.jsx
// @demo    npm run dev
export function PromptRail({ turns = [], activeTurnIdx = 0, onJumpToTurn }) {
  const [hoveredRail, setHoveredRail] = useState(false)

  /* Hidden when there is only 0 or 1 prompt, and on narrow widths (§6.5) */
  if (turns.length <= 1) return null

  return (
    <div
      className="hidden xl:flex fixed start-[280px] top-1/2 -translate-y-1/2 z-30 items-center"
      onMouseEnter={() => setHoveredRail(true)}
      onMouseLeave={() => setHoveredRail(false)}
    >
      {/* Dot column */}
      <div className="flex flex-col items-center gap-2.5 py-2 px-1.5 rounded-full">
        {turns.map((t, idx) => {
          const isCurrent = idx === activeTurnIdx
          const isRefusal = t.outcome === 'refusal'
          const isClarifying = t.outcome === 'clarifying'
          return (
            <button
              key={`${t.id}-${idx}`}
              type="button"
              onClick={() => onJumpToTurn(idx)}
              aria-label={`Aller à la question ${idx + 1} : ${t.title}`}
              className={`rounded-full transition-all cursor-pointer ${
                isCurrent
                  ? 'w-2 h-2 bg-[var(--accent)] ring-2 ring-[var(--accent-wash)]'
                  : isRefusal
                    ? 'w-2 h-2 border border-[var(--text-3)] bg-transparent'
                    : isClarifying
                      ? 'w-2 h-2 border border-dashed border-[var(--text-3)] bg-transparent'
                      : 'w-1.5 h-1.5 bg-[var(--text-3)] opacity-50 hover:opacity-100'
              }`}
            />
          )
        })}
      </div>

      {/* Floating index card on hover (§6.5) */}
      {hoveredRail && (
        <div
          className="ms-2 w-64 rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-2 space-y-1"
          style={{ boxShadow: 'var(--float-shadow)' }}
        >
          <div className="px-2 py-0.5 small-caps-label">QUESTIONS DE LA SESSION (ALT+↑/↓)</div>
          {turns.map((t, idx) => (
            <button
              key={`${t.id}-${idx}`}
              type="button"
              onClick={() => onJumpToTurn(idx)}
              className={`w-full flex items-center gap-2 px-2 py-1.5 rounded-[8px] text-[12.5px] text-start cursor-pointer ${
                idx === activeTurnIdx
                  ? 'bg-[var(--sunken)] text-[var(--text-1)] font-medium'
                  : 'text-[var(--text-2)] hover:bg-[var(--hover-wash)]'
              }`}
            >
              <Icon name={outcomeIconName(t.outcome)} size={13} />
              <span className="truncate">{t.user_prompt}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  )
}

// @feature F6.1  CommandPalette - Cmd/Ctrl+K modal with exact article matching, Questions, Textes, and Actions (§6.6)
// @tests   frontend/tests/AppShell.test.jsx
// @demo    npm run dev
export function CommandPalette({
  open,
  onClose,
  questions = [],
  articles = [],
  texts = [],
  onSelectTurn,
  onOpenCitation,
  onSelectPage,
  onToggleTheme,
  onToggleUnderTheHood,
}) {
  const [query, setQuery] = useState('')
  if (!open) return null

  const q = query.trim().toLowerCase()

  const matchedArticles = articles.filter(
    (a) =>
      !q ||
      a.number.toLowerCase().includes(q) ||
      a.title.toLowerCase().includes(q) ||
      a.text_short.toLowerCase().includes(q) ||
      `art ${a.number}`.toLowerCase().includes(q)
  )

  const matchedTexts = texts.filter(
    (t) =>
      !q ||
      t.title.toLowerCase().includes(q) ||
      t.short_title.toLowerCase().includes(q)
  )

  return (
    <div
      className="fixed inset-0 z-50 bg-black/35 flex items-start justify-center pt-20 px-4"
      onClick={onClose}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Palette de recherche et d'actions"
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-[560px] rounded-[16px] bg-[var(--raised)] border border-[var(--hairline)] overflow-hidden"
        style={{ boxShadow: 'var(--float-shadow)' }}
      >
        <div className="p-3.5 border-b border-[var(--hairline)] flex items-center gap-2.5">
          <Icon name="search" size={18} className="text-[var(--text-3)]" />
          <input
            type="text"
            autoFocus
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Rechercher une question, un article (ex. art ‹n› 90-11), un texte ou une action…"
            className="w-full bg-transparent border-0 outline-none focus:outline-none text-[14.5px] text-[var(--text-1)]"
          />
          <button
            type="button"
            onClick={onClose}
            className="text-[11.5px] font-mono-code text-[var(--text-3)] px-1.5 py-0.5 rounded bg-[var(--sunken)] cursor-pointer"
          >
            Échap
          </button>
        </div>

        <div className="max-h-96 juri-scroll overflow-y-auto p-2 space-y-3 text-[13px]">
          {/* Articles */}
          <div>
            <div className="px-2.5 py-1 small-caps-label">ARTICLES DU CORPUS</div>
            {matchedArticles.map((art) => (
              <button
                key={art.id}
                type="button"
                onClick={() => {
                  onOpenCitation(art.id)
                  onClose()
                }}
                className="w-full flex items-center justify-between px-2.5 py-1.5 rounded-[8px] hover:bg-[var(--hover-wash)] text-start cursor-pointer"
              >
                <span className="flex items-center gap-2">
                  <RankDot rank={art.rank} />
                  <span className="font-medium text-[var(--text-1)]">
                    {art.text_short} · art. {art.number}
                  </span>
                  <span className="text-[var(--text-2)] truncate max-w-[240px]">
                    — {art.title}
                  </span>
                </span>
                <span className="text-[11px] text-[var(--text-3)]">
                  {(art.versions || []).length} version(s)
                </span>
              </button>
            ))}
          </div>

          {/* Textes */}
          <div>
            <div className="px-2.5 py-1 small-caps-label">TEXTES OFFICIELS</div>
            {matchedTexts.slice(0, 4).map((txt) => (
              <button
                key={txt.id}
                type="button"
                onClick={() => {
                  onSelectPage('bibliotheque')
                  onClose()
                }}
                className="w-full flex items-center justify-between px-2.5 py-1.5 rounded-[8px] hover:bg-[var(--hover-wash)] text-start cursor-pointer"
              >
                <span className="flex items-center gap-2 truncate">
                  <RankDot rank={txt.rank} />
                  <span className="text-[var(--text-1)] truncate">{txt.title}</span>
                </span>
                <span className="text-[11px] text-[var(--text-3)]">{txt.rank_label}</span>
              </button>
            ))}
          </div>

          {/* Questions */}
          <div>
            <div className="px-2.5 py-1 small-caps-label">QUESTIONS DE DÉMONSTRATION</div>
            {questions.map((dq) => (
              <button
                key={dq.id}
                type="button"
                onClick={() => {
                  onSelectTurn(dq.turn_id)
                  onClose()
                }}
                className="w-full flex items-center justify-between px-2.5 py-1.5 rounded-[8px] hover:bg-[var(--hover-wash)] text-start cursor-pointer"
              >
                <span className="text-[var(--text-1)]">{dq.label}</span>
                <span className="text-[11px] text-[var(--accent)]">Ouvrir →</span>
              </button>
            ))}
          </div>

          {/* Actions */}
          <div>
            <div className="px-2.5 py-1 small-caps-label">ACTIONS</div>
            {[
              { label: 'Basculer le thème (Clair / Sombre)', action: onToggleTheme },
              { label: 'Activer / désactiver Sous le capot', action: onToggleUnderTheHood },
              {
                label: "Lancer l'évaluation scientifique",
                action: () => onSelectPage('evaluation'),
              },
              {
                label: 'Ouvrir le Graphe des textes',
                action: () => onSelectPage('graphe'),
              },
            ].map((act) => (
              <button
                key={act.label}
                type="button"
                onClick={() => {
                  act.action()
                  onClose()
                }}
                className="w-full flex items-center justify-between px-2.5 py-1.5 rounded-[8px] hover:bg-[var(--hover-wash)] text-start cursor-pointer"
              >
                <span className="text-[var(--text-1)]">{act.label}</span>
                <span className="text-[11px] font-mono-code text-[var(--text-3)]">Action</span>
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}

// @feature F6.1  SettingsModal - 640px Réglages modal with Apparence, Langue, Dates, Sous le capot, Mode soutenance (§17), Confidentialité, and Moteur (§6.7)
// @tests   frontend/tests/AppShell.test.jsx
// @demo    npm run dev
export function SettingsModal({
  open,
  onClose,
  theme,
  onSetTheme,
  density,
  onSetDensity,
  underTheHood,
  onToggleUnderTheHood,
  soutenanceMode,
  onToggleSoutenanceMode,
  onClearLocalHistory,
  corpusStats,
}) {
  if (!open) return null

  return (
    <div
      className="fixed inset-0 z-50 bg-black/35 flex items-center justify-center p-4"
      onClick={onClose}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Réglages de Jurideazor"
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-[640px] max-h-[88vh] rounded-[16px] bg-[var(--raised)] border border-[var(--hairline)] flex flex-col overflow-hidden"
        style={{ boxShadow: 'var(--float-shadow)' }}
      >
        <div className="px-6 py-4 border-b border-[var(--hairline)] flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Icon name="settings" size={18} />
            <h2 className="font-serif-law text-[22px] text-[var(--text-1)]">Réglages</h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Fermer les réglages"
            className="w-8 h-8 rounded-[8px] hover:bg-[var(--hover-wash)] flex items-center justify-center text-[var(--text-2)] cursor-pointer"
          >
            <Icon name="close" size={16} />
          </button>
        </div>

        <div className="p-6 juri-scroll overflow-y-auto space-y-6 text-[13.5px]">
          {/* 1. Apparence */}
          <section className="space-y-3">
            <div className="small-caps-label">APPARENCE</div>
            <div className="flex items-center justify-between">
              <span className="text-[var(--text-1)]">Thème de couleur</span>
              <div className="inline-flex rounded-[8px] p-0.5 bg-[var(--sunken)] border border-[var(--hairline)]">
                {[
                  { id: 'light', label: 'Clair' },
                  { id: 'dark', label: 'Sombre' },
                ].map((t) => (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => onSetTheme(t.id)}
                    className={`px-3 py-1 rounded-[6px] text-[12.5px] cursor-pointer ${
                      theme === t.id
                        ? 'bg-[var(--raised)] text-[var(--text-1)] font-medium border border-[var(--hairline)]'
                        : 'text-[var(--text-2)]'
                    }`}
                  >
                    {t.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="flex items-center justify-between">
              <span className="text-[var(--text-1)]">Densité d&apos;affichage</span>
              <div className="inline-flex rounded-[8px] p-0.5 bg-[var(--sunken)] border border-[var(--hairline)]">
                {[
                  { id: 'confortable', label: 'Confortable' },
                  { id: 'compact', label: 'Compacte' },
                ].map((d) => (
                  <button
                    key={d.id}
                    type="button"
                    onClick={() => onSetDensity(d.id)}
                    className={`px-3 py-1 rounded-[6px] text-[12.5px] cursor-pointer ${
                      density === d.id
                        ? 'bg-[var(--raised)] text-[var(--text-1)] font-medium border border-[var(--hairline)]'
                        : 'text-[var(--text-2)]'
                    }`}
                  >
                    {d.label}
                  </button>
                ))}
              </div>
            </div>
          </section>

          {/* 2. Mode soutenance (§17) */}
          <section className="pt-4 border-t border-[var(--hairline)] space-y-2">
            <div className="flex items-center justify-between">
              <div>
                <div className="font-semibold text-[var(--text-1)]">
                  Mode soutenance (§17)
                </div>
                <div className="text-[12.5px] text-[var(--text-2)]">
                  Augmente l&apos;échelle typographique d&apos;un cran, réduit la barre latérale, active Sous le capot et affiche les étiquettes de code <code className="font-mono-code">F4.3</code> copiables.
                </div>
              </div>
              <button
                type="button"
                onClick={onToggleSoutenanceMode}
                className={`px-3.5 py-1.5 rounded-full text-[12.5px] font-medium border cursor-pointer ${
                  soutenanceMode
                    ? 'bg-[var(--accent)] text-[#FAF9F6] border-[var(--accent)]'
                    : 'bg-[var(--sunken)] text-[var(--text-2)] border-[var(--hairline)]'
                }`}
              >
                {soutenanceMode ? 'Activé' : 'Désactivé'}
              </button>
            </div>
          </section>

          {/* 3. Sous le capot par défaut */}
          <section className="pt-4 border-t border-[var(--hairline)] flex items-center justify-between">
            <div>
              <div className="font-medium text-[var(--text-1)]">
                Mode Sous le capot (transparence du pipeline)
              </div>
              <div className="text-[12.5px] text-[var(--text-2)]">
                Déploie automatiquement les étapes Q0–Q8 avec distinction Modèle / Code.
              </div>
            </div>
            <button
              type="button"
              onClick={onToggleUnderTheHood}
              className={`px-3.5 py-1.5 rounded-full text-[12.5px] font-medium border cursor-pointer ${
                underTheHood
                  ? 'bg-[var(--accent)] text-[#FAF9F6] border-[var(--accent)]'
                  : 'bg-[var(--sunken)] text-[var(--text-2)] border-[var(--hairline)]'
              }`}
            >
              {underTheHood ? 'Activé' : 'Désactivé'}
            </button>
          </section>

          {/* 4. Langue & Dates */}
          <section className="pt-4 border-t border-[var(--hairline)] space-y-3">
            <div className="small-caps-label">LANGUE ET DATES</div>
            <div className="flex items-center justify-between">
              <span>Langue de l&apos;interface et des questions</span>
              <div className="inline-flex items-center gap-1.5">
                <span className="px-2.5 py-1 rounded bg-[var(--sunken)] border border-[var(--hairline)] font-medium">
                  Français
                </span>
                <span className="px-2.5 py-1 rounded bg-[var(--sunken)] text-[var(--text-3)] opacity-60">
                  العربية (bientôt)
                </span>
              </div>
            </div>
          </section>

          {/* 5. Confidentialité */}
          <section className="pt-4 border-t border-[var(--hairline)] space-y-2">
            <div className="small-caps-label">CONFIDENTIALITÉ</div>
            <p className="text-[12.5px] text-[var(--text-2)]">
              L&apos;historique des dossiers et des questions est enregistré exclusivement sur ce navigateur (<code className="font-mono-code">localStorage</code>). Il n&apos;existe aucun compte utilisateur.
            </p>
            <button
              type="button"
              onClick={onClearLocalHistory}
              className="h-8 px-3 rounded-[8px] bg-[var(--rouille-wash)] border border-[var(--rouille-border)] text-[12.5px] text-[var(--rouille)] font-medium cursor-pointer"
            >
              Effacer l&apos;historique local de ce navigateur
            </button>
          </section>

          {/* 6. Moteur (read-only; model is imposed by the course) */}
          <section className="pt-4 border-t border-[var(--hairline)] space-y-2">
            <div className="small-caps-label">MOTEUR (LECTURE SEULE — IMPOSÉ PAR LE COURS)</div>
            <div className="p-3 rounded-[10px] bg-[var(--sunken)] border border-[var(--hairline)] grid grid-cols-2 gap-2 text-[12.5px]">
              <div>
                <span className="text-[var(--text-3)]">Adresse API : </span>
                <span className="font-mono-code">/api (FastAPI)</span>
              </div>
              <div>
                <span className="text-[var(--text-3)]">Passerelle : </span>
                <span className="font-mono-code">LLMGateway (X1)</span>
              </div>
              <div>
                <span className="text-[var(--text-3)]">Appels session : </span>
                <span className="font-mono-code">{corpusStats?.model_calls_session ?? 4}</span>
              </div>
              <div>
                <span className="text-[var(--text-3)]">Sélecteur de modèle : </span>
                <span className="text-[var(--text-2)]">Aucun (modèle imposé)</span>
              </div>
            </div>
          </section>
        </div>
      </div>
    </div>
  )
}
