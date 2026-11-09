import { useState, useRef, useEffect } from 'react'
import { Icon } from '../primitives/Icons'
import {
  CitationTab,
  TimeMachineTab,
  ComparatifTab,
  PreuveTab,
  SousLeCapotTab,
  PageSourceTab,
} from './WorkbenchTabs'

const TAB_DEFS = [
  { id: 'citation', icon: 'citation', label: 'Art. ‹n› · Loi 90-11' },
  { id: 'timemachine', icon: 'time-machine', label: 'Date (Time Machine)' },
  { id: 'comparatif', icon: 'redline', label: 'Comparatif' },
  { id: 'preuve', icon: 'seal-verified', label: 'Preuve' },
  { id: 'capot', icon: 'under-hood', label: 'Sous le capot' },
  { id: 'source', icon: 'source-page', label: 'Source p. ‹n›' },
]

// @feature F6.2  WorkbenchPane - resizable 44% right split workbench pane with closable tabs, maximise toggle, and responsive bottom/fullscreen sheet (§6.4)
// @tests   frontend/tests/WorkbenchPane.test.jsx
// @demo    npm run dev
export function WorkbenchPane({
  open,
  onClose,
  openTabs = ['citation', 'timemachine', 'comparatif', 'preuve', 'capot', 'source'],
  activeTabId = 'citation',
  onSelectTab,
  onCloseTab,
  article,
  selectedVersionId,
  onSelectVersion,
  turn,
  activeClaimMarker,
  onSelectClaimMarker,
}) {
  const [widthPct, setWidthPct] = useState(44)
  const [maximised, setMaximised] = useState(false)
  const draggingRef = useRef(false)

  useEffect(() => {
    const onMove = (e) => {
      if (!draggingRef.current) return
      const winW = window.innerWidth || 1280
      const fromRight = winW - e.clientX
      const pct = Math.min(68, Math.max(30, (fromRight / winW) * 100))
      setWidthPct(pct)
    }
    const onUp = () => {
      draggingRef.current = false
    }
    window.addEventListener('mousemove', onMove)
    window.addEventListener('mouseup', onUp)
    return () => {
      window.removeEventListener('mousemove', onMove)
      window.removeEventListener('mouseup', onUp)
    }
  }, [])

  if (!open) return null

  const visibleTabs = TAB_DEFS.filter((t) => openTabs.includes(t.id))
  const currentTab =
    visibleTabs.find((t) => t.id === activeTabId)?.id ||
    visibleTabs[0]?.id ||
    'citation'

  return (
    <section
      aria-label="Panneau de travail et de preuve"
      style={{
        width: maximised ? '100%' : `${widthPct}%`,
      }}
      className="fixed inset-x-0 bottom-0 h-[78vh] lg:static lg:h-screen min-w-[360px] bg-[var(--canvas)] border-t lg:border-t-0 lg:border-s border-[var(--hairline)] flex flex-col z-30 shadow-xl lg:shadow-none rounded-t-[16px] lg:rounded-none"
    >
      {/* Resizable hairline drag handle on desktop start edge (§6.4) */}
      <div
        onMouseDown={() => {
          draggingRef.current = true
        }}
        title="Glisser pour redimensionner le panneau"
        className="hidden lg:block absolute inset-y-0 -start-1 w-2 cursor-col-resize group z-40"
      >
        <div className="h-full w-[1px] group-hover:w-[3px] bg-transparent group-hover:bg-[var(--accent)] transition-all mx-auto" />
      </div>

      {/* Tab Bar (R2 style: glyph + short title + close button on hover; sunken pill on active, §6.4) */}
      <div className="h-12 px-2.5 border-b border-[var(--hairline)] bg-[var(--sidebar)] flex items-center justify-between gap-2 shrink-0">
        <div className="flex items-center gap-1 overflow-x-auto juri-scroll py-1">
          {visibleTabs.map((tab) => {
            const active = tab.id === currentTab
            return (
              <div
                key={tab.id}
                className={`group inline-flex items-center gap-1.5 h-8 px-2.5 rounded-[8px] text-[12.5px] whitespace-nowrap transition-colors ${
                  active
                    ? 'bg-[var(--sunken)] text-[var(--text-1)] font-medium border border-[var(--hairline)]'
                    : 'text-[var(--text-2)] hover:bg-[var(--hover-wash)] hover:text-[var(--text-1)]'
                }`}
              >
                <button
                  type="button"
                  onClick={() => onSelectTab(tab.id)}
                  className="inline-flex items-center gap-1.5 cursor-pointer"
                >
                  <Icon name={tab.icon} size={14} filled={active} />
                  <span>{tab.label}</span>
                </button>
                {visibleTabs.length > 1 && (
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation()
                      onCloseTab && onCloseTab(tab.id)
                    }}
                    aria-label={`Fermer l'onglet ${tab.label}`}
                    className="opacity-0 group-hover:opacity-100 hover:text-[var(--rouille)] ms-0.5 cursor-pointer"
                  >
                    ×
                  </button>
                )}
              </div>
            )
          })}
        </div>

        {/* Maximise & Close controls */}
        <div className="flex items-center gap-1 shrink-0">
          <button
            type="button"
            onClick={() => setMaximised((v) => !v)}
            aria-label={maximised ? 'Restaurer la largeur' : 'Plein écran du panneau'}
            title={maximised ? 'Restaurer la largeur' : 'Maximiser le panneau'}
            className="w-7 h-7 rounded-[6px] hover:bg-[var(--hover-wash)] flex items-center justify-center text-[var(--text-2)] hover:text-[var(--text-1)] cursor-pointer"
          >
            <Icon name="maximise" size={14} />
          </button>
          <button
            type="button"
            onClick={onClose}
            aria-label="Fermer le panneau de travail"
            title="Fermer le panneau"
            className="w-7 h-7 rounded-[6px] hover:bg-[var(--hover-wash)] flex items-center justify-center text-[var(--text-2)] hover:text-[var(--text-1)] cursor-pointer"
          >
            <Icon name="close" size={15} />
          </button>
        </div>
      </div>

      {/* Tab Body */}
      <div className="flex-1 min-h-0 flex flex-col">
        {currentTab === 'citation' && (
          <CitationTab
            article={article}
            selectedVersionId={selectedVersionId}
            onSelectVersion={onSelectVersion}
            onSwitchTab={(t) => onSelectTab(t)}
          />
        )}
        {currentTab === 'timemachine' && (
          <TimeMachineTab
            article={article}
            onSwitchTab={(t) => onSelectTab(t)}
          />
        )}
        {currentTab === 'comparatif' && <ComparatifTab article={article} />}
        {currentTab === 'preuve' && (
          <PreuveTab
            turn={turn}
            activeClaimMarker={activeClaimMarker}
            onSelectClaimMarker={onSelectClaimMarker}
            onOpenCitation={() => onSelectTab('citation')}
          />
        )}
        {currentTab === 'capot' && <SousLeCapotTab turn={turn} />}
        {currentTab === 'source' && <PageSourceTab article={article} />}
      </div>
    </section>
  )
}
