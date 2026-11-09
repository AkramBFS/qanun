import { useState, useEffect, useCallback } from 'react'
import { motion } from 'framer-motion'
import { Icon } from '../primitives/Icons'
import {
  EntityChip,
  StatusPill,
  JuriCard,
  SignatureScrollPane,
} from '../primitives/Primitives'
import { useLocale } from '../../i18n'

// @feature F1.1  CollectePage - Operator ingestion and structuring workspace with run cards, E01-E07 pills, relevance band, and robots.txt registry
// @tests   frontend/tests/AtelierPages.test.jsx
// @demo    npm run dev
export function CollectePage({ collecteData, onOpenRevue }) {
  const { t, localize } = useLocale()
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
      {/* Page Header */}
      <div className="flex items-end justify-between gap-4 flex-wrap pb-4 border-b border-[var(--hairline)]">
        <div>
          <div className="small-caps-label mb-1">{t('collect.kicker')}</div>
          <h1 className="font-serif-law text-[28px] leading-[34px] text-[var(--text-1)]">
            {t('collect.title')}
          </h1>
          <p className="text-[14px] text-[var(--text-2)] mt-0.5">
            {t('collect.subtitle')}
          </p>
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          <span className="px-3 py-1.5 rounded-full bg-[var(--sunken)] border border-[var(--hairline)] text-[12.5px] font-mono-code text-[var(--text-2)] tabular-nums">
            {t('collect.modelCallsUsed')} : {collecteData?.model_calls_used ?? 4}
          </span>
          <button
            type="button"
            onClick={triggerSimulatedRun}
            className="btn-secondary h-9 px-3 text-[13px]"
          >
            {t('collect.retryFailures')}
          </button>
          <button
            type="button"
            onClick={triggerSimulatedRun}
            className="btn-secondary h-9 px-3 text-[13px]"
          >
            {t('collect.reindexModified')}
          </button>
          <button
            type="button"
            onClick={triggerSimulatedRun}
            className="btn-primary h-9 px-4 text-[13.5px]"
          >
            <Icon name="collect" size={16} />
            <span>
              {simulatingRun
                ? t('collect.runningCollect')
                : t('collect.startCollect')}
            </span>
          </button>
        </div>
      </div>

      {/* Run Card using shared card anatomy + collapsible work log */}
      {run && (
        <JuriCard
          icon="collect"
          label={`${t('collect.runPrefix')} ${run.id} · ${localize(run.start_time)}`}
          actions={
            <button
              type="button"
              onClick={() => setExpandedRun((v) => !v)}
              className="btn-ghost h-7 px-2 text-[13px]"
            >
              <Icon
                name="chevron-down"
                size={14}
                className={`transition-transform ${expandedRun ? 'rotate-180' : ''}`}
              />
              <span>
                {t('collect.workedFor')} {run.duration}
              </span>
            </button>
          }
          footer={
            <span>
              {t('collect.summaryPrefix')} : {localize(run.summary)} ·{' '}
              {t('collect.sentToReview')}
            </span>
          }
        >
          <div className="space-y-5">
            {expandedRun && (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-2.5">
                {(run.groups || []).map((g, idx) => {
                  const isModel = g.actor === 'model'
                  return (
                    <div
                      key={idx}
                      className="p-3 rounded-[10px] bg-[var(--sunken)] border border-[var(--hairline)] space-y-1"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-[13px] text-[var(--text-1)]">
                          {localize(g.stage)}
                        </span>
                        <span
                          className={`inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-[10.5px] font-medium ${
                            isModel
                              ? 'bg-[var(--ambre-wash)] text-[var(--ambre)]'
                              : 'bg-[var(--raised)] text-[var(--accent)]'
                          }`}
                        >
                          <Icon name={isModel ? 'actor-model' : 'actor-code'} size={11} />
                          <span>
                            {isModel ? t('common.actorModel') : t('common.actorCode')}
                          </span>
                        </span>
                      </div>
                      <div className="font-mono-code text-[11px] text-[var(--text-3)]">
                        {g.code_tag}
                      </div>
                      <p className="text-[12.5px] text-[var(--text-2)]">
                        {localize(g.summary)}
                      </p>
                    </div>
                  )
                })}
              </div>
            )}

            {/* Per-item rows with 6-dot mini stepper and status pills */}
            <div className="space-y-2">
              <div className="small-caps-label">{t('collect.perIssueHeader')}</div>
              <div className="rounded-[10px] border border-[var(--hairline)] divide-y divide-[var(--hairline)]">
                {(run.items || []).map((item) => (
                  <div
                    key={item.id}
                    className="p-3 flex items-center justify-between gap-3 flex-wrap text-[13.5px]"
                  >
                    <span className="font-medium text-[var(--text-1)]">
                      {localize(item.title)}
                    </span>

                    <div className="flex items-center gap-4">
                      <div
                        className="flex items-center gap-1"
                        title={`${item.steps_done}/${item.steps_total} ${t('collect.stepsCompleted')}`}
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
                        <StatusPill status={item.status} label={localize(item.label)} />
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
        <JuriCard
          icon="under-hood"
          label={t('collect.relevanceHeader')}
          className="lg:col-span-5"
        >
          <div className="space-y-3">
            <div className="h-4 w-full rounded-full overflow-hidden flex border border-[var(--hairline)]">
              <div
                style={{ width: `${(band.haute / totalBand) * 100}%` }}
                className="bg-[var(--accent)] h-full"
                title={`${t('collect.relevanceHigh')} : ${band.haute}`}
              />
              <div
                style={{ width: `${(band.limite / totalBand) * 100}%` }}
                className="bg-[var(--ambre)] h-full"
                title={`${t('collect.relevanceBorderline')} : ${band.limite}`}
              />
              <div
                style={{ width: `${(band.basse / totalBand) * 100}%` }}
                className="bg-[var(--sunken)] h-full"
                title={`${t('collect.relevanceLow')} : ${band.basse}`}
              />
            </div>

            <div className="space-y-1.5 text-[13px]">
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-2 text-[var(--text-2)]">
                  <span className="w-2.5 h-2.5 rounded-full bg-[var(--accent)]" />
                  <span>{t('collect.relevanceHigh')}</span>
                </span>
                <span className="font-medium tabular-nums">
                  {band.haute} {t('collect.textsUnit')}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-2 text-[var(--ambre)]">
                  <Icon name="actor-model" size={13} />
                  <span>{t('collect.relevanceBorderline')}</span>
                </span>
                <span className="font-medium tabular-nums">
                  {band.limite} {t('collect.textsUnit')}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-2 text-[var(--text-3)]">
                  <span className="w-2.5 h-2.5 rounded-full bg-[var(--text-3)]" />
                  <span>{t('collect.relevanceLow')}</span>
                </span>
                <span className="font-medium tabular-nums">
                  {band.basse} {t('collect.textsUnit')}
                </span>
              </div>
            </div>
          </div>
        </JuriCard>

        {/* Sources Registry table with robots.txt lock */}
        <JuriCard
          icon="lock"
          label={t('collect.sourcesHeader')}
          className="lg:col-span-7"
        >
          <div className="juri-scroll overflow-x-auto">
            <table className="w-full text-start border-collapse text-[13px]">
              <thead>
                <tr className="border-b border-[var(--hairline)]">
                  <th className="py-2 pe-3 small-caps-label text-start">
                    {t('collect.colSource')}
                  </th>
                  <th className="py-2 px-3 small-caps-label text-start">
                    {t('collect.colLicense')}
                  </th>
                  <th className="py-2 px-3 small-caps-label text-start">
                    {t('collect.colRobots')}
                  </th>
                  <th className="py-2 ps-3 small-caps-label text-end">
                    {t('collect.colStatus')}
                  </th>
                </tr>
              </thead>
              <tbody>
                {(collecteData?.sources_registry || []).map((src, i) => (
                  <tr key={i} className="h-[42px] border-b border-[var(--hairline)]">
                    <td className="py-2 pe-3 font-medium text-[var(--text-1)]">
                      {localize(src.source)}
                    </td>
                    <td className="py-2 px-3 text-[var(--text-2)]">
                      {localize(src.licence)}
                    </td>
                    <td className="py-2 px-3">
                      <StatusPill
                        status={src.robots_verdict === 'bloque' ? 'bloque' : 'conforme'}
                        label={localize(src.robots_label)}
                      />
                    </td>
                    <td className="py-2 ps-3 text-end text-[var(--text-3)]">
                      {localize(src.last_status)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </JuriCard>
      </div>

      {/* Live Journal Log Drawer */}
      <div className="rounded-[12px] bg-[var(--sunken)] border border-[var(--hairline)] p-4 space-y-3">
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <div className="flex items-center gap-2">
            <span className="small-caps-label">{t('collect.liveLogHeader')}</span>
            <div className="inline-flex rounded-[6px] p-0.5 bg-[var(--raised)] border border-[var(--hairline)] text-[11.5px]">
              {[
                { id: 'all', label: t('collect.logAll') },
                { id: 'info', label: t('collect.logInfo') },
                { id: 'warn', label: t('collect.logWarn') },
                { id: 'error', label: t('collect.logError') },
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
            {t('collect.follow')} :{' '}
            {autoFollow ? t('collect.followActive') : t('collect.followPaused')}
          </button>
        </div>

        <div className="space-y-1 font-mono-code text-[12px] max-h-48 juri-scroll overflow-y-auto p-2 rounded-[8px] bg-[var(--raised)] border border-[var(--hairline)]">
          {filteredLogs.map((l, idx) => (
            <div key={idx} className="flex items-start gap-2.5">
              <span className="text-[var(--text-3)] tabular-nums shrink-0">
                {l.time}
              </span>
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
              <span className="text-[var(--text-1)]">{localize(l.msg)}</span>
            </div>
          ))}
        </div>
      </div>
    </SignatureScrollPane>
  )
}

// @feature F2.6  RevuePage - Legal reviewer triage workspace with stacked 2-line stat cards, responsive side-by-side or segmented view, and keyboard J/K/A/E/R/S
// @tests   frontend/tests/AtelierPages.test.jsx
// @demo    npm run dev
export function RevuePage({ revueData, paneOpen = false }) {
  const { t, localize } = useLocale()
  const allItems = revueData?.items || []
  const [categoryFilter, setCategoryFilter] = useState('all')
  const [selectedIdx, setSelectedIdx] = useState(0)
  const [decisions, setDecisions] = useState({})
  const [reviewerName, setReviewerName] = useState('‹Team-Member-M1›')
  const [editMode, setEditMode] = useState(false)
  const [showRawJson, setShowRawJson] = useState(false)
  const [justStamped, setJustStamped] = useState(false)
  const [relTypeOverride, setRelTypeOverride] = useState('modifie')
  const [narrowPaneTab, setNarrowPaneTab] = useState('both') // 'both' | 'source' | 'extraction'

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
      {/* Header */}
      <div className="flex items-end justify-between gap-4 flex-wrap pb-4 border-b border-[var(--hairline)]">
        <div>
          <div className="small-caps-label mb-1">{t('review.kicker')}</div>
          <h1 className="font-serif-law text-[28px] leading-[34px] text-[var(--text-1)]">
            {t('review.title')}
          </h1>
          <p className="text-[14px] text-[var(--text-2)]">
            {t('review.subtitle')}
          </p>
        </div>

        <div className="flex items-center gap-2 text-[13px]">
          <span className="text-[var(--text-3)]">{t('review.reviewerLabel')} :</span>
          <div className="input-shell h-8 px-2.5 rounded-[8px] flex items-center">
            <input
              type="text"
              value={reviewerName}
              onChange={(e) => setReviewerName(e.target.value)}
              aria-label={t('review.reviewerAria')}
              className="bg-transparent text-[13px] text-[var(--text-1)] font-medium w-40"
            />
          </div>
        </div>
      </div>

      {/* 4 Category Progress Overview Cards — label and percentage on separate lines (Sec. 4.3) */}
      <div
        style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))' }}
        className="grid gap-3"
      >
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
              <div className="space-y-0.5">
                <div className="font-medium text-[13px] text-[var(--text-1)] leading-snug">
                  {localize(cat.label)}
                </div>
                <div className="text-[12px] text-[var(--accent)] font-mono-code tabular-nums">
                  {cat.validated_pct}% {t('review.validatedPctSuffix')}
                </div>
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

      {/* Main Triage Workspace: Queue + Responsive Source / Extraction */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        {/* Queue list */}
        <div className="lg:col-span-4 rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-3 space-y-2">
          <div className="flex items-center justify-between gap-2 flex-wrap px-1">
            <span className="small-caps-label">
              {t('review.queueHeader')} ({filteredItems.length})
            </span>
            <span className="text-[11px] font-mono-code text-[var(--text-3)]">
              {t('review.navigateHint')}
            </span>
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
                <div className="flex items-center justify-between gap-2 text-[12px] flex-wrap">
                  <span className="font-semibold text-[var(--accent)]">
                    {localize(it.type_label)}
                  </span>
                  <div className="flex items-center gap-1.5">
                    {status === 'accept' && (
                      <span className="text-[var(--accent)] font-medium inline-flex items-center gap-1">
                        <Icon name="seal-verified" size={12} filled />{' '}
                        {t('review.statusValidated')}
                      </span>
                    )}
                    {status === 'reject' && (
                      <span className="text-[var(--rouille)] font-medium">
                        {t('review.statusRejected')}
                      </span>
                    )}
                    <span className="text-[var(--text-3)] tabular-nums">
                      {localize(it.age)}
                    </span>
                  </div>
                </div>
                <div className="text-[13.5px] font-medium text-[var(--text-1)] line-clamp-2">
                  {localize(it.summary)}
                </div>
                <div className="text-[11.5px] text-[var(--text-3)]">
                  {localize(it.confidence)}
                </div>
              </button>
            )
          })}
        </div>

        {/* Working area: Segmented view switcher + Side-by-side or single panel */}
        <div className="lg:col-span-8 space-y-4 min-w-0">
          {currentItem ? (
            <>
              {/* Concurrent edit warning notice */}
              {currentItem.concurrent_warning && (
                <div className="rounded-[10px] bg-[var(--ambre-wash)] border border-[var(--ambre-border)] px-3.5 py-2.5 flex items-center gap-2 text-[13px] text-[var(--ambre)]">
                  <Icon name="warning" size={16} />
                  <span>{localize(currentItem.concurrent_warning)}</span>
                </div>
              )}

              {/* Segmented switcher when narrow or right panel is open */}
              <div className="flex items-center justify-between gap-2 flex-wrap">
                <div className="inline-flex rounded-[8px] p-0.5 bg-[var(--sunken)] border border-[var(--hairline)] text-[12px]">
                  <button
                    type="button"
                    onClick={() => setNarrowPaneTab('both')}
                    className={`px-2.5 py-1 rounded-[6px] cursor-pointer ${
                      narrowPaneTab === 'both'
                        ? 'bg-[var(--raised)] text-[var(--text-1)] font-medium'
                        : 'text-[var(--text-2)]'
                    }`}
                  >
                    {t('review.tabSource')} + {t('review.tabExtraction')}
                  </button>
                  <button
                    type="button"
                    onClick={() => setNarrowPaneTab('source')}
                    className={`px-2.5 py-1 rounded-[6px] cursor-pointer ${
                      narrowPaneTab === 'source'
                        ? 'bg-[var(--raised)] text-[var(--text-1)] font-medium'
                        : 'text-[var(--text-2)]'
                    }`}
                  >
                    {t('review.tabSource')}
                  </button>
                  <button
                    type="button"
                    onClick={() => setNarrowPaneTab('extraction')}
                    className={`px-2.5 py-1 rounded-[6px] cursor-pointer ${
                      narrowPaneTab === 'extraction'
                        ? 'bg-[var(--raised)] text-[var(--text-1)] font-medium'
                        : 'text-[var(--text-2)]'
                    }`}
                  >
                    {t('review.tabExtraction')}
                  </button>
                </div>

                <span className="px-2 py-0.5 rounded bg-[var(--sunken)] border border-[var(--hairline)] text-[11px] font-medium text-[var(--text-3)]">
                  {t('common.sourceTextFr')}
                </span>
              </div>

              <div
                className={`grid gap-4 ${
                  narrowPaneTab === 'both' && !paneOpen
                    ? 'grid-cols-1 xl:grid-cols-2'
                    : 'grid-cols-1'
                }`}
              >
                {/* Left: Source Page Excerpt */}
                {(narrowPaneTab === 'both' || narrowPaneTab === 'source') && (
                  <JuriCard
                    icon="source-page"
                    label={t('review.sourceCardLabel')}
                    footer={<span>{currentItem.source_meta}</span>}
                  >
                    <p
                      className="font-serif-law text-[16.5px] leading-[27px] text-[var(--text-1)] bg-[var(--accent-wash-subtle)] p-3 rounded-[8px] border-s-2 border-[var(--accent)]"
                      lang="fr"
                    >
                      {currentItem.source_excerpt}
                    </p>
                  </JuriCard>
                )}

                {/* Right: Extraction to Validate */}
                {(narrowPaneTab === 'both' || narrowPaneTab === 'extraction') && (
                  <JuriCard
                    icon="review"
                    label={`${t('review.extractionCardLabel')} (${localize(
                      currentItem.type_label
                    ).toUpperCase()})`}
                    actions={
                      justStamped || decisions[currentItem.id] === 'accept' ? (
                        <motion.span
                          initial={{ scale: 1.15 }}
                          animate={{ scale: 1 }}
                          className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-[var(--accent-wash)] text-[var(--accent)] text-[11.5px] font-medium"
                        >
                          <Icon name="seal-verified" size={13} filled />
                          <span>
                            {t('review.validatedBy')} {reviewerName}
                          </span>
                        </motion.span>
                      ) : (
                        <span className="inline-flex items-center gap-1 text-[11.5px] text-[var(--text-3)]">
                          <Icon name="seal-verified" size={13} filled={false} />
                          <span>{t('review.unvalidated')}</span>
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
                            {relTypeOverride ||
                              currentItem.relation_data.relation_type}
                          </strong>{' '}
                          <EntityChip
                            variant="article"
                            label={currentItem.relation_data.target_article}
                          />
                          , {t('review.effectiveOn')}{' '}
                          <EntityChip
                            variant="date"
                            label={currentItem.relation_data.effective_date}
                          />
                        </div>

                        <div className="space-y-1">
                          <span className="text-[12px] text-[var(--text-3)]">
                            {t('review.relationTypeEditable')} :
                          </span>
                          <div className="flex items-center gap-1 flex-wrap">
                            {['modifie', 'abroge', 'complète', 'applique', 'cite'].map(
                              (relT) => (
                                <button
                                  key={relT}
                                  type="button"
                                  onClick={() => setRelTypeOverride(relT)}
                                  className={`px-2.5 py-1 rounded-[6px] text-[12px] font-mono-code border cursor-pointer ${
                                    relTypeOverride === relT
                                      ? 'bg-[var(--raised)] text-[var(--accent)] border-[var(--accent-border)] font-semibold'
                                      : 'bg-[var(--sunken)] text-[var(--text-2)] border-[var(--hairline)]'
                                  }`}
                                >
                                  {relT}
                                </button>
                              )
                            )}
                          </div>
                        </div>

                        <div className="text-[12px] text-[var(--text-3)]">
                          {t('review.effectiveDateNote')} :{' '}
                          {localize(currentItem.relation_data.effective_date_note)}
                        </div>
                      </div>
                    )}

                    {/* Case B: Rule card review */}
                    {currentItem.rule_data && (
                      <div className="space-y-3">
                        <div className="px-2.5 py-1.5 rounded-[8px] bg-[var(--ambre-wash)] border border-[var(--ambre-border)] text-[12px] text-[var(--ambre)] flex items-center gap-1.5">
                          <Icon name="actor-model" size={14} />
                          <span>{t('review.modelDraftNotice')}</span>
                        </div>

                        {!showRawJson ? (
                          <div className="p-3 rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)] text-[13.5px] space-y-2">
                            <div>
                              <strong>{t('review.ifCondition')}</strong>{' '}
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
                              <strong>{t('review.thenConclusion')}</strong>{' '}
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
                          {showRawJson
                            ? t('review.showReadableRule')
                            : t('review.showRawJson')}
                        </button>
                      </div>
                    )}

                    {/* Case C: Boundary review */}
                    {currentItem.boundary_data && (
                      <div className="space-y-2 text-[13px]">
                        <div className="text-[var(--text-2)]">
                          {t('review.detectedBoundaries')} :
                        </div>
                        {currentItem.boundary_data.markers.map((m) => (
                          <div
                            key={m.id}
                            className="p-2.5 rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)] flex items-center justify-between gap-2 flex-wrap"
                          >
                            <span>{localize(m.position)}</span>
                            <span className="text-[11.5px] font-mono-code text-[var(--ambre)]">
                              {localize(m.status)}
                            </span>
                          </div>
                        ))}
                      </div>
                    )}

                    {/* Case D: Concept tags review */}
                    {currentItem.concept_data && (
                      <div className="space-y-2">
                        <div className="text-[13px] text-[var(--text-2)]">
                          {t('review.attachedTags')} :
                        </div>
                        <div className="flex flex-wrap gap-1.5">
                          {currentItem.concept_data.tags.map((tag, i) => (
                            <EntityChip key={i} variant="concept" label={tag} />
                          ))}
                        </div>
                      </div>
                    )}

                    {editMode && (
                      <div className="mt-3 pt-3 border-t border-[var(--hairline)]">
                        <div className="input-shell h-8 px-2.5 rounded-[6px] flex items-center">
                          <input
                            type="text"
                            defaultValue={localize(currentItem.summary)}
                            className="w-full bg-transparent text-[13px] text-[var(--text-1)]"
                          />
                        </div>
                      </div>
                    )}
                  </JuriCard>
                )}
              </div>

              {/* Action Bar with keycaps A / E / R / S */}
              <div className="rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-3.5 flex items-center justify-between flex-wrap gap-3">
                <div className="flex items-center gap-2 flex-wrap">
                  <button
                    type="button"
                    onClick={() => recordDecision('accept')}
                    className="btn-primary h-9 px-4 text-[13.5px]"
                  >
                    <span>{t('review.accept')}</span>
                    <kbd className="px-1.5 py-0.5 rounded bg-[var(--canvas)]/20 text-[11px] font-mono-code">
                      A
                    </kbd>
                  </button>

                  <button
                    type="button"
                    onClick={() => setEditMode((v) => !v)}
                    className="btn-secondary h-9 px-3.5 text-[13px]"
                  >
                    <span>{t('review.edit')}</span>
                    <kbd className="px-1.5 py-0.5 rounded bg-[var(--sunken)] border border-[var(--hairline)] text-[11px] font-mono-code">
                      E
                    </kbd>
                  </button>

                  <button
                    type="button"
                    onClick={() => recordDecision('reject')}
                    className="btn-secondary h-9 px-3.5 text-[13px] hover:text-[var(--rouille)]"
                  >
                    <span>{t('review.reject')}</span>
                    <kbd className="px-1.5 py-0.5 rounded bg-[var(--sunken)] text-[11px] font-mono-code">
                      R
                    </kbd>
                  </button>
                </div>

                <button
                  type="button"
                  onClick={() => recordDecision('skip')}
                  className="btn-ghost h-9 px-3 text-[13px]"
                >
                  <span>{t('review.skip')}</span>
                  <kbd className="px-1.5 py-0.5 rounded bg-[var(--sunken)] border border-[var(--hairline)] text-[11px] font-mono-code">
                    S
                  </kbd>
                </button>
              </div>
            </>
          ) : (
            <div className="rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-8 text-center text-[14px] text-[var(--text-2)]">
              {t('review.emptyCategory')}
            </div>
          )}
        </div>
      </div>
    </SignatureScrollPane>
  )
}

// @feature F6.6  EvaluationPage - benchmark runner with 8 metric tiles, F4 retrieval table, per-question table with E25 skipped pill, and threshold plot
// @tests   frontend/tests/AtelierPages.test.jsx
// @demo    npm run dev
export function EvaluationPage({ evalData, onInspectTurn }) {
  const { t, localize } = useLocale()
  const [selectedConfigIdx, setSelectedConfigIdx] = useState(4)
  const [verdictFilter, setVerdictFilter] = useState('all')
  const [showCompareRuns, setShowCompareRuns] = useState(false)
  const [isRunningEval, setIsRunningEval] = useState(false)
  const [copiedTable, setCopiedTable] = useState(false)

  const configs = [
    t('eval.cfgNaive'),
    t('eval.cfgBm25'),
    t('eval.cfgSemantic'),
    t('eval.cfgHybrid'),
    t('eval.cfgHybridOnto'),
  ]
  const selectedConfigLabel = configs[selectedConfigIdx] || configs[0]

  const metrics = evalData?.metrics || []
  const retrieverRows = evalData?.retriever_comparison || []
  const questions = (evalData?.questions || []).filter((q) => {
    if (verdictFilter !== 'all' && q.verdict !== verdictFilter) return false
    return true
  })

  const copyRetrieverTable = () => {
    const lines = [
      'Configuration\tRecall@1\tRecall@3\tRecall@5\tMRR',
      ...retrieverRows.map(
        (r) => `${localize(r.config)}\t${r.r1}\t${r.r3}\t${r.r5}\t${r.mrr}`
      ),
    ].join('\n')
    if (navigator?.clipboard?.writeText) {
      navigator.clipboard.writeText(lines)
    }
    setCopiedTable(true)
    setTimeout(() => setCopiedTable(false), 1500)
  }

  return (
    <SignatureScrollPane className="p-6 max-w-[1320px] mx-auto w-full space-y-6">
      {/* Header */}
      <div className="flex items-end justify-between gap-4 flex-wrap pb-4 border-b border-[var(--hairline)]">
        <div>
          <div className="small-caps-label mb-1">{t('eval.kicker')}</div>
          <h1 className="font-serif-law text-[28px] leading-[34px] text-[var(--text-1)]">
            {t('eval.title')}
          </h1>
          <p className="text-[14px] text-[var(--text-2)]">
            {t('eval.subtitle')}
          </p>
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          <button
            type="button"
            onClick={() => setShowCompareRuns((v) => !v)}
            className="btn-secondary h-9 px-3.5 text-[13px]"
          >
            {showCompareRuns ? t('eval.hideCompareRuns') : t('eval.compareRuns')}
          </button>
          <button
            type="button"
            onClick={() => {
              setIsRunningEval(true)
              setTimeout(() => setIsRunningEval(false), 1200)
            }}
            className="btn-primary h-9 px-4 text-[13.5px]"
          >
            <Icon name="eval" size={16} />
            <span>
              {isRunningEval ? t('eval.runningBenchmark') : t('eval.runBenchmark')}
            </span>
          </button>
        </div>
      </div>

      {/* Segmented Configuration Selector */}
      <div className="flex items-center justify-between gap-3 flex-wrap">
        <div className="inline-flex rounded-[10px] p-1 bg-[var(--sunken)] border border-[var(--hairline)] flex-wrap">
          {configs.map((cfg, idx) => (
            <button
              key={cfg}
              type="button"
              onClick={() => setSelectedConfigIdx(idx)}
              className={`px-3 py-1 rounded-[7px] text-[13px] cursor-pointer transition-colors ${
                selectedConfigIdx === idx
                  ? 'bg-[var(--raised)] text-[var(--text-1)] font-medium border border-[var(--hairline)]'
                  : 'text-[var(--text-2)] hover:text-[var(--text-1)]'
              }`}
            >
              {cfg}
            </button>
          ))}
        </div>

        <span className="text-[12.5px] text-[var(--text-3)]">
          {t('eval.activeRun')} : <strong>Run #04 ({selectedConfigLabel})</strong> ·{' '}
          {t('eval.replayedOffline')} <code className="font-mono-code">llm_cache</code>
        </span>
      </div>

      {/* 8 Metric Tiles */}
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
                <span className="small-caps-label">{localize(m.label)}</span>
                <span
                  className={`inline-flex items-center gap-0.5 px-2 py-0.5 rounded-full text-[11.5px] font-medium tabular-nums ${
                    m.direction === 'up'
                      ? 'bg-[var(--accent-wash)] text-[var(--accent)]'
                      : m.direction === 'down'
                        ? 'bg-[var(--rouille-wash)] text-[var(--rouille)]'
                        : 'bg-[var(--sunken)] text-[var(--text-2)]'
                  }`}
                >
                  <span>
                    {m.direction === 'up' ? '▲' : m.direction === 'down' ? '▼' : '•'}
                  </span>
                  <span>{localize(m.delta)}</span>
                </span>
              </div>

              <div className="flex items-end justify-between gap-2">
                <span className="font-serif-law text-[30px] leading-[34px] text-[var(--text-1)] tabular-nums">
                  {localize(m.value)}
                </span>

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

      {/* Optional Side-by-side Run Comparison */}
      {showCompareRuns && (
        <JuriCard icon="version" label={t('eval.compareHeader')}>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-[13px]">
            <div className="p-3 rounded-[10px] bg-[var(--rouille-wash)] border border-[var(--rouille-border)] space-y-1">
              <div className="font-semibold text-[var(--rouille)]">
                {t('eval.regressionsTitle')}
              </div>
              <div>{t('eval.regressionItem')}</div>
            </div>
            <div className="p-3 rounded-[10px] bg-[var(--accent-wash-subtle)] border border-[var(--accent-border)] space-y-1">
              <div className="font-semibold text-[var(--accent)]">
                {t('eval.improvementsTitle')}
              </div>
              <div>{t('eval.improvementItem1')}</div>
              <div>{t('eval.improvementItem2')}</div>
            </div>
          </div>
        </JuriCard>
      )}

      {/* Retrieval Comparison Table + Refusal Threshold Distribution Chart */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <JuriCard
          icon="eval"
          label={t('eval.retrieverTableHeader')}
          className="lg:col-span-7"
          actions={
            <button
              type="button"
              onClick={copyRetrieverTable}
              className="text-[12px] text-[var(--accent)] hover:underline inline-flex items-center gap-1 cursor-pointer"
            >
              <Icon name="copy" size={13} />
              <span>{copiedTable ? t('eval.copiedTable') : t('eval.copyTable')}</span>
            </button>
          }
        >
          <div className="juri-scroll overflow-x-auto">
            <table className="w-full text-start border-collapse text-[13.5px] tabular-nums">
              <thead>
                <tr className="border-b border-[var(--hairline)]">
                  <th className="py-2 pe-3 small-caps-label text-start">
                    {t('eval.colConfig')}
                  </th>
                  <th className="py-2 px-3 small-caps-label text-end">RECALL@1</th>
                  <th className="py-2 px-3 small-caps-label text-end">RECALL@3</th>
                  <th className="py-2 px-3 small-caps-label text-end">RECALL@5</th>
                  <th className="py-2 ps-3 small-caps-label text-end">MRR</th>
                </tr>
              </thead>
              <tbody>
                {retrieverRows.map((row, rIdx) => (
                  <tr key={rIdx} className="h-[42px] border-b border-[var(--hairline)]">
                    <td className="py-2 pe-3 font-medium text-[var(--text-1)]">
                      {localize(row.config)}
                    </td>
                    {['r1', 'r3', 'r5', 'mrr'].map((colKey) => {
                      const isBest = row.best?.[colKey]
                      return (
                        <td
                          key={colKey}
                          className={`py-2 px-3 text-end ${
                            isBest
                              ? 'font-bold text-[var(--accent)]'
                              : 'text-[var(--text-2)]'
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

        {/* Threshold Distribution Plot */}
        <JuriCard
          icon="confidence"
          label={t('eval.thresholdHeader')}
          className="lg:col-span-5"
          footer={<span>{t('eval.thresholdFooter')}</span>}
        >
          <div className="pt-2">
            <svg viewBox="0 0 320 130" className="w-full h-32 overflow-visible">
              <line
                x1="10"
                y1="105"
                x2="310"
                y2="105"
                stroke="var(--hairline)"
                strokeWidth="1"
              />

              <path
                d="M 15 105 Q 65 28 135 105"
                fill="var(--sunken)"
                stroke="var(--text-3)"
                strokeWidth="1.5"
              />
              <text x="35" y="42" fill="var(--text-2)" fontSize="10">
                {t('eval.outOfScopeCurve')}
              </text>

              <path
                d="M 165 105 Q 235 18 305 105"
                fill="var(--accent-wash)"
                stroke="var(--accent)"
                strokeWidth="1.5"
              />
              <text x="195" y="34" fill="var(--accent)" fontSize="10" fontWeight="600">
                {t('eval.coveredCurve')}
              </text>

              <line
                x1="154"
                y1="12"
                x2="154"
                y2="110"
                stroke="var(--ambre)"
                strokeWidth="1.5"
                strokeDasharray="3 2"
              />
              <text x="125" y="10" fill="var(--ambre)" fontSize="10" fontWeight="600">
                {t('eval.thresholdLabel')}
              </text>

              <text x="15" y="122" fill="var(--text-3)" fontSize="10">
                0.00
              </text>
              <text x="145" y="122" fill="var(--ambre)" fontSize="10">
                0.58
              </text>
              <text x="290" y="122" fill="var(--text-3)" fontSize="10">
                1.00
              </text>
            </svg>
          </div>
        </JuriCard>
      </div>

      {/* Per-question evaluation table */}
      <JuriCard
        icon="citation"
        label={t('eval.perQuestionHeader')}
        actions={
          <div className="flex items-center gap-1 flex-wrap">
            {[
              { id: 'all', label: t('eval.filterAll') },
              { id: 'reussie', label: t('eval.filterPassed') },
              { id: 'refus_correct', label: t('eval.filterCorrectRefusal') },
              { id: 'ignoree', label: t('eval.filterSkipped') },
              { id: 'echec', label: t('eval.filterFailed') },
            ].map((vf) => (
              <button
                key={vf.id}
                type="button"
                onClick={() => setVerdictFilter(vf.id)}
                className={`btn-chip px-2.5 py-0.5 text-[11.5px] ${
                  verdictFilter === vf.id ? 'btn-chip-active' : ''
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
                <th className="py-2 pe-3 small-caps-label text-start">
                  {t('eval.colQuestion')}
                </th>
                <th className="py-2 px-3 small-caps-label text-start">
                  {t('eval.colType')}
                </th>
                <th className="py-2 px-3 small-caps-label text-start">
                  {t('eval.colExpected')}
                </th>
                <th className="py-2 px-3 small-caps-label text-center">
                  {t('eval.colRankObtained')}
                </th>
                <th className="py-2 ps-3 small-caps-label text-end">
                  {t('eval.colVerdict')}
                </th>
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
                      {localize(q.question)}
                    </span>
                  </td>
                  <td className="py-2 px-3">
                    <span className="px-2 py-0.5 rounded-full bg-[var(--sunken)] border border-[var(--hairline)] text-[11.5px] text-[var(--text-2)] whitespace-nowrap">
                      {localize(q.type)}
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
                    <StatusPill
                      status={q.verdict}
                      label={localize(q.verdict_label)}
                    />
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
