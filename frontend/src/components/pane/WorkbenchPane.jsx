import { useState, useRef } from 'react'
import { Icon } from '../primitives/Icons'
import { SignatureScrollPane } from '../primitives/Primitives'
import {
  CitationTab,
  TimeMachineTab,
  ComparatifTab,
  PreuveTab,
  PageSourceTab,
} from './WorkbenchTabs'
import { useLocale } from '../../i18n'
import { useDismissableLayer } from '../../common/useDismissableLayer'

// @feature F6.2  WorkbenchPane - docked right panel on >=1280px (clamp(380px, 34vw, 520px)) and slide-over overlay below 1280px
// @tests   frontend/tests/WorkbenchPane.test.jsx
// @demo    npm run dev
export function WorkbenchPane({
  open,
  onClose,
  openTabs = ['citation', 'timemachine', 'comparatif', 'preuve'],
  activeTabId = 'citation',
  onSelectTab,
  onCloseTab,
  article,
  articleLoading = false,
  articleError = null,
  onRetryArticle,
  selectedVersionId,
  onSelectVersion,
  onOpenArticleRef,
  onCompareVersions,
  comparePreset,
  turn,
  developerMode = false,
  activeClaimMarker,
  onSelectClaimMarker,
  routeKey,
}) {
  const { t } = useLocale()
  const [fullWidth, setFullWidth] = useState(false)
  const overlayRef = useRef(null)

  const CORE_TAB_IDS = ['citation', 'timemachine', 'comparatif', 'preuve']
  const TAB_DEFINITIONS = [
    { id: 'citation', label: t('workbench.tabs.article'), icon: 'citation' },
    { id: 'timemachine', label: t('workbench.tabs.timeMachine'), icon: 'clock-history' },
    { id: 'comparatif', label: t('workbench.tabs.compare'), icon: 'diff' },
    { id: 'preuve', label: t('workbench.tabs.proof'), icon: 'proof-chain' },
    { id: 'source', label: t('workbench.tabs.source'), icon: 'source-page' },
  ]

  useDismissableLayer({
    open: open && typeof window !== 'undefined' && window.innerWidth < 1280,
    onDismiss: () => onClose && onClose(),
    layerRef: overlayRef,
    routeKey,
  })

  if (!open) return null

  const visibleTabs = TAB_DEFINITIONS.filter(
    (tab) =>
      CORE_TAB_IDS.includes(tab.id) ||
      openTabs.includes(tab.id) ||
      tab.id === activeTabId
  )

  const hiddenCoreTabs = TAB_DEFINITIONS.filter(
    (tab) => CORE_TAB_IDS.includes(tab.id) && !openTabs.includes(tab.id)
  )

  const renderContent = () => (
    <>
      {/* Tab Bar Header — core tabs stay always reachable from the panel itself */}
      <div className="min-h-11 px-2 py-1 border-b border-[var(--hairline)] flex items-center justify-between gap-1 bg-[var(--sunken)] shrink-0">
        <div
          role="tablist"
          aria-label={t('workbench.ariaLabel')}
          className="flex items-center gap-1 flex-wrap min-w-0"
        >
          {visibleTabs.map((tab) => {
            const active = tab.id === activeTabId
            const isCore = CORE_TAB_IDS.includes(tab.id)
            return (
              <div
                key={tab.id}
                role="tab"
                aria-selected={active}
                onClick={() => onSelectTab && onSelectTab(tab.id)}
                className={`group inline-flex items-center gap-1.5 h-8 px-2.5 rounded-[7px] text-[12px] transition-colors cursor-pointer select-none whitespace-nowrap ${
                  active
                    ? 'bg-[var(--raised)] text-[var(--text-1)] font-medium border border-[var(--hairline)]'
                    : 'text-[var(--text-2)] hover:text-[var(--text-1)] hover:bg-[var(--hover-wash)]'
                }`}
              >
                <Icon
                  name={tab.icon}
                  size={13}
                  className={active ? 'text-[var(--accent)]' : 'text-[var(--text-3)]'}
                />
                <span>{tab.label}</span>
                {!isCore && visibleTabs.length > 1 && (
                  <button
                    type="button"
                    aria-label={`${t('workbench.closeTab')} ${tab.label}`}
                    onClick={(e) => {
                      e.stopPropagation()
                      if (onCloseTab) onCloseTab(tab.id)
                    }}
                    className="opacity-0 group-hover:opacity-100 p-0.5 rounded hover:bg-[var(--sunken)] text-[var(--text-3)] hover:text-[var(--text-1)] cursor-pointer"
                  >
                    <Icon name="close" size={11} />
                  </button>
                )}
              </div>
            )
          })}
          {hiddenCoreTabs.length > 0 && (
            <button
              type="button"
              onClick={() => {
                if (onSelectTab) onSelectTab(hiddenCoreTabs[0].id)
              }}
              aria-label={t('workbench.reopenTab')}
              title={t('workbench.reopenTab')}
              className="btn-ghost h-7 px-2 text-[11.5px]"
            >
              + {hiddenCoreTabs[0].label}
            </button>
          )}
        </div>

        {/* Pane Controls: Full-width toggle & Close */}
        <div className="flex items-center gap-1 shrink-0">
          <button
            type="button"
            onClick={() => setFullWidth((v) => !v)}
            aria-label={fullWidth ? t('workbench.reducePane') : t('workbench.expandPane')}
            title={fullWidth ? t('workbench.reducePane') : t('workbench.expandPane')}
            className="btn-icon w-7 h-7 hidden xl:inline-flex"
          >
            <Icon name="fullscreen" size={14} />
          </button>
          <button
            type="button"
            onClick={onClose}
            aria-label={t('workbench.closePane')}
            title={t('workbench.closePane')}
            className="btn-icon w-7 h-7"
          >
            <Icon name="close" size={15} />
          </button>
        </div>
      </div>

      {/* Active Tab Content */}
      <SignatureScrollPane className="flex-1">
        {activeTabId === 'citation' && (
          <CitationTab
            article={article}
            loading={articleLoading}
            error={articleError}
            onRetry={onRetryArticle}
            selectedVersionId={selectedVersionId}
            onSelectVersion={onSelectVersion}
            onSwitchTab={onSelectTab}
            onOpenArticleRef={onOpenArticleRef}
          />
        )}

        {activeTabId === 'timemachine' && (
          <TimeMachineTab
            article={article}
            onSwitchTab={onSelectTab}
            onCompareVersions={onCompareVersions}
            onOpenArticleRef={onOpenArticleRef}
          />
        )}

        {activeTabId === 'comparatif' && (
          <ComparatifTab
            key={`${article?.ref || 'none'}-${comparePreset?.fromVersionId || ''}-${comparePreset?.toVersionId || ''}`}
            article={article}
            comparePreset={comparePreset}
          />
        )}

        {activeTabId === 'preuve' && (
          <PreuveTab
            key={turn?.id || 'empty'}
            turn={turn}
            developerMode={developerMode}
            activeClaimMarker={activeClaimMarker}
            onSelectClaim={onSelectClaimMarker}
            onOpenCitation={(ref, versionId, highlightQuote) => {
              if (onOpenArticleRef) {
                onOpenArticleRef(ref, { versionId, highlightQuote })
              } else if (onSelectTab) {
                onSelectTab('citation')
              }
            }}
          />
        )}

        {activeTabId === 'source' && (
          <PageSourceTab
            article={article}
            loading={articleLoading}
            error={articleError}
            onRetry={onRetryArticle}
          />
        )}
      </SignatureScrollPane>
    </>
  )

  return (
    <>
      {/* Desktop (>=1280px) Docked Right Panel */}
      <aside
        aria-label={t('workbench.ariaLabel')}
        style={{
          width: fullWidth ? '58vw' : 'clamp(380px, 34vw, 520px)',
        }}
        className="hidden xl:flex h-full min-h-0 overflow-clip border-s border-[var(--hairline)] bg-[var(--raised)] flex-col shrink-0 transition-[width] duration-200 z-20"
      >
        {renderContent()}
      </aside>

      {/* Tablet & Mobile (<1280px) Slide-over Overlay */}
      <div className="xl:hidden fixed inset-0 z-40 flex justify-end bg-black/25">
        <aside
          ref={overlayRef}
          aria-label={t('workbench.ariaLabel')}
          className="h-full min-h-0 overflow-clip w-full md:w-[min(480px,100vw)] bg-[var(--raised)] border-s border-[var(--hairline)] flex flex-col shadow-xl"
        >
          {renderContent()}
        </aside>
      </div>
    </>
  )
}
