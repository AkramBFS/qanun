import { useState, useEffect, useRef } from 'react'
import cytoscape from 'cytoscape'
import { Icon } from '../primitives/Icons'
import {
  RankDot,
  StatusPill,
  LoadingState,
  EmptyState,
  ErrorState,
  NotAvailableState,
} from '../primitives/Primitives'
import { useLocale } from '../../i18n'
import { useDismissableLayer } from '../../common/useDismissableLayer'
import { getGraph } from '../../api/client'

const ALL_RELATION_TYPES = [
  'modifies',
  'abrogates',
  'completes',
  'applies',
  'cites',
  'refers_to',
  'interprets',
  'enacts',
]

function canUseCanvas() {
  try {
    const canvas = document.createElement('canvas')
    return Boolean(
      canvas && typeof canvas.getContext === 'function' && canvas.getContext('2d')
    )
  } catch {
    return false
  }
}

function readCssToken(name, fallback) {
  if (typeof window === 'undefined' || !window.getComputedStyle) return fallback
  const val = window
    .getComputedStyle(document.documentElement)
    .getPropertyValue(name)
    .trim()
  return val || fallback
}

// @feature F6.4  GraphePage - Cytoscape.js normative hierarchy graph wired to GET /api/graph with F4.5 501 state
// @tests   frontend/tests/GraphePage.test.jsx
// @demo    npm run dev
export function GraphePage({ onOpenBibliotheque, routeKey }) {
  /**
   * Render the normative text relationship graph via Cytoscape.js using GET /api/graph,
   * or display an honest F4.5 pending state when the endpoint returns HTTP 501.
   *
   * Example:
   *   <GraphePage onOpenBibliotheque={(refKey) => openLibrary(refKey)} routeKey={routeKey} />
   */
  const { t } = useLocale()
  const [limitTo9011, setLimitTo9011] = useState(false)
  const [asOfDate, setAsOfDate] = useState('')
  const [searchQuery, setSearchQuery] = useState('')
  const [selectedRanks, setSelectedRanks] = useState([1, 2, 3, 4, 5])
  const [selectedRelTypes, setSelectedRelTypes] = useState(ALL_RELATION_TYPES)
  const [selectedNodeId, setSelectedNodeId] = useState(null)
  const [showLegend, setShowLegend] = useState(false)
  const [retryTick, setRetryTick] = useState(0)

  const [graphState, setGraphState] = useState({
    queryKey: null,
    data: null,
    error: null,
  })

  const legendBtnRef = useRef(null)
  const legendPopoverRef = useRef(null)
  const cyContainerRef = useRef(null)
  const cyRef = useRef(null)

  useDismissableLayer({
    open: showLegend,
    onDismiss: () => setShowLegend(false),
    layerRef: legendPopoverRef,
    triggerRef: legendBtnRef,
    routeKey,
  })

  const queryKey = `${limitTo9011 ? 'loi-90-11' : 'all'}@${asOfDate}#${retryTick}`

  useEffect(() => {
    const controller = new AbortController()
    getGraph({
      refKey: limitTo9011 ? 'loi-90-11' : null,
      asOf: asOfDate || null,
      signal: controller.signal,
    })
      .then((res) => {
        setGraphState({ queryKey, data: res, error: null })
      })
      .catch((err) => {
        if (err?.name === 'AbortError') return
        setGraphState({ queryKey, data: null, error: err })
      })
    return () => controller.abort()
  }, [queryKey, limitTo9011, asOfDate])

  const isLoading = graphState.queryKey !== queryKey
  const error = graphState.queryKey === queryKey ? graphState.error : null
  const graphData = graphState.queryKey === queryKey ? graphState.data : null

  const allNodes = graphData?.nodes || []
  const allEdges = graphData?.edges || []

  const visibleNodes = allNodes.filter((n) => {
    const rank = Number(n.norm_rank) || 2
    if (!selectedRanks.includes(rank)) return false
    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase()
      return (
        (n.label || '').toLowerCase().includes(q) ||
        (n.id || '').toLowerCase().includes(q) ||
        (n.kind || '').toLowerCase().includes(q)
      )
    }
    return true
  })

  const visibleNodeIds = new Set(visibleNodes.map((n) => n.id))
  const visibleEdges = allEdges.filter(
    (e) =>
      visibleNodeIds.has(e.source) &&
      visibleNodeIds.has(e.target) &&
      selectedRelTypes.includes(e.relation_type)
  )

  const selectedNode =
    visibleNodes.find((n) => n.id === selectedNodeId) ||
    allNodes.find((n) => n.id === selectedNodeId) ||
    visibleNodes[0] ||
    null

  const connectedEdges = selectedNode
    ? visibleEdges.filter(
        (e) => e.source === selectedNode.id || e.target === selectedNode.id
      )
    : []

  useEffect(() => {
    if (!graphData || visibleNodes.length === 0) return
    const useCanvas = canUseCanvas()
    if (useCanvas && !cyContainerRef.current) return

    const accent = readCssToken('--accent', '#2F6F5E')
    const raised = readCssToken('--raised', '#FFFFFF')
    const hairline = readCssToken('--hairline', '#D6D1C7')
    const text1 = readCssToken('--text-1', '#1D1B18')
    const text3 = readCssToken('--text-3', '#756F65')
    const rouille = readCssToken('--rouille', '#A24B3B')
    const ambre = readCssToken('--ambre', '#9F6A21')
    const rankColors = {
      1: readCssToken('--rank-1', '#1F4B6E'),
      2: readCssToken('--rank-2', '#2F6F5E'),
      3: readCssToken('--rank-3', '#6D597A'),
      4: readCssToken('--rank-4', '#8A6D3B'),
      5: readCssToken('--rank-5', '#6B7280'),
    }

    const byRank = {}
    visibleNodes.forEach((n) => {
      const r = Number(n.norm_rank) || 2
      if (!byRank[r]) byRank[r] = []
      byRank[r].push(n)
    })

    const cyNodes = visibleNodes.map((n) => {
      const r = Number(n.norm_rank) || 2
      const row = byRank[r] || [n]
      const colIdx = row.indexOf(n)
      const xSpacing = 220
      const xOffset = ((row.length - 1) * xSpacing) / 2
      return {
        data: {
          id: n.id,
          label: n.label || n.id,
          normRank: r,
          isStub: Boolean(n.is_stub),
        },
        position: {
          x: 400 + colIdx * xSpacing - xOffset,
          y: r * 115,
        },
      }
    })

    const cyEdges = visibleEdges.map((e, idx) => ({
      data: {
        id: `edge-${e.source}-${e.target}-${e.relation_type}-${idx}`,
        source: e.source,
        target: e.target,
        label: e.relation_type,
        relationType: e.relation_type,
      },
    }))

    const cy = cytoscape({
      container: useCanvas ? cyContainerRef.current : undefined,
      headless: !useCanvas,
      elements: [...cyNodes, ...cyEdges],
      layout: { name: 'preset' },
      minZoom: 0.4,
      maxZoom: 2.2,
      style: [
        {
          selector: 'node',
          style: {
            label: 'data(label)',
            'background-color': raised,
            'border-color': (ele) => rankColors[ele.data('normRank')] || accent,
            'border-width': 2,
            'border-style': (ele) =>
              ele.data('normRank') === 5 || ele.data('isStub') ? 'dashed' : 'solid',
            color: text1,
            'font-size': 12,
            'text-valign': 'center',
            'text-halign': 'center',
            'text-wrap': 'wrap',
            'text-max-width': '160px',
            padding: '10px',
            shape: 'round-rectangle',
            width: 'label',
            height: 'label',
          },
        },
        {
          selector: 'node[?isStub]',
          style: {
            'background-opacity': 0.55,
            color: text3,
          },
        },
        {
          selector: 'edge',
          style: {
            width: 1.8,
            'line-color': hairline,
            'target-arrow-color': hairline,
            'target-arrow-shape': 'triangle',
            'curve-style': 'bezier',
            label: 'data(label)',
            'font-size': 10,
            color: text3,
            'text-background-color': raised,
            'text-background-opacity': 0.85,
            'text-background-padding': '2px',
          },
        },
        {
          selector: 'edge[relationType = "abrogates"]',
          style: {
            'line-color': rouille,
            'target-arrow-color': rouille,
            'target-arrow-shape': 'tee',
          },
        },
        {
          selector: 'edge[relationType = "modifies"], edge[relationType = "completes"]',
          style: {
            'line-color': accent,
            'target-arrow-color': accent,
          },
        },
        {
          selector: 'edge[relationType = "applies"], edge[relationType = "interprets"]',
          style: {
            'line-style': 'dashed',
            'line-color': ambre,
            'target-arrow-color': ambre,
          },
        },
        {
          selector: 'edge[relationType = "cites"], edge[relationType = "refers_to"]',
          style: {
            'line-style': 'dotted',
          },
        },
      ],
    })

    cy.on('tap', 'node', (evt) => {
      setSelectedNodeId(evt.target.id())
    })

    if (useCanvas) {
      cy.fit(undefined, 32)
    }

    cyRef.current = cy
    return () => {
      cy.destroy()
      if (cyRef.current === cy) {
        cyRef.current = null
      }
    }
  }, [graphData, visibleNodes, visibleEdges])

  const toggleRank = (r) => {
    setSelectedRanks((prev) =>
      prev.includes(r) ? prev.filter((x) => x !== r) : [...prev, r]
    )
  }

  const toggleRelType = (relId) => {
    setSelectedRelTypes((prev) =>
      prev.includes(relId) ? prev.filter((x) => x !== relId) : [...prev, relId]
    )
  }

  const resetFilters = () => {
    setSelectedRanks([1, 2, 3, 4, 5])
    setSelectedRelTypes(ALL_RELATION_TYPES)
    setLimitTo9011(false)
    setAsOfDate('')
    setSearchQuery('')
  }

  const handleZoom = (factor) => {
    const cy = cyRef.current
    if (!cy) return
    const nextZoom = Math.min(2.2, Math.max(0.4, cy.zoom() * factor))
    cy.zoom(nextZoom)
  }

  const handleFit = () => {
    const cy = cyRef.current
    if (!cy) return
    cy.fit(undefined, 32)
  }

  return (
    <div className="min-h-0 flex-1 overflow-y-auto juri-scroll">
      <div className="p-6 max-w-[1360px] mx-auto w-full space-y-4">
        {/* Header */}
        <div className="flex items-end justify-between gap-4 flex-wrap">
          <div>
            <h1 className="font-serif-law text-[28px] leading-[34px] text-[var(--text-1)]">
              {t('graph.title')}
            </h1>
            <p className="text-[14px] text-[var(--text-2)]">{t('graph.subtitle')}</p>
          </div>

          {graphData && (
            <div className="flex items-center gap-2 text-[13px]">
              <button
                type="button"
                onClick={() => setLimitTo9011((v) => !v)}
                className="btn-secondary h-8 px-3 rounded-full text-[12.5px] text-[var(--accent)]"
              >
                {limitTo9011 ? t('graph.showAll') : t('graph.limitTo9011')}
              </button>
            </div>
          )}
        </div>

        {isLoading ? (
          <LoadingState />
        ) : error?.isNotAvailable ? (
          <NotAvailableState
            feature={error.feature || 'F4.5'}
            owner={error.owner || 'Moundji'}
            onRetry={() => setRetryTick((n) => n + 1)}
          />
        ) : error ? (
          <ErrorState
            body={error.message || String(error)}
            onRetry={() => setRetryTick((n) => n + 1)}
          />
        ) : (
          <>
            {/* Filter Toolbar + Legend Popover */}
            <div className="relative rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] px-3 py-2.5 flex items-center justify-between gap-3 flex-wrap">
              <div className="flex items-center gap-3 flex-wrap">
                <div className="input-shell h-8 px-2.5 rounded-[7px] flex items-center gap-1.5 w-48">
                  <Icon name="search" size={14} className="text-[var(--text-3)] shrink-0" />
                  <input
                    type="text"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder={t('graph.searchNodePlaceholder')}
                    className="w-full bg-transparent text-[12.5px] text-[var(--text-1)]"
                  />
                </div>

                <div className="flex items-center gap-1.5 text-[12px]">
                  <span className="text-[var(--text-3)]">{t('graph.asOfFilter')}</span>
                  <div className="input-shell h-8 px-2 rounded-[7px] inline-flex items-center">
                    <input
                      type="date"
                      value={asOfDate}
                      onChange={(e) => setAsOfDate(e.target.value)}
                      className="bg-transparent font-mono-code text-[12px] text-[var(--text-1)]"
                    />
                  </div>
                  {asOfDate && (
                    <button
                      type="button"
                      onClick={() => setAsOfDate('')}
                      className="btn-ghost h-7 px-2 text-[11.5px]"
                    >
                      {t('graph.clearDate')}
                    </button>
                  )}
                </div>

                {/* Rank pills */}
                <div className="flex items-center gap-1 flex-wrap">
                  <span className="small-caps-label me-1">{t('graph.ranksLabel')}</span>
                  {[1, 2, 3, 4, 5].map((r) => {
                    const active = selectedRanks.includes(r)
                    return (
                      <button
                        key={r}
                        type="button"
                        onClick={() => toggleRank(r)}
                        className={`btn-chip inline-flex items-center gap-1 px-2 py-0.5 text-[11.5px] ${
                          active ? 'btn-chip-active' : 'opacity-60'
                        }`}
                      >
                        <RankDot rank={r} />
                        <span>
                          {t('graph.rankPrefix')} {r}
                        </span>
                      </button>
                    )
                  })}
                </div>

                {/* Relation toggles */}
                <div className="flex items-center gap-1 flex-wrap">
                  <span className="small-caps-label me-1">{t('graph.relationsLabel')}</span>
                  {ALL_RELATION_TYPES.map((rt) => {
                    const active = selectedRelTypes.includes(rt)
                    return (
                      <button
                        key={rt}
                        type="button"
                        onClick={() => toggleRelType(rt)}
                        className={`btn-chip px-2 py-0.5 text-[11.5px] font-mono-code ${
                          active ? 'btn-chip-active' : 'opacity-60'
                        }`}
                      >
                        {rt}
                      </button>
                    )
                  })}
                </div>
              </div>

              {/* Legend & Reset */}
              <div className="flex items-center gap-2 shrink-0">
                <button
                  ref={legendBtnRef}
                  type="button"
                  onClick={() => setShowLegend((v) => !v)}
                  aria-expanded={showLegend}
                  className="btn-secondary h-7 px-2.5 text-[12px]"
                >
                  <Icon name="info" size={13} />
                  <span>{t('graph.legend')}</span>
                </button>
                <button
                  type="button"
                  onClick={resetFilters}
                  className="btn-ghost h-7 px-2 text-[12px] underline"
                >
                  {t('graph.reset')}
                </button>
              </div>

              {showLegend && (
                <div
                  ref={legendPopoverRef}
                  role="dialog"
                  aria-label={t('graph.legend')}
                  style={{ boxShadow: 'var(--float-shadow)' }}
                  className="absolute end-3 top-full mt-1.5 z-40 w-[min(560px,92vw)] rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-4 text-[12.5px] grid grid-cols-1 sm:grid-cols-3 gap-3"
                >
                  <div>
                    <div className="small-caps-label mb-1">{t('graph.legendShapesTitle')}</div>
                    <div>• {t('graph.legendModifie')}</div>
                    <div>• {t('graph.legendAbroge')}</div>
                    <div>• {t('graph.legendComplete')}</div>
                  </div>
                  <div>
                    <div className="small-caps-label mb-1">{t('graph.legendMoreEdgesTitle')}</div>
                    <div>• {t('graph.legendApplique')}</div>
                    <div>• {t('graph.legendCite')}</div>
                  </div>
                  <div>
                    <div className="small-caps-label mb-1">{t('graph.legendValidationTitle')}</div>
                    <div>• {t('graph.legendHollowSeal')}</div>
                    <div>• {t('graph.legendGhostNode')}</div>
                  </div>
                </div>
              )}
            </div>

            {visibleNodes.length === 0 ? (
              <EmptyState
                icon="graph"
                title={t('graph.emptyTitle')}
                body={t('graph.emptyBody')}
              />
            ) : (
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
                {/* Cytoscape Canvas */}
                <div
                  style={{ height: 'clamp(420px, 60vh, 720px)' }}
                  className="lg:col-span-8 relative rounded-[16px] bg-[var(--raised)] border border-[var(--hairline)] overflow-hidden"
                >
                  <div className="absolute top-3 end-3 z-30 inline-flex items-center gap-1 rounded-[8px] bg-[var(--raised)]/95 border border-[var(--hairline)] p-1 shadow-sm">
                    <button
                      type="button"
                      onClick={() => handleZoom(1 / 1.2)}
                      aria-label="Zoom out"
                      className="btn-icon w-7 h-7 text-[14px] font-mono-code"
                    >
                      −
                    </button>
                    <button
                      type="button"
                      onClick={handleFit}
                      className="btn-ghost h-7 px-2 text-[11.5px] font-mono-code"
                    >
                      {t('graph.fit')}
                    </button>
                    <button
                      type="button"
                      onClick={() => handleZoom(1.2)}
                      aria-label="Zoom in"
                      className="btn-icon w-7 h-7 text-[14px] font-mono-code"
                    >
                      +
                    </button>
                  </div>

                  <div
                    ref={cyContainerRef}
                    data-testid="cytoscape-graph-canvas"
                    className="w-full h-full"
                  />

                  {/* Accessible quick-jump pills at bottom of canvas */}
                  <div className="absolute bottom-2 inset-x-3 z-20 flex flex-wrap gap-1.5 pointer-events-auto">
                    {visibleNodes.slice(0, 10).map((n) => (
                      <button
                        key={n.id}
                        type="button"
                        onClick={() => setSelectedNodeId(n.id)}
                        className={`px-2 py-0.5 rounded-full text-[11px] border cursor-pointer ${
                          selectedNode?.id === n.id
                            ? 'bg-[var(--selected)] border-[var(--accent)] text-[var(--text-1)] font-medium'
                            : 'bg-[var(--raised)]/90 border-[var(--hairline)] text-[var(--text-2)]'
                        }`}
                      >
                        {n.label || n.id}
                      </button>
                    ))}
                  </div>
                </div>

                {/* Node Detail Panel */}
                <div className="lg:col-span-4 rounded-[16px] bg-[var(--raised)] border border-[var(--hairline)] p-5 space-y-4">
                  {selectedNode && (
                    <>
                      <div className="space-y-2 pb-3 border-b border-[var(--hairline)]">
                        <div className="flex items-center justify-between gap-2 flex-wrap">
                          <div className="inline-flex items-center gap-2">
                            <RankDot rank={selectedNode.norm_rank} />
                            <span className="small-caps-label">
                              {t('graph.rankPrefix')} {selectedNode.norm_rank}
                            </span>
                          </div>
                          {selectedNode.is_stub ? (
                            <StatusPill
                              status="a_relire"
                              label={t('graph.stubBadge')}
                            />
                          ) : (
                            <StatusPill status="en_vigueur" label={selectedNode.kind} />
                          )}
                        </div>
                        <h2 className="font-serif-law text-[22px] leading-[28px] text-[var(--text-1)] break-words">
                          {selectedNode.label || selectedNode.id}
                        </h2>
                        <div className="text-[12px] font-mono-code text-[var(--text-3)]">
                          {selectedNode.id}
                        </div>
                      </div>

                      <div className="space-y-2">
                        <div className="small-caps-label">
                          {t('graph.connectedRelations')} ({connectedEdges.length})
                        </div>
                        {connectedEdges.length === 0 ? (
                          <p className="text-[12.5px] text-[var(--text-3)] italic">
                            {t('graph.noConnectedEdges')}
                          </p>
                        ) : (
                          connectedEdges.map((rel, idx) => (
                            <div
                              key={`${rel.source}-${rel.target}-${rel.relation_type}-${idx}`}
                              className="p-3 rounded-[10px] bg-[var(--sunken)] border border-[var(--hairline)] text-[12.5px] space-y-1"
                            >
                              <div className="flex items-center justify-between gap-2">
                                <span className="font-mono-code font-semibold text-[var(--ardoise)]">
                                  {rel.relation_type}
                                </span>
                                <span className="text-[11px] text-[var(--text-3)]">
                                  {rel.effective_date || rel.status}
                                </span>
                              </div>
                              <div className="text-[var(--text-1)]">
                                {rel.source} → {rel.target}
                              </div>
                            </div>
                          ))
                        )}
                      </div>

                      {!selectedNode.is_stub && (
                        <button
                          type="button"
                          onClick={() =>
                            onOpenBibliotheque && onOpenBibliotheque(selectedNode.id)
                          }
                          className="btn-primary w-full h-9 text-[13px]"
                        >
                          {t('graph.openInLibrary')}
                        </button>
                      )}
                    </>
                  )}
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  )
}
