import { useState } from 'react'
import { Icon } from '../primitives/Icons'
import { RankDot, EntityChip, StatusPill } from '../primitives/Primitives'

const RANK_BANDS = [
  { rank: 1, label: 'CONSTITUTION', yPct: 12 },
  { rank: 2, label: 'LOI · ORDONNANCE', yPct: 31 },
  { rank: 3, label: 'DÉCRET', yPct: 52 },
  { rank: 4, label: 'ARRÊTÉ', yPct: 72 },
  { rank: 5, label: 'CIRCULAIRE (INTERPRÉTATION)', yPct: 89 },
]

// @feature F6.4  GraphePage - ranked constellation graph (vertical=norm rank, horizontal=publication date) with edge form semantics (W3, UC5)
// @tests   frontend/tests/GraphePage.test.jsx
// @demo    npm run dev
export function GraphePage({ graphData, onOpenBibliotheque }) {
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

  const selectedNode = allNodes.find((n) => n.id === selectedNodeId) || visibleNodes[0]

  /* Compute direct neighbors of selectedNode so non-neighbors recede to 25% (§13) */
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

  const toggleRelType = (t) => {
    setSelectedRelTypes((prev) =>
      prev.includes(t) ? prev.filter((x) => x !== t) : [...prev, t]
    )
  }

  return (
    <div className="flex-1 flex flex-col min-h-0 p-6 max-w-[1360px] mx-auto w-full space-y-4">
      {/* Header */}
      <div className="flex items-end justify-between gap-4 flex-wrap">
        <div>
          <h1 className="font-serif-law text-[28px] leading-[34px] text-[var(--text-1)]">
            Graphe des textes et hiérarchie des normes
          </h1>
          <p className="text-[14px] text-[var(--text-2)]">
            Axe vertical&nbsp;: rang de norme (Constitution → Circulaire) · Axe horizontal&nbsp;: date de publication.
          </p>
        </div>

        {/* Dense-graph rule toggle (§13) */}
        <div className="flex items-center gap-2 text-[13px]">
          <span className="text-[var(--text-3)]">
            {limitTo9011
              ? 'Vue limitée à la loi 90-11 et ses voisins'
              : 'Ensemble du graphe affiché (incluant E07 cible inconnue)'}
          </span>
          <button
            type="button"
            onClick={() => setLimitTo9011((v) => !v)}
            className="px-3 py-1 rounded-full bg-[var(--raised)] hover:bg-[var(--hover-wash)] border border-[var(--hairline)] font-medium text-[var(--accent)] cursor-pointer"
          >
            {limitTo9011 ? 'Afficher tout' : 'Limiter à la loi 90-11'}
          </button>
        </div>
      </div>

      {/* Floating Filter Bar (§13) */}
      <div className="rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-3 flex items-center justify-between gap-3 flex-wrap">
        {/* Rank pills */}
        <div className="flex items-center gap-1.5 flex-wrap">
          <span className="small-caps-label me-1">RANGS :</span>
          {[1, 2, 3, 4, 5].map((r) => {
            const active = selectedRanks.includes(r)
            return (
              <button
                key={r}
                type="button"
                onClick={() => toggleRank(r)}
                className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[12px] border cursor-pointer ${
                  active
                    ? 'bg-[var(--sunken)] text-[var(--text-1)] border-[var(--text-3)] font-medium'
                    : 'bg-transparent text-[var(--text-3)] border-[var(--hairline)] opacity-55'
                }`}
              >
                <RankDot rank={r} />
                <span>Rang {r}</span>
              </button>
            )
          })}
        </div>

        {/* Relation-type toggles with edge form cues */}
        <div className="flex items-center gap-1.5 flex-wrap">
          <span className="small-caps-label me-1">RELATIONS :</span>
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
                className={`px-2.5 py-1 rounded-full text-[12px] font-mono-code border cursor-pointer ${
                  active
                    ? 'bg-[var(--sunken)] text-[var(--text-1)] border-[var(--text-3)]'
                    : 'bg-transparent text-[var(--text-3)] border-[var(--hairline)] opacity-55'
                }`}
              >
                {rt.label}
              </button>
            )
          })}
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setShowLegend((v) => !v)}
            className="px-2.5 py-1 rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)] text-[12px] text-[var(--text-2)] hover:text-[var(--text-1)] cursor-pointer"
          >
            Légende
          </button>
          <button
            type="button"
            onClick={() => {
              setSelectedRanks([1, 2, 3, 4, 5])
              setSelectedRelTypes(['modifie', 'abroge', 'complete', 'applique', 'cite'])
              setLimitTo9011(false)
            }}
            className="text-[12px] text-[var(--text-3)] hover:text-[var(--text-1)] underline cursor-pointer"
          >
            Réinitialiser
          </button>
        </div>
      </div>

      {/* Collapsible Legend Popover */}
      {showLegend && (
        <div className="rounded-[12px] bg-[var(--sunken)] border border-[var(--hairline)] p-3.5 text-[12.5px] grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div>
            <div className="small-caps-label mb-1">FORMES DES ARÊTES (SANS COULEUR SEULE)</div>
            <div>• <strong>modifie</strong> : trait plein + flèche</div>
            <div>• <strong>abroge</strong> : trait plein + barre perpendiculaire ┫</div>
            <div>• <strong>complète</strong> : trait plein + signe ⊕</div>
          </div>
          <div>
            <div className="small-caps-label mb-1">SUITE DES ARÊTES</div>
            <div>• <strong>applique</strong> : tirets + flèche</div>
            <div>• <strong>cite</strong> : pointillés fins sans flèche</div>
          </div>
          <div>
            <div className="small-caps-label mb-1">ÉTATS DE VALIDATION</div>
            <div>• <strong>Sceau creux au milieu</strong> : relation non validée</div>
            <div>• <strong>Nœud fantôme « texte inconnu »</strong> : cible non résolue (E07)</div>
          </div>
        </div>
      )}

      {/* Main Constellation Canvas + Detail Drawer (§13) */}
      <div className="flex-1 grid grid-cols-1 lg:grid-cols-12 gap-4 min-h-[480px]">
        {/* Ranked Band Constellation SVG */}
        <div className="lg:col-span-8 relative rounded-[16px] bg-[var(--raised)] border border-[var(--hairline)] overflow-hidden min-h-[460px]">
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
              <span className="text-[11px] text-[var(--text-3)]">Rang {band.rank}</span>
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
                <circle cx="5" cy="5" r="4" fill="var(--raised)" stroke="var(--accent)" strokeWidth="1.2" />
                <path d="M 5 2.5 V 7.5 M 2.5 5 H 7.5" stroke="var(--accent)" strokeWidth="1.2" />
              </marker>
            </defs>

            {visibleEdges.map((edge) => {
              const sNode = visibleNodes.find((n) => n.id === edge.source)
              const tNode = visibleNodes.find((n) => n.id === edge.target)
              if (!sNode || !tNode) return null
              const s = getNodeCoords(sNode)
              const t = getNodeCoords(tNode)
              const midX = (s.x + t.x) / 2
              const midY = (s.y + t.y) / 2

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
                    x2={t.x}
                    y2={t.y}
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

          {/* Nodes Layer (rounded rectangles, never circles, §13) */}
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
                  <span>{node.label}</span>
                </div>
                <div className="text-[10px] text-[var(--text-3)] tabular-nums">
                  {node.date} · {node.articles} art.
                </div>
              </button>
            )
          })}

          {/* Hovered Edge Evidence Snippet Card (§13) */}
          {hoveredEdge && (
            <div
              className="absolute bottom-10 start-4 z-30 max-w-md p-3 rounded-[10px] bg-[var(--raised)] border border-[var(--hairline)] text-[12.5px] space-y-1"
              style={{ boxShadow: 'var(--float-shadow)' }}
            >
              <div className="flex items-center justify-between gap-3">
                <span className="font-mono-code font-semibold text-[var(--accent)]">
                  Relation : {hoveredEdge.type}
                </span>
                <span className="text-[var(--text-3)]">Effet : {hoveredEdge.date}</span>
              </div>
              <p className="font-serif-law text-[var(--text-1)]">{hoveredEdge.snippet}</p>
            </div>
          )}

          {/* Horizontal Axis Timeline Footer */}
          <div className="absolute bottom-1.5 inset-x-6 flex justify-between text-[11px] font-serif-law text-[var(--text-3)] tabular-nums pointer-events-none">
            <span>1989</span>
            <span>1990</span>
            <span>1993</span>
            <span>1998</span>
            <span>2004</span>
            <span>2006 → Aujourd&apos;hui</span>
          </div>
        </div>

        {/* Detail Drawer at the end (§13) */}
        <div className="lg:col-span-4 rounded-[16px] bg-[var(--raised)] border border-[var(--hairline)] p-5 space-y-4">
          {selectedNode && (
            <>
              <div className="space-y-1.5 pb-3 border-b border-[var(--hairline)]">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <RankDot rank={selectedNode.rank} />
                    <span className="small-caps-label">RANG {selectedNode.rank}</span>
                  </div>
                  <StatusPill
                    status={
                      selectedNode.status === 'unresolved'
                        ? 'a_relire'
                        : selectedNode.status
                    }
                    label={
                      selectedNode.status === 'unresolved'
                        ? 'Cible inconnue (E07)'
                        : undefined
                    }
                  />
                </div>
                <h2 className="font-serif-law text-[22px] text-[var(--text-1)]">
                  {selectedNode.label}
                </h2>
                <div className="text-[12.5px] text-[var(--text-3)] tabular-nums">
                  Année de publication : {selectedNode.date} · {selectedNode.articles} article(s)
                </div>
              </div>

              <div className="space-y-2">
                <div className="small-caps-label">RELATIONS CONNECTÉES</div>
                {allEdges
                  .filter(
                    (e) => e.source === selectedNode.id || e.target === selectedNode.id
                  )
                  .map((rel) => (
                    <div
                      key={rel.id}
                      className="p-3 rounded-[10px] bg-[var(--sunken)] border border-[var(--hairline)] text-[12.5px] space-y-1"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-mono-code font-semibold text-[var(--ardoise)]">
                          {rel.type}
                        </span>
                        <span className="inline-flex items-center gap-1 text-[11px] text-[var(--text-3)]">
                          <Icon name="seal-verified" size={11} filled={rel.validated} />
                          <span>{rel.validated ? 'validée' : 'à relire'}</span>
                        </span>
                      </div>
                      <p className="font-serif-law text-[var(--text-2)]">{rel.snippet}</p>
                    </div>
                  ))}
              </div>

              <button
                type="button"
                onClick={() => onOpenBibliotheque && onOpenBibliotheque()}
                className="w-full h-9 rounded-[8px] bg-[var(--text-1)] text-[var(--canvas)] text-[13px] font-medium hover:opacity-90 cursor-pointer"
              >
                Ouvrir dans la Bibliothèque →
              </button>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
