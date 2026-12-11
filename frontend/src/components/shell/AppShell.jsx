import { useState, useRef, useEffect } from 'react'
import { Icon } from '../primitives/Icons'
import { RankDot } from '../primitives/Primitives'
import { useLocale } from '../../i18n'
import { useDismissableLayer } from '../../common/useDismissableLayer'
import { formatRefKeyLabel, searchArticles } from '../../api/client'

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
    default:
      return 'citation'
  }
}

// @feature F6.1  Sidebar - 260px collapsible sidebar (56px icon rail, mobile drawer) with Explore, Workshop (collapsed by default), Recent (8 items), and single-row Settings footer (Sec. 4.1)
// @tests   frontend/tests/AppShell.test.jsx
// @demo    npm run dev
export function Sidebar({
  collapsed,
  mobileOpen = false,
  onCloseMobile,
  onToggleCollapse,
  activePage,
  onSelectPage,
  onNewQuestion,
  onOpenCommandPalette,
  recents = [],
  activeTurnId,
  onSelectTurn,
  onRenameTurn,
  onDeleteTurn,
  reviewPendingCount = 0,
  palette = 'neutral',
  onSetPalette,
  themeMode = 'system',
  onSetThemeMode,
  developerMode = false,
  onToggleDeveloperMode,
  onClearLocalHistory,
  routeKey,
}) {
  const { locale, setLocale, t, pick, formatText } = useLocale()
  /* Workshop group collapsed by default per Sec. 4.1 */
  const [workshopOpen, setWorkshopOpen] = useState(false)
  const [menuTurnId, setMenuTurnId] = useState(null)
  const [renamingId, setRenamingId] = useState(null)
  const [renameDraft, setRenameDraft] = useState('')
  const [settingsOpen, setSettingsOpen] = useState(false)

  const activeMenuPopRef = useRef(null)
  const activeMenuBtnRef = useRef(null)
  const settingsBtnRef = useRef(null)
  const settingsPopRef = useRef(null)
  const mobileDrawerRef = useRef(null)

  useDismissableLayer({
    open: Boolean(menuTurnId),
    onDismiss: () => setMenuTurnId(null),
    layerRef: activeMenuPopRef,
    triggerRef: activeMenuBtnRef,
    routeKey,
  })

  useDismissableLayer({
    open: settingsOpen,
    onDismiss: () => setSettingsOpen(false),
    layerRef: settingsPopRef,
    triggerRef: settingsBtnRef,
    routeKey,
  })

  useDismissableLayer({
    open: mobileOpen,
    onDismiss: () => onCloseMobile?.(),
    layerRef: mobileDrawerRef,
    routeKey,
  })

  const visibleRecents = recents.slice(0, 8)

  const handleNavPage = (pageId) => {
    onSelectPage(pageId)
    onCloseMobile?.()
  }

  const handleSelectRecent = (q) => {
    onSelectTurn(q.turn_ref || q.id, q.id)
    onCloseMobile?.()
  }

  const sidebarContent = (isCollapsedView) => (
    <aside
      aria-label={t('nav.mainAria')}
      className={`shrink-0 h-screen bg-[var(--sidebar)] border-e border-[var(--hairline)] flex flex-col transition-[width] duration-180 select-none ${
        isCollapsedView ? 'w-[56px]' : 'w-[260px]'
      }`}
    >
      {/* 1. Fixed Header: brand mark + "Jurideazor" + collapse button (Sec. 4.1) */}
      <div className="h-12 px-3 flex items-center justify-between gap-2 shrink-0">
        {!isCollapsedView ? (
          <>
            <button
              type="button"
              onClick={() => {
                onNewQuestion()
                onCloseMobile?.()
              }}
              className="flex items-center gap-2 min-w-0 cursor-pointer"
            >
              <Icon name="section" size={19} />
              <span className="font-serif-law text-[19px] font-medium tracking-tight text-[var(--text-1)] truncate">
                {t('app.name')}
              </span>
            </button>
            <button
              type="button"
              onClick={() => {
                if (mobileOpen) {
                  onCloseMobile?.()
                } else {
                  onToggleCollapse()
                }
              }}
              aria-label={t('nav.collapseSidebar')}
              title={t('nav.collapseSidebar')}
              className="btn-icon cursor-pointer shrink-0"
            >
              <Icon name="sidebar-toggle" size={17} />
            </button>
          </>
        ) : (
          <button
            type="button"
            onClick={onToggleCollapse}
            aria-label={t('nav.expandSidebar')}
            title={t('nav.expandSidebar')}
            className="btn-icon mx-auto cursor-pointer"
          >
            <Icon name="section" size={19} />
          </button>
        )}
      </div>

      {/* 2. Primary action row: "+ New question" (full-width secondary button) + search icon button beside it (Sec. 4.1) */}
      <div className="px-2.5 pb-2.5 flex items-center gap-1.5 shrink-0">
        <button
          type="button"
          onClick={() => {
            onNewQuestion()
            onCloseMobile?.()
          }}
          title={t('nav.newQuestionShortcut')}
          className={`btn-secondary h-9 rounded-[8px] flex items-center ${
            isCollapsedView ? 'w-full justify-center px-0' : 'flex-1 justify-start gap-2 px-3'
          } text-[13px] font-medium cursor-pointer min-w-0`}
        >
          <Icon name="plus" size={15} />
          {!isCollapsedView && <span className="truncate">{t('chat.new')}</span>}
        </button>

        {!isCollapsedView && (
          <button
            type="button"
            onClick={() => onOpenCommandPalette('all')}
            aria-label={t('nav.searchPalette')}
            title={t('nav.searchPalette')}
            className="btn-secondary w-9 h-9 rounded-[8px] flex items-center justify-center shrink-0 cursor-pointer"
          >
            <Icon name="search" size={15} />
          </button>
        )}
      </div>

      {/* 3. Scrollable middle region: Explore, Workshop (collapsed by default), Recent (Sec. 4.1) */}
      <div className="min-h-0 flex-1 overflow-y-auto juri-scroll px-2.5 py-1 space-y-4">
        {/* Group: Explore */}
        <nav aria-label={t('nav.groupExplore')} className="space-y-0.5">
          {!isCollapsedView && (
            <div className="px-2 py-1 small-caps-label">{t('nav.groupExplore')}</div>
          )}
          {[
            {
              id: 'bibliotheque',
              icon: 'library',
              label: t('nav.library'),
            },
            {
              id: 'graphe',
              icon: 'graph',
              label: t('nav.textGraph'),
            },
          ].map((nav) => {
            const active = activePage === nav.id
            return (
              <button
                key={nav.id}
                type="button"
                onClick={() => handleNavPage(nav.id)}
                title={isCollapsedView ? nav.label : undefined}
                className={`w-full h-8.5 rounded-[7px] flex items-center ${
                  isCollapsedView ? 'justify-center px-0' : 'justify-between px-2.5'
                } text-[13px] transition-colors cursor-pointer ${
                  active
                    ? 'bg-[var(--selected)] text-[var(--text-1)] font-medium'
                    : 'text-[var(--text-2)] hover:bg-[var(--hover-wash)] hover:text-[var(--text-1)]'
                }`}
              >
                <span className="flex items-center gap-2.5 min-w-0 truncate">
                  <Icon name={nav.icon} size={16} filled={active} />
                  {!isCollapsedView && <span className="truncate">{nav.label}</span>}
                </span>
              </button>
            )
          })}
        </nav>

        {/* Group: Workshop (collapsed by default; Review count badge stays visible on header while collapsed) */}
        <div className="space-y-0.5">
          {!isCollapsedView ? (
            <button
              type="button"
              onClick={() => setWorkshopOpen((v) => !v)}
              aria-expanded={workshopOpen}
              className="w-full px-2 py-1 rounded-[6px] flex items-center justify-between hover:bg-[var(--hover-wash)] cursor-pointer"
            >
              <span className="small-caps-label">{t('nav.groupWorkshop')}</span>
              <span className="flex items-center gap-1.5">
                {!workshopOpen && reviewPendingCount > 0 && (
                  <span
                    className="px-1.5 py-0.2 rounded-full bg-[var(--ambre-wash)] border border-[var(--ambre-border)] text-[var(--ambre)] text-[10.5px] font-mono-code tabular-nums"
                    title={`${t('nav.review')}: ${reviewPendingCount}`}
                  >
                    {reviewPendingCount}
                  </span>
                )}
                <Icon
                  name="chevron-down"
                  size={12}
                  className={`text-[var(--text-3)] transition-transform ${
                    workshopOpen ? '' : '-rotate-90'
                  }`}
                />
              </span>
            </button>
          ) : null}

          {(workshopOpen || isCollapsedView) && (
            <div className="space-y-0.5">
              {[
                { id: 'collecte', icon: 'collect', label: t('nav.collect') },
                {
                  id: 'revue',
                  icon: 'review',
                  label: t('nav.review'),
                  badge: reviewPendingCount,
                },
                { id: 'evaluation', icon: 'eval', label: t('nav.evaluation') },
              ].map((item) => {
                const active = activePage === item.id
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => handleNavPage(item.id)}
                    title={isCollapsedView ? item.label : undefined}
                    className={`w-full h-8.5 rounded-[7px] flex items-center ${
                      isCollapsedView ? 'justify-center px-0' : 'justify-between px-2.5'
                    } text-[13px] transition-colors cursor-pointer relative ${
                      active
                        ? 'bg-[var(--selected)] text-[var(--text-1)] font-medium'
                        : 'text-[var(--text-2)] hover:bg-[var(--hover-wash)] hover:text-[var(--text-1)]'
                    }`}
                  >
                    <span className="flex items-center gap-2.5 min-w-0 truncate">
                      <Icon name={item.icon} size={16} filled={active} />
                      {!isCollapsedView && <span className="truncate">{item.label}</span>}
                    </span>
                    {!isCollapsedView && item.badge > 0 && (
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

        {/* Group: Recent (last 8 questions, 1 line each, relative time replaced by ⋯ on hover, + View all) */}
        {!isCollapsedView && (
          <div
            className="space-y-0.5 pt-2 border-t border-[var(--hairline)]"
          >
            <div className="px-2 py-1 flex items-center justify-between">
              <span className="small-caps-label">{t('nav.groupRecent')}</span>
              <button
                type="button"
                onClick={() => onOpenCommandPalette('history')}
                className="text-[11.5px] text-[var(--text-3)] hover:text-[var(--text-1)] cursor-pointer"
              >
                {t('nav.viewAll')}
              </button>
            </div>

            {visibleRecents.map((q) => {
              const active =
                activePage === 'ask' &&
                (activeTurnId === q.id || activeTurnId === q.turn_ref)
              const qTitle = formatText(pick(q.title))
              const qTime = formatText(pick(q.time))
              const isRenaming = renamingId === q.id

              return (
                <div
                  key={q.id}
                  className={`group relative flex items-center justify-between gap-1.5 h-8 px-2 rounded-[7px] text-[12.5px] transition-colors ${
                    active
                      ? 'bg-[var(--selected)] text-[var(--text-1)] font-medium'
                      : 'text-[var(--text-2)] hover:bg-[var(--hover-wash)] hover:text-[var(--text-1)]'
                  }`}
                >
                  {isRenaming ? (
                    <div className="input-shell flex-1 px-1.5 py-0.5 rounded-[5px] bg-[var(--raised)]">
                      <input
                        type="text"
                        autoFocus
                        value={renameDraft}
                        onChange={(e) => setRenameDraft(e.target.value)}
                        onBlur={() => {
                          if (renameDraft.trim()) {
                            onRenameTurn?.(q.id, renameDraft.trim())
                          }
                          setRenamingId(null)
                        }}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter') {
                            if (renameDraft.trim()) {
                              onRenameTurn?.(q.id, renameDraft.trim())
                            }
                            setRenamingId(null)
                          } else if (e.key === 'Escape') {
                            setRenamingId(null)
                          }
                        }}
                        className="w-full bg-transparent text-[12.5px] text-[var(--text-1)]"
                      />
                    </div>
                  ) : (
                    <>
                      <button
                        type="button"
                        onClick={() => handleSelectRecent(q)}
                        className="flex items-center gap-2 min-w-0 flex-1 text-start cursor-pointer"
                      >
                        <Icon
                          name={outcomeIconName(q.outcome)}
                          size={13}
                          className="shrink-0 text-[var(--text-3)]"
                        />
                        <span className="truncate">{qTitle}</span>
                      </button>

                      <span
                        className={`text-[11px] text-[var(--text-3)] tabular-nums shrink-0 ${
                          menuTurnId === q.id ? 'hidden' : 'group-hover:hidden'
                        }`}
                      >
                        {qTime}
                      </span>

                      <button
                        ref={menuTurnId === q.id ? activeMenuBtnRef : undefined}
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation()
                          setMenuTurnId(menuTurnId === q.id ? null : q.id)
                        }}
                        aria-label={t('nav.questionActionsAria')}
                        aria-expanded={menuTurnId === q.id}
                        className={`${
                          menuTurnId === q.id ? 'flex' : 'hidden group-hover:flex'
                        } w-5 h-5 items-center justify-center rounded hover:bg-[var(--raised)] text-[var(--text-2)] cursor-pointer shrink-0`}
                      >
                        <Icon name="dots" size={13} />
                      </button>
                    </>
                  )}

                  {menuTurnId === q.id && (
                    <div
                      ref={activeMenuPopRef}
                      role="menu"
                      className="absolute end-1 top-full mt-1 z-50 w-36 rounded-[8px] bg-[var(--raised)] border border-[var(--hairline)] p-1 text-[12px]"
                      style={{ boxShadow: 'var(--float-shadow)' }}
                    >
                      <button
                        type="button"
                        onClick={() => {
                          setMenuTurnId(null)
                          setRenameDraft(qTitle)
                          setRenamingId(q.id)
                        }}
                        className="w-full text-start px-2 py-1.5 rounded-[5px] text-[var(--text-1)] hover:bg-[var(--hover-wash)] cursor-pointer"
                      >
                        {t('nav.rename')}
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          setMenuTurnId(null)
                          onDeleteTurn?.(q.id)
                        }}
                        className="w-full text-start px-2 py-1.5 rounded-[5px] hover:bg-[var(--rouille-wash)] text-[var(--rouille)] cursor-pointer"
                      >
                        {t('nav.delete')}
                      </button>
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        )}
      </div>

      {/* 4. Pinned Footer: ONE row only ("Settings"), opening a popover with Language, Appearance, Theme (Sec. 4.1) */}
      <div className="p-2 border-t border-[var(--hairline)] shrink-0 relative">
        <button
          ref={settingsBtnRef}
          type="button"
          onClick={() => setSettingsOpen((v) => !v)}
          aria-expanded={settingsOpen}
          title={t('nav.settings')}
          className={`w-full h-9 rounded-[7px] hover:bg-[var(--hover-wash)] flex items-center ${
            isCollapsedView ? 'justify-center px-0' : 'justify-between px-2.5'
          } text-[13px] text-[var(--text-2)] hover:text-[var(--text-1)] cursor-pointer`}
        >
          <span className="flex items-center gap-2.5 truncate">
            <Icon name="settings" size={16} />
            {!isCollapsedView && <span>{t('nav.settings')}</span>}
          </span>
          {!isCollapsedView && (
            <span className="text-[11px] text-[var(--text-3)] uppercase font-mono-code">
              {locale}
            </span>
          )}
        </button>

        {settingsOpen && (
          <div
            ref={settingsPopRef}
            role="dialog"
            aria-label={t('settings.title')}
            className="absolute bottom-full start-2 mb-2 z-50 w-[264px] rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-3.5 text-[12.5px] space-y-3.5"
            style={{ boxShadow: 'var(--float-shadow)' }}
          >
            {/* Language: English | Français */}
            <div className="space-y-1.5">
              <div className="text-[11px] font-semibold uppercase tracking-[0.05em] text-[var(--text-3)]">
                {t('settings.language')}
              </div>
              <div className="grid grid-cols-2 gap-1 p-0.5 rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)]">
                {[
                  { id: 'en', label: t('settings.langEn') },
                  { id: 'fr', label: t('settings.langFr') },
                ].map((opt) => (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => setLocale(opt.id)}
                    className={`py-1 px-2 rounded-[6px] text-[12px] text-center transition-colors cursor-pointer ${
                      locale === opt.id
                        ? 'bg-[var(--raised)] text-[var(--text-1)] font-medium border border-[var(--hairline)]'
                        : 'text-[var(--text-2)] hover:text-[var(--text-1)]'
                    }`}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            </div>

            {/* Appearance: Neutral | Caramel */}
            <div className="space-y-1.5">
              <div className="text-[11px] font-semibold uppercase tracking-[0.05em] text-[var(--text-3)]">
                {t('settings.appearance')}
              </div>
              <div className="grid grid-cols-2 gap-1 p-0.5 rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)]">
                {[
                  { id: 'neutral', label: t('settings.paletteNeutral') },
                  { id: 'caramel', label: t('settings.paletteCaramel') },
                ].map((opt) => (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => onSetPalette(opt.id)}
                    className={`py-1 px-2 rounded-[6px] text-[12px] text-center transition-colors cursor-pointer ${
                      palette === opt.id
                        ? 'bg-[var(--raised)] text-[var(--text-1)] font-medium border border-[var(--hairline)]'
                        : 'text-[var(--text-2)] hover:text-[var(--text-1)]'
                    }`}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            </div>

            {/* Theme: Light | Dark | System */}
            <div className="space-y-1.5">
              <div className="text-[11px] font-semibold uppercase tracking-[0.05em] text-[var(--text-3)]">
                {t('settings.theme')}
              </div>
              <div className="grid grid-cols-3 gap-1 p-0.5 rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)]">
                {[
                  { id: 'light', label: t('settings.themeLight') },
                  { id: 'dark', label: t('settings.themeDark') },
                  { id: 'system', label: t('settings.themeSystem') },
                ].map((opt) => (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => onSetThemeMode(opt.id)}
                    className={`py-1 px-1.5 rounded-[6px] text-[12px] text-center transition-colors cursor-pointer ${
                      themeMode === opt.id
                        ? 'bg-[var(--raised)] text-[var(--text-1)] font-medium border border-[var(--hairline)]'
                        : 'text-[var(--text-2)] hover:text-[var(--text-1)]'
                    }`}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            </div>

            {/* Developer details toggle */}
            {onToggleDeveloperMode && (
              <div className="pt-2 border-t border-[var(--hairline)] space-y-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[12px] font-medium text-[var(--text-1)]">
                    {t('settings.developerDetails')}
                  </span>
                  <button
                    type="button"
                    role="switch"
                    aria-checked={developerMode}
                    aria-label={t('settings.developerDetails')}
                    onClick={() => onToggleDeveloperMode()}
                    className={`relative inline-flex h-5 w-9 shrink-0 items-center rounded-full border transition-colors cursor-pointer ${
                      developerMode
                        ? 'bg-[var(--accent)] border-[var(--accent)]'
                        : 'bg-[var(--sunken)] border-[var(--hairline)]'
                    }`}
                  >
                    <span
                      className={`inline-block h-3.5 w-3.5 rounded-full bg-white transition-transform ${
                        developerMode ? 'translate-x-4' : 'translate-x-0.5'
                      }`}
                    />
                  </button>
                </div>
                <p className="text-[11px] leading-[15px] text-[var(--text-3)]">
                  {t('settings.developerDetailsHint')}
                </p>
              </div>
            )}

            {/* Clear local history */}
            <div className="pt-2 border-t border-[var(--hairline)]">
              <button
                type="button"
                onClick={() => {
                  onClearLocalHistory?.()
                  setSettingsOpen(false)
                }}
                className="w-full py-1.5 px-2.5 rounded-[6px] text-[12px] text-[var(--rouille)] hover:bg-[var(--rouille-wash)] text-start font-medium cursor-pointer"
              >
                {t('settings.clearHistory')}
              </button>
            </div>
          </div>
        )}
      </div>
    </aside>
  )

  return (
    <>
      {/* Desktop sidebar */}
      <div className="hidden md:block shrink-0">{sidebarContent(collapsed)}</div>

      {/* Mobile slide-over drawer (< 768px) */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 bg-black/35 flex md:hidden">
          <div ref={mobileDrawerRef} className="h-full">
            {sidebarContent(false)}
          </div>
        </div>
      )}
    </>
  )
}

// @feature F6.1  TopBar - streamlined 48px top bar with breadcrumb/title on left and panel toggle + "⋯" menu (with Export & Rename/Delete) on right (Sec. 4.4)
// @tests   frontend/tests/AppShell.test.jsx
// @demo    npm run dev
export function TopBar({
  sidebarCollapsed,
  onToggleSidebar,
  onOpenMobileDrawer,
  breadcrumbGroup,
  questionTitle,
  onTitleChange,
  onDeleteActiveTurn,
  canExport = false,
  onExportAction,
  paneOpen,
  onTogglePane,
  healthStatus = 'loading',
  onRefreshHealth,
  routeKey,
}) {
  const { t, pick, formatText } = useLocale()
  const [editingTitle, setEditingTitle] = useState(false)
  const [draftTitle, setDraftTitle] = useState('')
  const [showMoreMenu, setShowMoreMenu] = useState(false)
  const [exportNotice, setExportNotice] = useState('')

  const moreBtnRef = useRef(null)
  const moreMenuRef = useRef(null)

  useDismissableLayer({
    open: showMoreMenu,
    onDismiss: () => setShowMoreMenu(false),
    layerRef: moreMenuRef,
    triggerRef: moreBtnRef,
    routeKey,
  })

  const resolvedTitle = formatText(pick(questionTitle)) || t('nav.newQuestion')
  const resolvedGroup = breadcrumbGroup ? formatText(pick(breadcrumbGroup)) : ''

  const handleExport = (kind, label) => {
    setShowMoreMenu(false)
    onExportAction?.(kind)
    setExportNotice(t('topbar.exportedToast', { format: label }))
    setTimeout(() => setExportNotice(''), 2000)
  }

  return (
    <header className="h-12 px-4 border-b border-[var(--hairline)] bg-[var(--canvas)] flex items-center justify-between gap-3 shrink-0 z-20 min-w-0">
      {/* Left: mobile hamburger + desktop expand button (when collapsed) + breadcrumb/thread title (Sec. 4.4) */}
      <div className="flex items-center gap-2 min-w-0 flex-1">
        <button
          type="button"
          onClick={onOpenMobileDrawer}
          aria-label={t('topbar.showSidebar')}
          className="btn-icon md:!hidden cursor-pointer shrink-0"
        >
          <Icon name="sidebar-toggle" size={17} />
        </button>

        {sidebarCollapsed && (
          <button
            type="button"
            onClick={onToggleSidebar}
            aria-label={t('topbar.showSidebar')}
            className="btn-icon !hidden md:!inline-flex cursor-pointer shrink-0"
          >
            <Icon name="sidebar-toggle" size={17} />
          </button>
        )}

        <div className="flex items-center gap-1.5 text-[13.5px] min-w-0 flex-1">
          {resolvedGroup && (
            <>
              <span className="text-[var(--text-3)] truncate hidden sm:inline">
                {resolvedGroup}
              </span>
              <span className="text-[var(--text-3)] hidden sm:inline">/</span>
            </>
          )}

          {editingTitle ? (
            <div className="input-shell rounded-[6px] bg-[var(--raised)] px-2 py-0.5 max-w-[320px] w-full">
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
                  } else if (e.key === 'Escape') {
                    setEditingTitle(false)
                  }
                }}
                autoFocus
                className="w-full bg-transparent text-[13.5px] text-[var(--text-1)]"
              />
            </div>
          ) : (
            <button
              type="button"
              onClick={() => {
                if (onTitleChange) {
                  setDraftTitle(resolvedTitle)
                  setEditingTitle(true)
                }
              }}
              title={onTitleChange ? t('topbar.renameHint') : undefined}
              className="font-medium text-[var(--text-1)] hover:underline truncate min-w-0 cursor-pointer"
            >
              {resolvedTitle}
            </button>
          )}
        </div>
      </div>

      {/* Right: panel toggle + "⋯" menu (Sec. 4.4) */}
      <div className="flex items-center gap-1.5 shrink-0">
        {exportNotice && (
          <span className="text-[12px] text-[var(--accent)] font-medium me-1">
            {exportNotice}
          </span>
        )}

        {/* Right panel toggle */}
        <button
          type="button"
          onClick={onTogglePane}
          aria-label={t('topbar.togglePanelAria')}
          title={t('topbar.togglePanelTitle')}
          className={`btn-icon cursor-pointer border ${
            paneOpen
              ? 'bg-[var(--selected)] text-[var(--text-1)] border-[var(--hairline)]'
              : 'border-transparent'
          }`}
        >
          <Icon name="pane-toggle" size={17} />
        </button>

        {/* "⋯" menu containing Export (when applicable), Rename/Delete, and honest state simulators */}
        <div className="relative flex items-center">
          <button
            ref={moreBtnRef}
            type="button"
            onClick={() => setShowMoreMenu((v) => !v)}
            aria-label={t('topbar.moreOptionsAria')}
            aria-expanded={showMoreMenu}
            className="btn-icon cursor-pointer"
          >
            <Icon name="dots" size={16} className="translate-y-[2px]" />
          </button>

          {showMoreMenu && (
            <div
              ref={moreMenuRef}
              role="menu"
              className="absolute end-0 top-full mt-1.5 z-50 w-64 rounded-[10px] bg-[var(--raised)] border border-[var(--hairline)] p-1.5 text-[12.5px] space-y-1"
              style={{ boxShadow: 'var(--float-shadow)' }}
            >
              {/* Thread actions when on an active thread */}
              {canExport && (
                <div className="pb-1 border-b border-[var(--hairline)] space-y-0.5">
                  <div className="px-2.5 py-1 small-caps-label">{t('topbar.export')}</div>
                  {[
                    { kind: 'pdf', label: t('topbar.exportPdf') },
                    { kind: 'md', label: t('topbar.exportMd') },
                    { kind: 'copy', label: t('topbar.exportCopy') },
                  ].map((opt) => (
                    <button
                      key={opt.kind}
                      type="button"
                      onClick={() => handleExport(opt.kind, opt.label)}
                      className="w-full text-start px-2.5 py-1.5 rounded-[6px] text-[var(--text-1)] hover:bg-[var(--hover-wash)] flex items-center gap-2 cursor-pointer"
                    >
                      <Icon name="export" size={13} className="text-[var(--text-2)]" />
                      <span>{opt.label}</span>
                    </button>
                  ))}

                  {onTitleChange && (
                    <button
                      type="button"
                      onClick={() => {
                        setShowMoreMenu(false)
                        setDraftTitle(resolvedTitle)
                        setEditingTitle(true)
                      }}
                      className="w-full text-start px-2.5 py-1.5 rounded-[6px] text-[var(--text-1)] hover:bg-[var(--hover-wash)] cursor-pointer"
                    >
                      {t('nav.rename')}
                    </button>
                  )}

                  {onDeleteActiveTurn && (
                    <button
                      type="button"
                      onClick={() => {
                        setShowMoreMenu(false)
                        onDeleteActiveTurn()
                      }}
                      className="w-full text-start px-2.5 py-1.5 rounded-[6px] text-[var(--rouille)] hover:bg-[var(--rouille-wash)] cursor-pointer"
                    >
                      {t('nav.delete')}
                    </button>
                  )}
                </div>
              )}

              {/* Live Service Health Status */}
              <div className="pt-0.5 space-y-1">
                <div className="px-2.5 py-1 small-caps-label">{t('topbar.serviceStatusTitle')}</div>
                <div className="px-2.5 py-1 flex items-center justify-between text-[12px]">
                  <span className="text-[var(--text-2)]">{t('topbar.apiHealthLabel')}</span>
                  <span
                    className={`font-mono-code text-[11px] font-medium ${
                      healthStatus === 'ok'
                        ? 'text-[var(--accent)]'
                        : healthStatus === 'degraded'
                          ? 'text-[var(--ambre)]'
                          : healthStatus === 'loading'
                            ? 'text-[var(--text-3)]'
                            : 'text-[var(--rouille)]'
                    }`}
                  >
                    {t(`topbar.health.${healthStatus}`)}
                  </span>
                </div>
                {onRefreshHealth && (
                  <button
                    type="button"
                    onClick={() => {
                      onRefreshHealth()
                      setShowMoreMenu(false)
                    }}
                    className="w-full flex items-center justify-between px-2.5 py-1.5 rounded-[6px] hover:bg-[var(--hover-wash)] text-[var(--text-1)] cursor-pointer"
                  >
                    <span>{t('topbar.refreshHealth')}</span>
                    <Icon name="under-hood" size={13} className="text-[var(--text-3)]" />
                  </button>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </header>
  )
}

// @feature F6.1  PromptRail - outcome-aware vertical dot guide with floating hover index card and Alt+Up/Down navigation
// @tests   frontend/tests/AppShell.test.jsx
// @demo    npm run dev
export function PromptRail({ turns = [], activeTurnIdx = 0, onJumpToTurn }) {
  const { t, pick, formatText } = useLocale()
  const [hoveredRail, setHoveredRail] = useState(false)

  if (turns.length <= 1) return null

  return (
    <div
      className="hidden xl:flex fixed start-[272px] top-1/2 -translate-y-1/2 z-30 items-center"
      onMouseEnter={() => setHoveredRail(true)}
      onMouseLeave={() => setHoveredRail(false)}
    >
      <div className="flex flex-col items-center gap-2.5 py-2 px-1.5 rounded-full">
        {turns.map((turnItem, idx) => {
          const isCurrent = idx === activeTurnIdx
          const isRefusal = turnItem.outcome === 'refusal'
          const isClarifying = turnItem.outcome === 'clarifying'
          const turnTitle = formatText(pick(turnItem.title))
          return (
            <button
              key={`${turnItem.id}-${idx}`}
              type="button"
              onClick={() => onJumpToTurn(idx)}
              aria-label={t('rail.jumpAria', { index: idx + 1, title: turnTitle })}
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

      {hoveredRail && (
        <div
          className="ms-2 w-64 rounded-[10px] bg-[var(--raised)] border border-[var(--hairline)] p-2 space-y-1"
          style={{ boxShadow: 'var(--float-shadow)' }}
        >
          <div className="px-2 py-0.5 small-caps-label">{t('rail.sessionQuestions')}</div>
          {turns.map((turnItem, idx) => (
            <button
              key={`${turnItem.id}-${idx}`}
              type="button"
              onClick={() => onJumpToTurn(idx)}
              className={`w-full flex items-center gap-2 px-2 py-1.5 rounded-[6px] text-[12.5px] text-start cursor-pointer ${
                idx === activeTurnIdx
                  ? 'bg-[var(--selected)] text-[var(--text-1)] font-medium'
                  : 'text-[var(--text-2)] hover:bg-[var(--hover-wash)]'
              }`}
            >
              <Icon name={outcomeIconName(turnItem.outcome)} size={13} />
              <span className="truncate">{formatText(pick(turnItem.user_prompt))}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  )
}

// @feature F6.1  CommandPalette - Cmd/Ctrl+K modal with exact article matching, Questions, Texts, and Actions
// @tests   frontend/tests/AppShell.test.jsx
// @demo    npm run dev
export function CommandPalette({
  open,
  initialFilter = 'all',
  onClose,
  questions = [],
  recents = [],
  articles = [],
  texts = [],
  onSelectTurn,
  onSelectQuestion,
  onOpenText,
  onOpenCitation,
  onSelectPage,
  onToggleTheme,
  routeKey,
}) {
  const { t, pick, formatText } = useLocale()
  const [query, setQuery] = useState('')
  const [remoteArticles, setRemoteArticles] = useState([])
  const [searchingRemote, setSearchingRemote] = useState(false)
  const dialogRef = useRef(null)

  useEffect(() => {
    if (!open) return
    const timer = setTimeout(() => {
      setQuery('')
      setRemoteArticles([])
    }, 0)
    return () => clearTimeout(timer)
  }, [open])

  useEffect(() => {
    if (!open || articles.length > 0) return undefined
    const trimmed = query.trim()
    if (!trimmed) return undefined
    const controller = new AbortController()
    const timer = setTimeout(() => {
      setSearchingRemote(true)
      searchArticles({ q: trimmed, limit: 10, signal: controller.signal })
        .then((res) => {
          const mapped = (res?.items || []).map((item) => ({
            id: item.ref,
            number: item.number,
            rank: item.norm_rank ?? 2,
            text_short: formatRefKeyLabel(item.ref_key),
            title: item.snippet || item.text_title || item.ref,
            versions: Array.from({ length: item.version_count || 1 }),
          }))
          setRemoteArticles(mapped)
        })
        .catch(() => {})
        .finally(() => setSearchingRemote(false))
    }, 150)
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [open, query, articles.length])

  useDismissableLayer({
    open,
    onDismiss: onClose,
    layerRef: dialogRef,
    routeKey,
  })

  if (!open) return null

  const q = query.trim().toLowerCase()
  const historyOnly = initialFilter === 'history' && !q

  const localMatchedArticles = articles.filter((a) => {
    const titleStr = pick(a.title).toLowerCase()
    const shortStr = pick(a.text_short).toLowerCase()
    return (
      !q ||
      a.number.toLowerCase().includes(q) ||
      titleStr.includes(q) ||
      shortStr.includes(q) ||
      `art ${a.number}`.toLowerCase().includes(q)
    )
  })
  const matchedArticles =
    localMatchedArticles.length > 0 ? localMatchedArticles : q ? remoteArticles : []

  const matchedTexts = texts.filter((txt) => {
    const titleStr = pick(txt.title || txt.ref_key).toLowerCase()
    const shortStr = pick(txt.short_title || txt.ref_key).toLowerCase()
    return !q || titleStr.includes(q) || shortStr.includes(q)
  })

  const matchedRecents = recents.filter((r) => {
    const titleStr = pick(r.title).toLowerCase()
    return !q || titleStr.includes(q)
  })

  return (
    <div className="fixed inset-0 z-50 bg-black/35 flex items-start justify-center pt-20 px-4">
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-label={t('palette.aria')}
        className="w-full max-w-[560px] rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] overflow-hidden"
        style={{ boxShadow: 'var(--float-shadow)' }}
      >
        <div className="p-3 border-b border-[var(--hairline)]">
          <div className="input-shell flex items-center gap-2.5 px-2.5 py-1.5 rounded-[8px] bg-[var(--sunken)]">
            <Icon name="search" size={17} className="text-[var(--text-3)] shrink-0" />
            <input
              type="text"
              autoFocus
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={t('palette.placeholder')}
              className="w-full bg-transparent text-[14px] text-[var(--text-1)]"
            />
            <button
              type="button"
              onClick={onClose}
              className="text-[11px] font-mono-code text-[var(--text-3)] px-1.5 py-0.5 rounded bg-[var(--raised)] border border-[var(--hairline)] cursor-pointer shrink-0"
            >
              {t('palette.esc')}
            </button>
          </div>
        </div>

        <div className="max-h-96 juri-scroll overflow-y-auto p-2 space-y-3 text-[13px]">
          {/* Recent history */}
          <div>
            <div className="px-2.5 py-1 small-caps-label">{t('nav.groupRecent')}</div>
            {matchedRecents.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  onSelectTurn(item.turn_ref || item.id, item.id)
                  onClose()
                }}
                className="w-full flex items-center justify-between px-2.5 py-1.5 rounded-[7px] hover:bg-[var(--hover-wash)] text-start cursor-pointer"
              >
                <span className="flex items-center gap-2 min-w-0 truncate">
                  <Icon name={outcomeIconName(item.outcome)} size={14} />
                  <span className="text-[var(--text-1)] truncate">
                    {formatText(pick(item.title))}
                  </span>
                </span>
                <span className="text-[11px] text-[var(--text-3)] shrink-0 ms-2">
                  {formatText(pick(item.time))}
                </span>
              </button>
            ))}
          </div>

          {!historyOnly && (
            <>
              {/* Articles (local or live /api/articles autocomplete) */}
              {(matchedArticles.length > 0 || searchingRemote) && (
                <div>
                  <div className="px-2.5 py-1 small-caps-label">{t('palette.articles')}</div>
                  {searchingRemote && matchedArticles.length === 0 && (
                    <div className="px-2.5 py-1.5 text-[12px] text-[var(--text-3)]">
                      {t('palette.searchingArticles')}
                    </div>
                  )}
                  {matchedArticles.map((art) => (
                    <button
                      key={art.id}
                      type="button"
                      onClick={() => {
                        onOpenCitation && onOpenCitation(art.id)
                        onClose()
                      }}
                      className="w-full flex items-center justify-between px-2.5 py-1.5 rounded-[7px] hover:bg-[var(--hover-wash)] text-start cursor-pointer"
                    >
                      <span className="flex items-center gap-2 min-w-0">
                        <RankDot rank={art.rank} />
                        <span className="font-medium text-[var(--text-1)] shrink-0">
                          {formatText(pick(art.text_short))} · art. {art.number}
                        </span>
                        <span className="text-[var(--text-2)] truncate max-w-[240px]">
                          — {formatText(pick(art.title))}
                        </span>
                      </span>
                      <span className="text-[11px] text-[var(--text-3)] shrink-0 ms-2">
                        {t('palette.versionsCount', { count: (art.versions || []).length })}
                      </span>
                    </button>
                  ))}
                </div>
              )}

              {/* Texts */}
              <div>
                <div className="px-2.5 py-1 small-caps-label">{t('palette.texts')}</div>
                {matchedTexts.slice(0, 6).map((txt) => (
                  <button
                    key={txt.ref_key || txt.id}
                    type="button"
                    onClick={() => {
                      if (onOpenText && txt.ref_key) {
                        onOpenText(txt.ref_key)
                      } else {
                        onSelectPage('bibliotheque')
                      }
                      onClose()
                    }}
                    className="w-full flex items-center justify-between px-2.5 py-1.5 rounded-[7px] hover:bg-[var(--hover-wash)] text-start cursor-pointer"
                  >
                    <span className="flex items-center gap-2 truncate min-w-0">
                      <RankDot rank={txt.norm_rank ?? txt.rank ?? 2} />
                      <span className="text-[var(--text-1)] truncate">
                        {formatText(pick(txt.title || txt.ref_key))}
                      </span>
                    </span>
                    <span className="text-[11px] text-[var(--text-3)] shrink-0 ms-2">
                      {formatText(pick(txt.kind || txt.rank_label || ''))}
                    </span>
                  </button>
                ))}
              </div>

              {/* Starter Questions */}
              <div>
                <div className="px-2.5 py-1 small-caps-label">{t('palette.demoQuestions')}</div>
                {questions.map((dq) => (
                  <button
                    key={dq.id}
                    type="button"
                    onClick={() => {
                      if (onSelectQuestion) {
                        onSelectQuestion(dq)
                      } else {
                        onSelectTurn(dq.turn_id)
                      }
                      onClose()
                    }}
                    className="w-full flex items-center justify-between px-2.5 py-1.5 rounded-[7px] hover:bg-[var(--hover-wash)] text-start cursor-pointer"
                  >
                    <span className="text-[var(--text-1)] truncate">
                      {formatText(pick(dq.label))}
                    </span>
                    <span className="text-[11px] text-[var(--accent)] shrink-0 ms-2">
                      {t('palette.open')}
                    </span>
                  </button>
                ))}
              </div>

              {/* Actions */}
              <div>
                <div className="px-2.5 py-1 small-caps-label">{t('palette.actions')}</div>
                {[
                  { label: t('palette.actionTheme'), action: onToggleTheme },
                  {
                    label: t('palette.actionEval'),
                    action: () => onSelectPage('evaluation'),
                  },
                  {
                    label: t('palette.actionGraph'),
                    action: () => onSelectPage('graphe'),
                  },
                ].map((act) => (
                  <button
                    key={act.label}
                    type="button"
                    onClick={() => {
                      act.action?.()
                      onClose()
                    }}
                    className="w-full flex items-center justify-between px-2.5 py-1.5 rounded-[7px] hover:bg-[var(--hover-wash)] text-start cursor-pointer"
                  >
                    <span className="text-[var(--text-1)]">{act.label}</span>
                    <span className="text-[11px] font-mono-code text-[var(--text-3)]">
                      {t('palette.actionBadge')}
                    </span>
                  </button>
                ))}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
