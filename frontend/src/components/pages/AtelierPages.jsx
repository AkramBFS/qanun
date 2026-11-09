import { useState, useEffect, useCallback } from 'react'
import { motion } from 'framer-motion'
import { Icon } from '../primitives/Icons'
import {
  EntityChip,
  StatusPill,
  JuriCard,
  SignatureScrollPane,
} from '../primitives/Primitives'
import { formatFr } from '../../i18n/fr'

// @feature F1.1  CollectePage - Operator ingestion and structuring workspace with run cards, E01-E07 pills, relevance band, and robots.txt registry (§14)
// @tests   frontend/tests/AtelierPages.test.jsx
// @demo    npm run dev
export function CollectePage({ collecteData, onOpenRevue }) {
  const [expandedRun, setExpandedRun] = useState(true)
  const [logFilter, setLogFilter] = useState('all')
  const [autoFollow, setAutoFollow] = useState(true)
  const [simulatingRun, setSimulatingRun] = useState(false)

  const run = collecteData?.runs?.[0]
  const band = collecteData?.relevance_band || { haute: 14, limite: 4, basse: 19 }
  const totalBand = (band.haute || 1) + (band.limite || 1) + (band.basse || 1)

  const triggerSimulatedRun = () => {
    setSimulatingRun(true)
    setTimeout(() => setSimulatingRun(false), 1200)
  }

  const filteredLogs = (run?.logs || []).filter((l) => {
    if (logFilter === 'all') return true
    return l.level === logFilter
  })

  return (
    <SignatureScrollPane className="p-6 max-w-[1280px] mx-auto w-full space-y-6">
      {/* Page Header (§14) */}
      <div className="flex items-end justify-between gap-4 flex-wrap pb-4 border-b border-[var(--hairline)]">
        <div>
          <div className="small-caps-label mb-1">ATELIER OPÉRATEUR (UC6, UC7)</div>
          <h1 className="font-serif-law text-[28px] leading-[34px] text-[var(--text-1)]">
            Collecte et structuration du Journal officiel
          </h1>
          <p className="text-[14px] text-[var(--text-2)] mt-0.5">
            {formatFr('Relancer est sans risque : les doublons sont ignorés (empreinte SHA-256, E04).')}
          </p>
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          <span className="px-3 py-1.5 rounded-full bg-[var(--sunken)] border border-[var(--hairline)] text-[12.5px] font-mono-code text-[var(--text-2)] tabular-nums">
            appels au modèle utilisés : {collecteData?.model_calls_used ?? 4}
          </span>
          <button
            type="button"
            onClick={triggerSimulatedRun}
            className="h-9 px-3 rounded-[8px] bg-[var(--raised)] hover:bg-[var(--hover-wash)] border border-[var(--hairline)] text-[13px] text-[var(--text-1)] cursor-pointer"
          >
            Reprendre les échecs
          </button>
          <button
            type="button"
            onClick={triggerSimulatedRun}
            className="h-9 px-3 rounded-[8px] bg-[var(--raised)] hover:bg-[var(--hover-wash)] border border-[var(--hairline)] text-[13px] text-[var(--text-1)] cursor-pointer"
          >
            Réindexer les versions modifiées
          </button>
          <button
            type="button"
            onClick={triggerSimulatedRun}
            className="h-9 px-4 rounded-[8px] bg-[var(--text-1)] text-[var(--canvas)] text-[13.5px] font-medium hover:opacity-90 inline-flex items-center gap-2 cursor-pointer"
          >
            <Icon name="collect" size={16} />
            <span>{simulatingRun ? 'Collecte en cours…' : 'Lancer la collecte'}</span>
          </button>
        </div>
      </div>

      {/* Run Card using shared card anatomy + "A travaillé" collapsible (§14) */}
      {run && (
        <JuriCard
          icon="collect"
          label={`EXÉCUTION ${run.id} · ${run.start_time}`}
          actions={
            <button
              type="button"
              onClick={() => setExpandedRun((v) => !v)}
              className="inline-flex items-center gap-1.5 text-[13px] text-[var(--text-2)] hover:text-[var(--text-1)] cursor-pointer"
            >
              <Icon
                name="chevron-down"
                size={14}
                className={`transition-transform ${expandedRun ? 'rotate-180' : ''}`}
              />
              <span>A travaillé {run.duration}</span>
            </button>
          }
          footer={
            <span>
              Résumé : {formatFr(run.summary)} · 1 élément envoyé vers la file de Revue
            </span>
          }
        >
          <div className="space-y-5">
            {/* Level-1 / Level-2 groups inside the run */}
            {expandedRun && (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-2.5">
                {(run.groups || []).map((g) => {
                  const isModel = g.actor === 'model'
                  return (
                    <div
                      key={g.stage}
                      className="p-3 rounded-[10px] bg-[var(--sunken)] border border-[var(--hairline)] space-y-1"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-[13px] text-[var(--text-1)]">
                          {g.stage}
                        </span>
                        <span
                          className={`inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-[10.5px] font-medium ${
                            isModel
                              ? 'bg-[var(--ambre-wash)] text-[var(--ambre)]'
                              : 'bg-[var(--raised)] text-[var(--accent)]'
                          }`}
                        >
                          <Icon name={isModel ? 'actor-model' : 'actor-code'} size={11} />
                          <span>{isModel ? 'Modèle' : 'Code'}</span>
                        </span>
                      </div>
                      <div className="font-mono-code text-[11px] text-[var(--text-3)]">
                        {g.code_tag}
                      </div>
                      <p className="text-[12.5px] text-[var(--text-2)]">{formatFr(g.summary)}</p>
                    </div>
                  )
                })}
              </div>
            )}

            {/* Per-item rows with 6-dot mini stepper and status pills (E01-E07) */}
            <div className="space-y-2">
              <div className="small-caps-label">TRAITEMENT PAR NUMÉRO DU JOURNAL OFFICIEL</div>
              <div className="rounded-[10px] border border-[var(--hairline)] divide-y divide-[var(--hairline)]">
                {(run.items || []).map((item) => (
                  <div
                    key={item.id}
                    className="p-3 flex items-center justify-between gap-3 flex-wrap text-[13.5px]"
                  >
                    <span className="font-medium text-[var(--text-1)]">{item.title}</span>

                    <div className="flex items-center gap-4">
                      {/* 6-dot mini stepper */}
                      <div
                        className="flex items-center gap-1"
                        title={`${item.steps_done}/${item.steps_total} étapes franchies`}
                      >
                        {Array.from({ length: item.steps_total || 6 }).map((_, idx) => (
                          <span
                            key={idx}
                            className={`w-2 h-2 rounded-full ${
                              idx < item.steps_done
                                ? 'bg-[var(--accent)]'
                                : 'bg-[var(--sunken)] border border-[var(--hairline)]'
                            }`}
                          />
                        ))}
                      </div>

                      <div
                        onClick={() => {
                          if (item.status === 'a_relire' && onOpenRevue) onOpenRevue()
                        }}
                        className={item.status === 'a_relire' ? 'cursor-pointer' : ''}
                      >
                        <StatusPill status={item.status} label={item.label} />
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </JuriCard>
      )}

      {/* Relevance filter band + Sources registry side by side */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Stacked relevance filter band (§14) */}
        <JuriCard
          icon="under-hood"
          label="FILTRE DE PERTINENCE (F1.5)"
          className="lg:col-span-5"
        >
          <div className="space-y-3">
            <div className="h-4 w-full rounded-full overflow-hidden flex border border-[var(--hairline)]">
              <div
                style={{ width: `${(band.haute / totalBand) * 100}%` }}
                className="bg-[var(--accent)] h-full"
                title={`Pertinence haute : ${band.haute}`}
              />
              <div
                style={{ width: `${(band.limite / totalBand) * 100}%` }}
                className="bg-[var(--ambre)] h-full"
                title={`Cas limites arbitrés par le modèle : ${band.limite}`}
              />
              <div
                style={{ width: `${(band.basse / totalBand) * 100}%` }}
                className="bg-[var(--sunken)] h-full"
                title={`Hors sujet écartés : ${band.basse}`}
              />
            </div>

            <div className="space-y-1.5 text-[13px]">
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-2 text-[var(--text-2)]">
                  <span className="w-2.5 h-2.5 rounded-full bg-[var(--accent)]" />
                  <span>Haute (mots-clés directs — Code)</span>
                </span>
                <span className="font-medium tabular-nums">{band.haute} textes</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-2 text-[var(--ambre)]">
                  <Icon name="actor-model" size={13} />
                  <span>Zone limite (arbitrée par le Modèle · en cache)</span>
                </span>
                <span className="font-medium tabular-nums">{band.limite} textes</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-2 text-[var(--text-3)]">
                  <span className="w-2.5 h-2.5 rounded-full bg-[var(--text-3)]" />
                  <span>Basse (écartés par le Code)</span>
                </span>
                <span className="font-medium tabular-nums">{band.basse} textes</span>
              </div>
            </div>
          </div>
        </JuriCard>

        {/* Sources Registry table with robots.txt lock (E02) */}
        <JuriCard
          icon="lock"
          label="REGISTRE DES SOURCES ET RESPECT DE ROBOTS.TXT (F1.1)"
          className="lg:col-span-7"
        >
          <div className="juri-scroll overflow-x-auto">
            <table className="w-full text-start border-collapse text-[13px]">
              <thead>
                <tr className="border-b border-[var(--hairline)]">
                  <th className="py-2 pe-3 small-caps-label text-start">SOURCE</th>
                  <th className="py-2 px-3 small-caps-label text-start">LICENCE</th>
                  <th className="py-2 px-3 small-caps-label text-start">VERDICT ROBOTS.TXT</th>
                  <th className="py-2 ps-3 small-caps-label text-end">STATUT</th>
                </tr>
              </thead>
              <tbody>
                {(collecteData?.sources_registry || []).map((src, i) => (
                  <tr key={i} className="h-[42px] border-b border-[var(--hairline)]">
                    <td className="py-2 pe-3 font-medium text-[var(--text-1)]">{src.source}</td>
                    <td className="py-2 px-3 text-[var(--text-2)]">{src.licence}</td>
                    <td className="py-2 px-3">
                      <StatusPill
                        status={src.robots_verdict === 'bloque' ? 'bloque' : 'conforme'}
                        label={src.robots_label}
                      />
                    </td>
                    <td className="py-2 ps-3 text-end text-[var(--text-3)]">{src.last_status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </JuriCard>
      </div>

      {/* Live Journal Log Drawer (§14) */}
      <div className="rounded-[12px] bg-[var(--sunken)] border border-[var(--hairline)] p-4 space-y-3">
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <div className="flex items-center gap-2">
            <span className="small-caps-label">JOURNAL D&apos;INGESTION EN DIRECT</span>
            <div className="inline-flex rounded-[6px] p-0.5 bg-[var(--raised)] border border-[var(--hairline)] text-[11.5px]">
              {[
                { id: 'all', label: 'Tout' },
                { id: 'info', label: 'Info' },
                { id: 'warn', label: 'Avertissements' },
                { id: 'error', label: 'Erreurs' },
              ].map((f) => (
                <button
                  key={f.id}
                  type="button"
                  onClick={() => setLogFilter(f.id)}
                  className={`px-2 py-0.5 rounded-[4px] cursor-pointer ${
                    logFilter === f.id
                      ? 'bg-[var(--sunken)] text-[var(--text-1)] font-medium'
                      : 'text-[var(--text-3)]'
                  }`}
                >
                  {f.label}
                </button>
              ))}
            </div>
          </div>

          <button
            type="button"
            onClick={() => setAutoFollow((v) => !v)}
            className={`text-[12px] px-2.5 py-0.5 rounded-full border cursor-pointer ${
              autoFollow
                ? 'bg-[var(--accent-wash)] text-[var(--accent)] border-[var(--accent-border)]'
                : 'text-[var(--text-3)] border-[var(--hairline)]'
            }`}
          >
            Suivre : {autoFollow ? 'actif' : 'pause'}
          </button>
        </div>

        <div className="space-y-1 font-mono-code text-[12px] max-h-48 juri-scroll overflow-y-auto p-2 rounded-[8px] bg-[var(--raised)] border border-[var(--hairline)]">
          {filteredLogs.map((l, idx) => (
            <div key={idx} className="flex items-start gap-2.5">
              <span className="text-[var(--text-3)] tabular-nums shrink-0">{l.time}</span>
              <span
                className={`uppercase text-[10.5px] font-semibold w-12 shrink-0 ${
                  l.level === 'error'
                    ? 'text-[var(--rouille)]'
                    : l.level === 'warn'
                      ? 'text-[var(--ambre)]'
                      : 'text-[var(--accent)]'
                }`}
              >
                {l.level}
              </span>
              <span className="text-[var(--text-1)]">{formatFr(l.msg)}</span>
            </div>
          ))}
        </div>
      </div>
    </SignatureScrollPane>
  )
}

// @feature F2.6  RevuePage - Legal reviewer triage workspace with source/extraction side-by-side, keyboard J/K/A/E/R/S, and stamp animation (§15)
// @tests   frontend/tests/AtelierPages.test.jsx
// @demo    npm run dev
export function RevuePage({ revueData }) {
  const allItems = revueData?.items || []
  const [categoryFilter, setCategoryFilter] = useState('all')
  const [selectedIdx, setSelectedIdx] = useState(0)
  const [decisions, setDecisions] = useState({})
  const [reviewerName, setReviewerName] = useState('‹Membre-Équipe-M1›')
  const [editMode, setEditMode] = useState(false)
  const [showRawJson, setShowRawJson] = useState(false)
  const [justStamped, setJustStamped] = useState(false)
  const [relTypeOverride, setRelTypeOverride] = useState('modifie')

  const filteredItems = allItems.filter((item) => {
    if (categoryFilter !== 'all' && item.category !== categoryFilter) return false
    return true
  })

  const currentItem = filteredItems[selectedIdx] || filteredItems[0]

  const recordDecision = useCallback(
    (action) => {
      if (!currentItem) return
      if (action === 'accept') {
        setJustStamped(true)
        setTimeout(() => setJustStamped(false), 450)
      }
      setDecisions((prev) => ({ ...prev, [currentItem.id]: action }))
      setEditMode(false)
      if (selectedIdx < filteredItems.length - 1) {
        setTimeout(
          () => setSelectedIdx((i) => Math.min(filteredItems.length - 1, i + 1)),
          220
        )
      }
    },
    [currentItem, filteredItems.length, selectedIdx]
  )

  /* Keyboard shortcuts J/K to move, A/E/R/S for review actions (§15) */
  useEffect(() => {
    const onKey = (e) => {
      const tag = document.activeElement?.tagName?.toLowerCase()
      if (tag === 'input' || tag === 'textarea') return
      if (e.key === 'j' || e.key === 'J') {
        setSelectedIdx((i) => Math.min(filteredItems.length - 1, i + 1))
      } else if (e.key === 'k' || e.key === 'K') {
        setSelectedIdx((i) => Math.max(0, i - 1))
      } else if (e.key === 'a' || e.key === 'A') {
        recordDecision('accept')
      } else if (e.key === 'e' || e.key === 'E') {
        setEditMode((v) => !v)
      } else if (e.key === 'r' || e.key === 'R') {
        recordDecision('reject')
      } else if (e.key === 's' || e.key === 'S') {
        recordDecision('skip')
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [filteredItems.length, recordDecision])

  return (
    <SignatureScrollPane className="p-6 max-w-[1320px] mx-auto w-full space-y-5">
      {/* Header + 4 Category Progress Bars (§15) */}
      <div className="flex items-end justify-between gap-4 flex-wrap pb-4 border-b border-[var(--hairline)]">
        <div>
          <div className="small-caps-label mb-1">ATELIER DE RELECTURE HUMAINE (UC8, F2.6)</div>
          <h1 className="font-serif-law text-[28px] leading-[34px] text-[var(--text-1)]">
            File de validation des extractions
          </h1>
          <p className="text-[14px] text-[var(--text-2)]">
            Vérifiez chaque relation, fiche de règle ou frontière face au texte source du Journal officiel.
          </p>
        </div>

        <div className="flex items-center gap-2 text-[13px]">
          <span className="text-[var(--text-3)]">Relecteur&nbsp;:</span>
          <input
            type="text"
            value={reviewerName}
            onChange={(e) => setReviewerName(e.target.value)}
            aria-label="Nom du relecteur"
            className="h-8 px-2.5 rounded-[8px] bg-[var(--raised)] border border-[var(--hairline)] text-[13px] text-[var(--text-1)] font-medium w-44"
          />
        </div>
      </div>

      {/* Category Progress Overview Bars (clickable filters, §15) */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        {(revueData?.categories || []).map((cat) => {
          const active = categoryFilter === cat.id
          return (
            <button
              key={cat.id}
              type="button"
              onClick={() => {
                setCategoryFilter(active ? 'all' : cat.id)
                setSelectedIdx(0)
              }}
              className={`p-3.5 rounded-[12px] border text-start transition-colors cursor-pointer space-y-2 ${
                active
                  ? 'bg-[var(--raised)] border-[var(--accent-border)] ring-2 ring-[var(--accent-wash)]'
                  : 'bg-[var(--raised)] border-[var(--hairline)] hover:bg-[var(--hover-wash)]'
              }`}
            >
              <div className="flex items-center justify-between text-[13px]">
                <span className="font-medium text-[var(--text-1)]">{cat.label}</span>
                <span className="text-[12px] text-[var(--accent)] font-mono-code tabular-nums">
                  {cat.validated_pct}&nbsp;% validé
                </span>
              </div>
              <div className="h-1.5 w-full rounded-full bg-[var(--sunken)] overflow-hidden">
                <div
                  className="h-full bg-[var(--accent)] rounded-full"
                  style={{ width: `${cat.validated_pct}%` }}
                />
              </div>
            </button>
          )
        })}
      </div>

      {/* Main Triage Workspace: Queue on start side, Source vs Extraction side-by-side in main area (§15) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        {/* Queue list */}
        <div className="lg:col-span-4 rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-3 space-y-2">
          <div className="flex items-center justify-between px-1">
            <span className="small-caps-label">FILE D&apos;ATTENTE ({filteredItems.length})</span>
            <span className="text-[11px] font-mono-code text-[var(--text-3)]">J / K pour naviguer</span>
          </div>

          {filteredItems.map((it, idx) => {
            const isSelected = it.id === currentItem?.id
            const status = decisions[it.id]
            return (
              <button
                key={it.id}
                type="button"
                onClick={() => setSelectedIdx(idx)}
                className={`w-full p-3 rounded-[10px] text-start border transition-colors cursor-pointer space-y-1 ${
                  isSelected
                    ? 'bg-[var(--sunken)] border-[var(--text-3)]'
                    : 'bg-transparent border-transparent hover:bg-[var(--hover-wash)]'
                }`}
              >
                <div className="flex items-center justify-between gap-2 text-[12px]">
                  <span className="font-semibold text-[var(--accent)]">{it.type_label}</span>
                  <div className="flex items-center gap-1.5">
                    {status === 'accept' && (
                      <span className="text-[var(--accent)] font-medium inline-flex items-center gap-1">
                        <Icon name="seal-verified" size={12} filled /> Validé
                      </span>
                    )}
                    {status === 'reject' && (
                      <span className="text-[var(--rouille)] font-medium">Rejeté</span>
                    )}
                    <span className="text-[var(--text-3)] tabular-nums">{it.age}</span>
                  </div>
                </div>
                <div className="text-[13.5px] font-medium text-[var(--text-1)] truncate">
                  {it.summary}
                </div>
                <div className="text-[11.5px] text-[var(--text-3)]">{it.confidence}</div>
              </button>
            )
          })}
        </div>

        {/* Working area: Source on left, Extraction on right, always side-by-side (§15) */}
        <div className="lg:col-span-8 space-y-4">
          {currentItem ? (
            <>
              {/* Concurrent edit warning notice (E24, §15) */}
              {currentItem.concurrent_warning && (
                <div className="rounded-[10px] bg-[var(--ambre-wash)] border border-[var(--ambre-border)] px-3.5 py-2.5 flex items-center gap-2 text-[13px] text-[var(--ambre)]">
                  <Icon name="warning" size={16} />
                  <span>{formatFr(currentItem.concurrent_warning)}</span>
                </div>
              )}

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {/* Left: Source Page Excerpt */}
                <JuriCard
                  icon="source-page"
                  label="1 · TEXTE SOURCE OFFICIEL (JORADP)"
                  footer={<span>{currentItem.source_meta}</span>}
                >
                  <p className="font-serif-law text-[16.5px] leading-[27px] text-[var(--text-1)] bg-[var(--accent-wash-subtle)] p-3 rounded-[8px] border-s-2 border-[var(--accent)]">
                    {currentItem.source_excerpt}
                  </p>
                </JuriCard>

                {/* Right: Extraction to Validate */}
                <JuriCard
                  icon="review"
                  label={`2 · EXTRACTION PROPOSÉE (${currentItem.type_label.toUpperCase()})`}
                  actions={
                    justStamped || decisions[currentItem.id] === 'accept' ? (
                      <motion.span
                        initial={{ scale: 1.15 }}
                        animate={{ scale: 1 }}
                        className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-[var(--accent-wash)] text-[var(--accent)] text-[11.5px] font-medium"
                      >
                        <Icon name="seal-verified" size={13} filled />
                        <span>validé par {reviewerName}</span>
                      </motion.span>
                    ) : (
                      <span className="inline-flex items-center gap-1 text-[11.5px] text-[var(--text-3)]">
                        <Icon name="seal-verified" size={13} filled={false} />
                        <span>non validé</span>
                      </span>
                    )
                  }
                >
                  {/* Case A: Relation review */}
                  {currentItem.relation_data && (
                    <div className="space-y-3 text-[14px]">
                      <div className="p-3 rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)] leading-relaxed">
                        <EntityChip
                          variant="texte"
                          rank={2}
                          label={currentItem.relation_data.source_text}
                        />{' '}
                        <strong className="text-[var(--accent)] mx-1">
                          {relTypeOverride || currentItem.relation_data.relation_type}
                        </strong>{' '}
                        <EntityChip
                          variant="article"
                          label={currentItem.relation_data.target_article}
                        />
                        , effet le{' '}
                        <EntityChip
                          variant="date"
                          label={currentItem.relation_data.effective_date}
                        />
                      </div>

                      <div className="space-y-1">
                        <span className="text-[12px] text-[var(--text-3)]">
                          Type de relation (modifiable)&nbsp;:
                        </span>
                        <div className="flex items-center gap-1 flex-wrap">
                          {['modifie', 'abroge', 'complète', 'applique', 'cite'].map((t) => (
                            <button
                              key={t}
                              type="button"
                              onClick={() => setRelTypeOverride(t)}
                              className={`px-2.5 py-1 rounded-[6px] text-[12px] font-mono-code border cursor-pointer ${
                                relTypeOverride === t
                                  ? 'bg-[var(--raised)] text-[var(--accent)] border-[var(--accent-border)] font-semibold'
                                  : 'bg-[var(--sunken)] text-[var(--text-2)] border-[var(--hairline)]'
                              }`}
                            >
                              {t}
                            </button>
                          ))}
                        </div>
                      </div>

                      <div className="text-[12px] text-[var(--text-3)]">
                        Note date d&apos;effet : {currentItem.relation_data.effective_date_note}
                      </div>
                    </div>
                  )}

                  {/* Case B: Rule card review */}
                  {currentItem.rule_data && (
                    <div className="space-y-3">
                      <div className="px-2.5 py-1.5 rounded-[8px] bg-[var(--ambre-wash)] border border-[var(--ambre-border)] text-[12px] text-[var(--ambre)] flex items-center gap-1.5">
                        <Icon name="actor-model" size={14} />
                        <span>
                          Brouillon rédigé par le modèle — à valider impérativement face au texte avant exécution.
                        </span>
                      </div>

                      {!showRawJson ? (
                        <div className="p-3 rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)] text-[13.5px] space-y-2">
                          <div>
                            <strong>Si</strong>{' '}
                            {currentItem.rule_data.conditions.map((c, i) => (
                              <span
                                key={i}
                                className="inline-block px-1.5 py-0.5 mx-0.5 rounded bg-[var(--raised)] border border-[var(--hairline)] font-mono-code text-[12px]"
                              >
                                {c}
                              </span>
                            ))}
                          </div>
                          <div>
                            <strong>Alors</strong>{' '}
                            <span className="inline-block px-1.5 py-0.5 rounded bg-[var(--accent-wash)] text-[var(--accent)] font-mono-code text-[12px] font-medium">
                              {currentItem.rule_data.conclusion}
                            </span>
                          </div>
                        </div>
                      ) : (
                        <pre className="p-3 rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)] font-mono-code text-[11.5px] overflow-x-auto">
                          {currentItem.rule_data.raw_json}
                        </pre>
                      )}

                      <button
                        type="button"
                        onClick={() => setShowRawJson((v) => !v)}
                        className="text-[12px] font-mono-code text-[var(--accent)] hover:underline cursor-pointer"
                      >
                        {showRawJson ? 'Afficher la règle lisible' : 'Basculer vers JSON brut'}
                      </button>
                    </div>
                  )}

                  {/* Case C: Boundary review (E05) */}
                  {currentItem.boundary_data && (
                    <div className="space-y-2 text-[13px]">
                      <div className="text-[var(--text-2)]">
                        Frontières de découpage d&apos;articles détectées&nbsp;:
                      </div>
                      {currentItem.boundary_data.markers.map((m) => (
                        <div
                          key={m.id}
                          className="p-2.5 rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)] flex items-center justify-between"
                        >
                          <span>{m.position}</span>
                          <span className="text-[11.5px] font-mono-code text-[var(--ambre)]">
                            {m.status}
                          </span>
                        </div>
                      ))}
                    </div>
                  )}

                  {/* Case D: Concept tags review */}
                  {currentItem.concept_data && (
                    <div className="space-y-2">
                      <div className="text-[13px] text-[var(--text-2)]">
                        Étiquettes de l&apos;ontologie rattachées&nbsp;:
                      </div>
                      <div className="flex flex-wrap gap-1.5">
                        {currentItem.concept_data.tags.map((t, i) => (
                          <EntityChip key={i} variant="concept" label={t} />
                        ))}
                      </div>
                    </div>
                  )}

                  {editMode && (
                    <div className="mt-3 pt-3 border-t border-[var(--hairline)]">
                      <input
                        type="text"
                        defaultValue={currentItem.summary}
                        className="w-full h-8 px-2.5 rounded-[6px] bg-[var(--sunken)] border border-[var(--hairline)] text-[13px]"
                      />
                    </div>
                  )}
                </JuriCard>
              </div>

              {/* Action Bar with keycaps A / E / R / S (§15) */}
              <div className="rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-3.5 flex items-center justify-between flex-wrap gap-3">
                <div className="flex items-center gap-2 flex-wrap">
                  <button
                    type="button"
                    onClick={() => recordDecision('accept')}
                    className="h-9 px-4 rounded-[8px] bg-[var(--text-1)] text-[var(--canvas)] text-[13.5px] font-medium hover:opacity-90 inline-flex items-center gap-2 cursor-pointer"
                  >
                    <span>Accepter</span>
                    <kbd className="px-1.5 py-0.5 rounded bg-[var(--canvas)]/20 text-[11px] font-mono-code">
                      A
                    </kbd>
                  </button>

                  <button
                    type="button"
                    onClick={() => setEditMode((v) => !v)}
                    className="h-9 px-3.5 rounded-[8px] bg-[var(--sunken)] hover:bg-[var(--hover-wash)] border border-[var(--hairline)] text-[13px] text-[var(--text-1)] inline-flex items-center gap-2 cursor-pointer"
                  >
                    <span>Modifier</span>
                    <kbd className="px-1.5 py-0.5 rounded bg-[var(--raised)] border border-[var(--hairline)] text-[11px] font-mono-code">
                      E
                    </kbd>
                  </button>

                  <button
                    type="button"
                    onClick={() => recordDecision('reject')}
                    className="h-9 px-3.5 rounded-[8px] bg-transparent hover:bg-[var(--rouille-wash)] hover:text-[var(--rouille)] border border-[var(--hairline)] text-[13px] text-[var(--text-2)] inline-flex items-center gap-2 cursor-pointer"
                  >
                    <span>Rejeter</span>
                    <kbd className="px-1.5 py-0.5 rounded bg-[var(--sunken)] text-[11px] font-mono-code">
                      R
                    </kbd>
                  </button>
                </div>

                <button
                  type="button"
                  onClick={() => recordDecision('skip')}
                  className="h-9 px-3 rounded-[8px] text-[13px] text-[var(--text-3)] hover:text-[var(--text-1)] inline-flex items-center gap-1.5 cursor-pointer"
                >
                  <span>Passer</span>
                  <kbd className="px-1.5 py-0.5 rounded bg-[var(--sunken)] border border-[var(--hairline)] text-[11px] font-mono-code">
                    S
                  </kbd>
                </button>
              </div>
            </>
          ) : (
            <div className="rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-8 text-center text-[14px] text-[var(--text-2)]">
              Plus rien à relire dans cette catégorie.
            </div>
          )}
        </div>
      </div>
    </SignatureScrollPane>
  )
}

// @feature F6.6  EvaluationPage - benchmark runner with 8 metric tiles, F4 retrieval table, per-question table with E25 skipped pill, and threshold plot (§16)
// @tests   frontend/tests/AtelierPages.test.jsx
// @demo    npm run dev
export function EvaluationPage({ evalData, onInspectTurn }) {
  const [selectedConfig, setSelectedConfig] = useState('Hybride + ontologie')
  const [verdictFilter, setVerdictFilter] = useState('all')
  const [showCompareRuns, setShowCompareRuns] = useState(false)
  const [isRunningEval, setIsRunningEval] = useState(false)
  const [copiedTable, setCopiedTable] = useState(false)

  const metrics = evalData?.metrics || []
  const retrieverRows = evalData?.retriever_comparison || []
  const questions = (evalData?.questions || []).filter((q) => {
    if (verdictFilter !== 'all' && q.verdict !== verdictFilter) return false
    return true
  })

  const copyRetrieverTable = () => {
    const lines = [
      'Configuration\tRecall@1\tRecall@3\tRecall@5\tMRR',
      ...retrieverRows.map((r) => `${r.config}\t${r.r1}\t${r.r3}\t${r.r5}\t${r.mrr}`),
    ].join('\n')
    if (navigator?.clipboard?.writeText) {
      navigator.clipboard.writeText(lines)
    }
    setCopiedTable(true)
    setTimeout(() => setCopiedTable(false), 1500)
  }

  return (
    <SignatureScrollPane className="p-6 max-w-[1320px] mx-auto w-full space-y-6">
      {/* Header (§16) */}
      <div className="flex items-end justify-between gap-4 flex-wrap pb-4 border-b border-[var(--hairline)]">
        <div>
          <div className="small-caps-label mb-1">ATELIER D&apos;ÉVALUATION SCIENTIFIQUE (UC9, F6.6, F7)</div>
          <h1 className="font-serif-law text-[28px] leading-[34px] text-[var(--text-1)]">
            Tableau de bord d&apos;évaluation et métriques
          </h1>
          <p className="text-[14px] text-[var(--text-2)]">
            Comparez les configurations de recherche, vérifiez la fidélité des citations et inspectez chaque question du jeu de test.
          </p>
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          <button
            type="button"
            onClick={() => setShowCompareRuns((v) => !v)}
            className="h-9 px-3.5 rounded-[8px] bg-[var(--raised)] hover:bg-[var(--hover-wash)] border border-[var(--hairline)] text-[13px] text-[var(--text-1)] cursor-pointer"
          >
            {showCompareRuns ? 'Masquer la comparaison des runs' : 'Comparer Run #04 vs Run #03'}
          </button>
          <button
            type="button"
            onClick={() => {
              setIsRunningEval(true)
              setTimeout(() => setIsRunningEval(false), 1200)
            }}
            className="h-9 px-4 rounded-[8px] bg-[var(--text-1)] text-[var(--canvas)] text-[13.5px] font-medium hover:opacity-90 inline-flex items-center gap-2 cursor-pointer"
          >
            <Icon name="eval" size={16} />
            <span>{isRunningEval ? 'Exécution 17/42 · 1 ignorée…' : 'Lancer le jeu de test'}</span>
          </button>
        </div>
      </div>

      {/* Segmented Configuration Selector (§16) */}
      <div className="flex items-center justify-between gap-3 flex-wrap">
        <div className="inline-flex rounded-[10px] p-1 bg-[var(--sunken)] border border-[var(--hairline)] flex-wrap">
          {['Naïf', 'BM25', 'Sémantique', 'Hybride', 'Hybride + ontologie'].map((cfg) => (
            <button
              key={cfg}
              type="button"
              onClick={() => setSelectedConfig(cfg)}
              className={`px-3 py-1 rounded-[7px] text-[13px] cursor-pointer transition-colors ${
                selectedConfig === cfg
                  ? 'bg-[var(--raised)] text-[var(--text-1)] font-medium border border-[var(--hairline)]'
                  : 'text-[var(--text-2)] hover:text-[var(--text-1)]'
              }`}
            >
              {cfg}
            </button>
          ))}
        </div>

        <span className="text-[12.5px] text-[var(--text-3)]">
          Run actif : <strong>Run #04 ({selectedConfig})</strong> · Rejoué hors-ligne via <code className="font-mono-code">llm_cache</code>
        </span>
      </div>

      {/* 8 Metric Tiles (4 across, big serif tabular value, delta chip with glyph + sign, custom SVG sparkline) (§16) */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
        {metrics.map((m) => {
          const pts = m.sparkline || [0.6, 0.7, 0.8, 0.85]
          const min = Math.min(...pts)
          const max = Math.max(...pts)
          const range = max - min || 1
          const polyPoints = pts
            .map((val, idx) => {
              const x = (idx / (pts.length - 1)) * 76 + 2
              const y = 22 - ((val - min) / range) * 18
              return `${x},${y}`
            })
            .join(' ')

          return (
            <div
              key={m.id}
              className="rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-4 flex flex-col justify-between space-y-3"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="small-caps-label">{m.label}</span>
                <span
                  className={`inline-flex items-center gap-0.5 px-2 py-0.5 rounded-full text-[11.5px] font-medium tabular-nums ${
                    m.direction === 'up'
                      ? 'bg-[var(--accent-wash)] text-[var(--accent)]'
                      : m.direction === 'down'
                        ? 'bg-[var(--rouille-wash)] text-[var(--rouille)]'
                        : 'bg-[var(--sunken)] text-[var(--text-2)]'
                  }`}
                >
                  <span>{m.direction === 'up' ? '▲' : m.direction === 'down' ? '▼' : '•'}</span>
                  <span>{m.delta}</span>
                </span>
              </div>

              <div className="flex items-end justify-between gap-2">
                <span className="font-serif-law text-[30px] leading-[34px] text-[var(--text-1)] tabular-nums">
                  {m.value}
                </span>

                {/* Lean custom SVG sparkline (1.5px stroke, §16) */}
                <svg width="80" height="24" viewBox="0 0 80 24" className="overflow-visible">
                  <line
                    x1="0"
                    y1="23"
                    x2="80"
                    y2="23"
                    stroke="var(--hairline)"
                    strokeWidth="1"
                  />
                  <polyline
                    fill="none"
                    stroke="var(--accent)"
                    strokeWidth="1.5"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    points={polyPoints}
                  />
                </svg>
              </div>
            </div>
          )
        })}
      </div>

      {/* Optional Side-by-side Run Comparison (§16) */}
      {showCompareRuns && (
        <JuriCard
          icon="version"
          label="COMPARAISON CÔTE À CÔTE : RUN #04 (HYBRIDE + ONTOLOGIE) VS RUN #03 (HYBRIDE SEUL)"
        >
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-[13px]">
            <div className="p-3 rounded-[10px] bg-[var(--rouille-wash)] border border-[var(--rouille-border)] space-y-1">
              <div className="font-semibold text-[var(--rouille)]">
                Régressions (1 question)
              </div>
              <div>
                • <strong>Q-07</strong> : passée du rang 3 au rang 4 (nuance implicite hors ontologie)
              </div>
            </div>
            <div className="p-3 rounded-[10px] bg-[var(--accent-wash-subtle)] border border-[var(--accent-border)] space-y-1">
              <div className="font-semibold text-[var(--accent)]">
                Améliorations (+2 questions au rang 1)
              </div>
              <div>• <strong>Q-01</strong> : passée du rang 2 au rang 1 grâce à l&apos;expansion ontologique</div>
              <div>• <strong>Q-03</strong> : résolution temporelle 1993 exacte au rang 1</div>
            </div>
          </div>
        </JuriCard>
      )}

      {/* Retrieval Comparison Table (F4 report table) + Refusal Threshold Distribution Chart (§16) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <JuriCard
          icon="eval"
          label="TABLEAU COMPARATIF DES MOTEURS DE RECHERCHE (RAPPORT F4.6)"
          className="lg:col-span-7"
          actions={
            <button
              type="button"
              onClick={copyRetrieverTable}
              className="text-[12px] text-[var(--accent)] hover:underline inline-flex items-center gap-1 cursor-pointer"
            >
              <Icon name="copy" size={13} />
              <span>{copiedTable ? 'Copié !' : 'Copier le tableau'}</span>
            </button>
          }
        >
          <div className="juri-scroll overflow-x-auto">
            <table className="w-full text-start border-collapse text-[13.5px] tabular-nums">
              <thead>
                <tr className="border-b border-[var(--hairline)]">
                  <th className="py-2 pe-3 small-caps-label text-start">CONFIGURATION</th>
                  <th className="py-2 px-3 small-caps-label text-end">RECALL@1</th>
                  <th className="py-2 px-3 small-caps-label text-end">RECALL@3</th>
                  <th className="py-2 px-3 small-caps-label text-end">RECALL@5</th>
                  <th className="py-2 ps-3 small-caps-label text-end">MRR</th>
                </tr>
              </thead>
              <tbody>
                {retrieverRows.map((row) => (
                  <tr key={row.config} className="h-[42px] border-b border-[var(--hairline)]">
                    <td className="py-2 pe-3 font-medium text-[var(--text-1)]">{row.config}</td>
                    {['r1', 'r3', 'r5', 'mrr'].map((colKey) => {
                      const isBest = row.best?.[colKey]
                      return (
                        <td
                          key={colKey}
                          className={`py-2 px-3 text-end ${
                            isBest ? 'font-bold text-[var(--accent)]' : 'text-[var(--text-2)]'
                          }`}
                        >
                          <span className="inline-flex items-center gap-1.5 justify-end">
                            {isBest && (
                              <span className="w-1 h-3.5 rounded-full bg-[var(--accent)]" />
                            )}
                            <span>{row[colKey]}</span>
                          </span>
                        </td>
                      )
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </JuriCard>

        {/* Threshold Distribution Plot (custom SVG justifying refusal threshold 0,58) (§16) */}
        <JuriCard
          icon="confidence"
          label="CALIBRATION DU SEUIL DE REFUS (SCORE RRF)"
          className="lg:col-span-5"
          footer={
            <span>
              Seuil retenu : <strong>0,58</strong> — sépare les questions hors périmètre des questions couvertes.
            </span>
          }
        >
          <div className="pt-2">
            <svg viewBox="0 0 320 130" className="w-full h-32 overflow-visible">
              {/* Baseline hairline */}
              <line
                x1="10"
                y1="105"
                x2="310"
                y2="105"
                stroke="var(--hairline)"
                strokeWidth="1"
              />

              {/* Refusal distribution curve (text-3) */}
              <path
                d="M 15 105 Q 65 28 135 105"
                fill="var(--sunken)"
                stroke="var(--text-3)"
                strokeWidth="1.5"
              />
              <text x="35" y="42" fill="var(--text-2)" fontSize="10">
                Hors périmètre
              </text>

              {/* Answerable distribution curve (accent) */}
              <path
                d="M 165 105 Q 235 18 305 105"
                fill="var(--accent-wash)"
                stroke="var(--accent)"
                strokeWidth="1.5"
              />
              <text x="205" y="34" fill="var(--accent)" fontSize="10" fontWeight="600">
                Questions couvertes
              </text>

              {/* Vertical Refusal Threshold Hairline at 0,58 */}
              <line
                x1="154"
                y1="12"
                x2="154"
                y2="110"
                stroke="var(--ambre)"
                strokeWidth="1.5"
                strokeDasharray="3 2"
              />
              <text x="130" y="10" fill="var(--ambre)" fontSize="10" fontWeight="600">
                Seuil = 0,58
              </text>

              {/* Axis labels */}
              <text x="15" y="122" fill="var(--text-3)" fontSize="10">
                0,00
              </text>
              <text x="145" y="122" fill="var(--ambre)" fontSize="10">
                0,58
              </text>
              <text x="290" y="122" fill="var(--text-3)" fontSize="10">
                1,00
              </text>
            </svg>
          </div>
        </JuriCard>
      </div>

      {/* Per-question evaluation table with E25 hatched Ignorée pill + click to replay turn (§16) */}
      <JuriCard
        icon="citation"
        label="RÉSULTATS PAR QUESTION DU JEU DE TEST (CLIQUER POUR REJOUER LA TRACE)"
        actions={
          <div className="flex items-center gap-1 flex-wrap">
            {[
              { id: 'all', label: 'Toutes' },
              { id: 'reussie', label: 'Réussies' },
              { id: 'refus_correct', label: 'Refus corrects' },
              { id: 'ignoree', label: 'Ignorées (E25)' },
              { id: 'echec', label: 'Échecs' },
            ].map((vf) => (
              <button
                key={vf.id}
                type="button"
                onClick={() => setVerdictFilter(vf.id)}
                className={`px-2.5 py-0.5 rounded-full text-[11.5px] border cursor-pointer ${
                  verdictFilter === vf.id
                    ? 'bg-[var(--sunken)] text-[var(--text-1)] border-[var(--text-3)] font-medium'
                    : 'text-[var(--text-3)] border-[var(--hairline)]'
                }`}
              >
                {vf.label}
              </button>
            ))}
          </div>
        }
      >
        <div className="juri-scroll overflow-x-auto">
          <table className="w-full text-start border-collapse text-[13.5px]">
            <thead>
              <tr className="border-b border-[var(--hairline)]">
                <th className="py-2 pe-3 small-caps-label text-start">ID & QUESTION</th>
                <th className="py-2 px-3 small-caps-label text-start">TYPE</th>
                <th className="py-2 px-3 small-caps-label text-start">ARTICLES ATTENDUS</th>
                <th className="py-2 px-3 small-caps-label text-center">RANG OBTENU</th>
                <th className="py-2 ps-3 small-caps-label text-end">VERDICT</th>
              </tr>
            </thead>
            <tbody>
              {questions.map((q) => (
                <tr
                  key={q.id}
                  onClick={() => onInspectTurn && onInspectTurn(q.turn_id)}
                  className="h-[46px] border-b border-[var(--hairline)] hover:bg-[var(--hover-wash)] transition-colors cursor-pointer"
                >
                  <td className="py-2 pe-3">
                    <span className="font-mono-code text-[12px] text-[var(--text-3)] me-2">
                      {q.id}
                    </span>
                    <span className="font-medium text-[var(--text-1)]">
                      {formatFr(q.question)}
                    </span>
                  </td>
                  <td className="py-2 px-3">
                    <span className="px-2 py-0.5 rounded-full bg-[var(--sunken)] border border-[var(--hairline)] text-[11.5px] text-[var(--text-2)] whitespace-nowrap">
                      {q.type}
                    </span>
                  </td>
                  <td className="py-2 px-3">
                    <div className="flex items-center gap-1 flex-wrap">
                      {(q.expected || []).map((exp, i) => (
                        <EntityChip key={i} variant="article" label={exp} />
                      ))}
                    </div>
                  </td>
                  <td className="py-2 px-3 text-center font-mono-code tabular-nums text-[var(--text-1)]">
                    {q.rank_obtained}
                  </td>
                  <td className="py-2 ps-3 text-end">
                    <StatusPill status={q.verdict} label={q.verdict_label} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </JuriCard>
    </SignatureScrollPane>
  )
}
