import { useState, useRef } from 'react'
import { Icon } from '../primitives/Icons'
import { RankDot, StatusPill } from '../primitives/Primitives'
import { useLocale } from '../../i18n'
import { useDismissableLayer } from '../../common/useDismissableLayer'

// @feature F6.4  GraphePage - ranked constellation graph with bounded canvas, Ctrl+scroll zoom, compact toolbar, and non-overlapping detail card
// @tests   frontend/tests/GraphePage.test.jsx
// @demo    npm run dev
export function GraphePage({ graphData, onOpenBibliotheque, routeKey }) {
  const { t, localize } = useLocale()
  const [limitTo9011, setLimitTo9011] = useState(true)
  const [selectedNodeId, setSelectedNodeId] = useState('fake-txt-90-11')
  const [hoveredEdge, setHoveredEdge] = useState(null)
  const [selectedRanks, setSelectedRanks] = useState([1, 2, 3, 4, 5])
  const [selectedRelTypes, setSelectedRelTypes] = useState([
    'modifie',
    'abroge',
    'complete',
    'applique',
    'cite',
  ])
  const [showLegend, setShowLegend] = useState(false)
  const [zoom, setZoom] = useState(1)
  const [showWheelHint, setShowWheelHint] = useState(false)

  const legendBtnRef = useRef(null)
  const legendPopoverRef = useRef(null)
  const wheelHintTimeoutRef = useRef(null)

  useDismissableLayer({
    open: showLegend,
    onDismiss: () => setShowLegend(false),
    layerRef: legendPopoverRef,
    triggerRef: legendBtnRef,
    routeKey,
  })

  const RANK_BANDS = [
    { rank: 1, label: t('graph.bands.r1'), yPct: 12 },
    { rank: 2, label: t('graph.bands.r2'), yPct: 31 },
    { rank: 3, label: t('graph.bands.r3'), yPct: 52 },
    { rank: 4, label: t('graph.bands.r4'), yPct: 72 },
    { rank: 5, label: t('graph.bands.r5'), yPct: 89 },
  ]

  const allNodes = graphData?.nodes || []
  const allEdges = graphData?.edges || []

  const visibleNodes = allNodes.filter((n) => {
    if (limitTo9011 && !n.neighbor_of_90_11) return false
    if (!selectedRanks.includes(n.rank)) return false
    return true
  })
  const visibleNodeIds = new Set(visibleNodes.map((n) => n.id))

  const visibleEdges = allEdges.filter(
    (e) =>
      visibleNodeIds.has(e.source) &&
      visibleNodeIds.has(e.target) &&
      selectedRelTypes.includes(e.type)
  )

  const selectedNode =
    allNodes.find((n) => n.id === selectedNodeId) || visibleNodes[0]

  const connectedIds = new Set([selectedNode?.id])
  visibleEdges.forEach((e) => {
    if (e.source === selectedNode?.id) connectedIds.add(e.target)
    if (e.target === selectedNode?.id) connectedIds.add(e.source)
  })

  const getNodeCoords = (node) => {
    const band = RANK_BANDS.find((b) => b.rank === node.rank) || RANK_BANDS[1]
    return { x: node.x || 50, y: band.yPct }
  }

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

  const handleCanvasWheel = (e) => {
    if (e.ctrlKey || e.metaKey) {
      e.preventDefault()
      const delta = e.deltaY < 0 ? 0.12 : -0.12
      setZoom((z) => Math.min(1.5, Math.max(0.75, Number((z + delta).toFixed(2)))))
    } else {
      /* Do NOT trap scroll — let the page scroll naturally and show subtle hint */
      setShowWheelHint(true)
      if (wheelHintTimeoutRef.current) clearTimeout(wheelHintTimeoutRef.current)
      wheelHintTimeoutRef.current = setTimeout(() => {
        setShowWheelHint(false)
      }, 1400)
    }
  }

  const resetFilters = () => {
    setSelectedRanks([1, 2, 3, 4, 5])
    setSelectedRelTypes(['modifie', 'abroge', 'complete', 'applique', 'cite'])
    setLimitTo9011(false)
    setZoom(1)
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
            <p className="text-[14px] text-[var(--text-2)]">
              {t('graph.subtitle')}
            </p>
          </div>

          <div className="flex items-center gap-2 text-[13px]">
            <span className="text-[var(--text-3)]">
              {limitTo9011 ? t('graph.limitedNotice') : t('graph.fullNotice')}
            </span>
            <button
              type="button"
              onClick={() => setLimitTo9011((v) => !v)}
              className="btn-secondary h-8 px-3 rounded-full text-[12.5px] text-[var(--accent)]"
            >
              {limitTo9011 ? t('graph.showAll') : t('graph.limitTo9011')}
            </button>
          </div>
        </div>

        {/* Single Compact Filter Toolbar with Legend Popover (Sec. 4.3) */}
        <div className="relative rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] px-3 py-2 flex items-center justify-between gap-2.5 flex-wrap">
          <div className="flex items-center gap-3 flex-wrap">
            {/* Rank pills */}
            <div className="flex items-center gap-1 flex-wrap">
              <span className="small-caps-label me-1">{t('graph.ranksLabel')} :</span>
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

            <span className="h-4 w-[1px] bg-[var(--hairline)] hidden sm:inline-block" />

            {/* Relation-type toggles */}
            <div className="flex items-center gap-1 flex-wrap">
              <span className="small-caps-label me-1">{t('graph.relationsLabel')} :</span>
              {[
                { id: 'modifie', label: 'modifie (───▸)' },
                { id: 'abroge', label: 'abroge (───┫)' },
                { id: 'complete', label: 'complète (───⊕)' },
                { id: 'applique', label: 'applique (- - ▸)' },
                { id: 'cite', label: 'cite (····)' },
              ].map((rt) => {
                const active = selectedRelTypes.includes(rt.id)
                return (
                  <button
                    key={rt.id}
                    type="button"
                    onClick={() => toggleRelType(rt.id)}
                    className={`btn-chip px-2 py-0.5 text-[11.5px] font-mono-code ${
                      active ? 'btn-chip-active' : 'opacity-60'
                    }`}
                  >
                    {rt.label}
                  </button>
                )
              })}
            </div>
          </div>

          {/* Legend Popover Trigger & Reset */}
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

          {/* Dismissable Legend Popover */}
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

        {/* Main Constellation Canvas + Detail Card (Sec. 4.3) */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
          {/* Bounded-height Constellation Canvas */}
          <div
            onWheel={handleCanvasWheel}
            style={{ height: 'clamp(420px, 60vh, 720px)' }}
            className="lg:col-span-8 relative rounded-[16px] bg-[var(--raised)] border border-[var(--hairline)] overflow-hidden select-none"
          >
            {/* On-canvas Zoom Controls (+ / − / Fit) */}
            <div className="absolute top-3 end-3 z-30 inline-flex items-center gap-1 rounded-[8px] bg-[var(--raised)]/95 border border-[var(--hairline)] p-1 shadow-sm">
              <button
                type="button"
                onClick={() => setZoom((z) => Math.max(0.75, Number((z - 0.15).toFixed(2))))}
                aria-label="Zoom out"
                className="btn-icon w-7 h-7 text-[14px] font-mono-code"
              >
                −
              </button>
              <button
                type="button"
                onClick={() => setZoom(1)}
                className="btn-ghost h-7 px-2 text-[11.5px] font-mono-code"
              >
                {t('graph.fit')}
              </button>
              <button
                type="button"
                onClick={() => setZoom((z) => Math.min(1.5, Number((z + 0.15).toFixed(2))))}
                aria-label="Zoom in"
                className="btn-icon w-7 h-7 text-[14px] font-mono-code"
              >
                +
              </button>
            </div>

            {/* Subtle Ctrl + Scroll Hint */}
            {showWheelHint && (
              <div className="absolute top-3 start-1/2 -translate-x-1/2 z-30 px-3 py-1 rounded-full bg-[var(--text-1)] text-[var(--canvas)] text-[11.5px] font-medium pointer-events-none shadow-sm">
                {t('graph.ctrlScrollHint')}
              </div>
            )}

            {/* Zoomable Inner Layer */}
            <div
              style={{
                transform: `scale(${zoom})`,
                transformOrigin: 'center center',
              }}
              className="w-full h-full relative transition-transform duration-150"
            >
              {/* Horizontal Norm-Rank Bands */}
              {RANK_BANDS.map((band, idx) => (
                <div
                  key={band.rank}
                  style={{ top: `${idx * 20}%`, height: '20%' }}
                  className={`absolute inset-x-0 border-b border-[var(--hairline)] px-3 py-1.5 flex items-start justify-between pointer-events-none ${
                    idx % 2 === 1 ? 'bg-[var(--sunken)]/35' : ''
                  }`}
                >
                  <span className="small-caps-label flex items-center gap-1.5">
                    <RankDot rank={band.rank} />
                    <span>{band.label}</span>
                  </span>
                  <span className="text-[11px] text-[var(--text-3)] pe-24">
                    {t('graph.rankPrefix')} {band.rank}
                  </span>
                </div>
              ))}

              {/* SVG Edges Layer */}
              <svg
                viewBox="0 0 100 100"
                preserveAspectRatio="none"
                className="absolute inset-0 w-full h-full"
              >
                <defs>
                  <marker
                    id="arrow-head"
                    viewBox="0 0 10 10"
                    refX="7"
                    refY="5"
                    markerWidth="5"
                    markerHeight="5"
                    orient="auto-start-reverse"
                  >
                    <path d="M 0 1 L 8 5 L 0 9 z" fill="var(--text-2)" />
                  </marker>
                  <marker
                    id="perp-bar"
                    viewBox="0 0 10 10"
                    refX="5"
                    refY="5"
                    markerWidth="5"
                    markerHeight="5"
                    orient="auto"
                  >
                    <path d="M 5 0 L 5 10" stroke="var(--rouille)" strokeWidth="2.5" />
                  </marker>
                  <marker
                    id="plus-head"
                    viewBox="0 0 10 10"
                    refX="5"
                    refY="5"
                    markerWidth="6"
                    markerHeight="6"
                    orient="auto"
                  >
                    <circle
                      cx="5"
                      cy="5"
                      r="4"
                      fill="var(--raised)"
                      stroke="var(--accent)"
                      strokeWidth="1.2"
                    />
                    <path
                      d="M 5 2.5 V 7.5 M 2.5 5 H 7.5"
                      stroke="var(--accent)"
                      strokeWidth="1.2"
                    />
                  </marker>
                </defs>

                {visibleEdges.map((edge) => {
                  const sNode = visibleNodes.find((n) => n.id === edge.source)
                  const tNode = visibleNodes.find((n) => n.id === edge.target)
                  if (!sNode || !tNode) return null
                  const s = getNodeCoords(sNode)
                  const target = getNodeCoords(tNode)
                  const midX = (s.x + target.x) / 2
                  const midY = (s.y + target.y) / 2

                  const dashArray =
                    edge.type === 'applique'
                      ? '1.8, 1.4'
                      : edge.type === 'cite'
                        ? '0.6, 1.2'
                        : undefined

                  const markerEnd =
                    edge.type === 'modifie' || edge.type === 'applique'
                      ? 'url(#arrow-head)'
                      : edge.type === 'abroge'
                        ? 'url(#perp-bar)'
                        : edge.type === 'complete'
                          ? 'url(#plus-head)'
                          : undefined

                  return (
                    <g
                      key={edge.id}
                      onMouseEnter={() => setHoveredEdge(edge)}
                      onMouseLeave={() => setHoveredEdge(null)}
                      className="cursor-pointer"
                    >
                      <line
                        x1={s.x}
                        y1={s.y}
                        x2={target.x}
                        y2={target.y}
                        stroke={edge.type === 'abroge' ? 'var(--rouille)' : 'var(--text-2)'}
                        strokeWidth={edge.validated ? '0.45' : '0.32'}
                        strokeDasharray={dashArray}
                        markerEnd={markerEnd}
                      />
                      {!edge.validated && (
                        <circle
                          cx={midX}
                          cy={midY}
                          r="1.2"
                          fill="var(--raised)"
                          stroke="var(--ambre)"
                          strokeWidth="0.4"
                        />
                      )}
                    </g>
                  )
                })}
              </svg>

              {/* Nodes Layer */}
              {visibleNodes.map((node) => {
                const coords = getNodeCoords(node)
                const isSelected = node.id === selectedNode?.id
                const isNeighbor = connectedIds.has(node.id)
                const isCirculaire = node.rank === 5
                const isUnresolved = node.status === 'unresolved'

                return (
                  <button
                    key={node.id}
                    type="button"
                    onClick={() => setSelectedNodeId(node.id)}
                    onDoubleClick={() => setLimitTo9011(false)}
                    style={{
                      insetInlineStart: `${coords.x}%`,
                      top: `${coords.y}%`,
                      borderColor: `var(--rank-${node.rank})`,
                    }}
                    className={`absolute -translate-x-1/2 -translate-y-1/2 px-3 py-1.5 rounded-[8px] bg-[var(--raised)] text-[12.5px] transition-all cursor-pointer ${
                      isCirculaire || isUnresolved ? 'border-2 border-dashed' : 'border-2'
                    } ${
                      isSelected
                        ? 'ring-3 ring-[var(--accent-wash)] scale-105 z-20 font-semibold text-[var(--text-1)]'
                        : isNeighbor
                          ? 'z-10 text-[var(--text-1)]'
                          : 'opacity-30 text-[var(--text-3)]'
                    }`}
                  >
                    <div className="flex items-center gap-1.5 whitespace-nowrap">
                      <RankDot rank={node.rank} />
                      <span>{localize(node.label)}</span>
                    </div>
                    <div className="text-[10px] text-[var(--text-3)] tabular-nums">
                      {node.date} · {node.articles} art.
                    </div>
                  </button>
                )
              })}
            </div>

            {/* Hovered Edge Evidence Snippet Card */}
            {hoveredEdge && (
              <div
                className="absolute bottom-10 start-4 z-30 max-w-md p-3 rounded-[10px] bg-[var(--raised)] border border-[var(--hairline)] text-[12.5px] space-y-1"
                style={{ boxShadow: 'var(--float-shadow)' }}
              >
                <div className="flex items-center justify-between gap-3">
                  <span className="font-mono-code font-semibold text-[var(--accent)]">
                    {t('graph.relationPrefix')} : {hoveredEdge.type}
                  </span>
                  <span className="text-[var(--text-3)]">
                    {t('graph.effectPrefix')} : {hoveredEdge.date}
                  </span>
                </div>
                <p className="font-serif-law text-[var(--text-1)]" lang="fr">
                  {localize(hoveredEdge.snippet)}
                </p>
              </div>
            )}

            {/* Horizontal Axis Timeline Footer */}
            <div className="absolute bottom-1.5 inset-x-6 flex justify-between text-[11px] font-serif-law text-[var(--text-3)] tabular-nums pointer-events-none">
              <span>1989</span>
              <span>1990</span>
              <span>1993</span>
              <span>1998</span>
              <span>2004</span>
              <span>2006 → {t('common.today')}</span>
            </div>
          </div>

          {/* Detail Card on the right — status badge in normal flex-wrap header flow, never overlapping title (Sec. 4.3) */}
          <div className="lg:col-span-4 rounded-[16px] bg-[var(--raised)] border border-[var(--hairline)] p-5 space-y-4">
            {selectedNode && (
              <>
                <div className="space-y-2 pb-3 border-b border-[var(--hairline)]">
                  <div className="flex items-center justify-between gap-2 flex-wrap">
                    <div className="inline-flex items-center gap-2">
                      <RankDot rank={selectedNode.rank} />
                      <span className="small-caps-label">
                        {t('graph.rankPrefix')} {selectedNode.rank}
                      </span>
                    </div>
                    <StatusPill
                      status={
                        selectedNode.status === 'unresolved'
                          ? 'a_relire'
                          : selectedNode.status
                      }
                      label={
                        selectedNode.status === 'unresolved'
                          ? t('graph.unknownTarget')
                          : undefined
                      }
                    />
                  </div>
                  <h2 className="font-serif-law text-[22px] leading-[28px] text-[var(--text-1)] break-words">
                    {localize(selectedNode.label)}
                  </h2>
                  <div className="text-[12.5px] text-[var(--text-3)] tabular-nums">
                    {t('graph.pubYear')} : {selectedNode.date} · {selectedNode.articles}{' '}
                    {t('graph.articlesCount')}
                  </div>
                </div>

                <div className="space-y-2">
                  <div className="small-caps-label">{t('graph.connectedRelations')}</div>
                  {allEdges
                    .filter(
                      (e) =>
                        e.source === selectedNode.id || e.target === selectedNode.id
                    )
                    .map((rel) => (
                      <div
                        key={rel.id}
                        className="p-3 rounded-[10px] bg-[var(--sunken)] border border-[var(--hairline)] text-[12.5px] space-y-1"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-mono-code font-semibold text-[var(--ardoise)]">
                            {rel.type}
                          </span>
                          <span className="inline-flex items-center gap-1 text-[11px] text-[var(--text-3)]">
                            <Icon name="seal-verified" size={11} filled={rel.validated} />
                            <span>
                              {rel.validated
                                ? t('graph.validated')
                                : t('graph.toReview')}
                            </span>
                          </span>
                        </div>
                        <p className="font-serif-law text-[var(--text-2)]" lang="fr">
                          {localize(rel.snippet)}
                        </p>
                      </div>
                    ))}
                </div>

                <button
                  type="button"
                  onClick={() => onOpenBibliotheque && onOpenBibliotheque()}
                  className="btn-primary w-full h-9 text-[13px]"
                >
                  {t('graph.openInLibrary')}
                </button>
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
