import { useState, useEffect, useCallback } from 'react'
import { Icon } from '../primitives/Icons'
import {
  EntityChip,
  StatusPill,
  JuriCard,
  SignatureScrollPane,
  LoadingState,
  EmptyState,
  ErrorState,
  NotAvailableState,
  Callout,
} from '../primitives/Primitives'
import { useLocale } from '../../i18n'
import {
  getCorpusStats,
  runCollection,
  listReviewItems,
  submitReviewDecision,
  listEvalRuns,
  getEvalRun,
  runEvaluation,
} from '../../api/client'
import { compareEvalRuns } from '../../api/adapters'

function robotsStatusMeta(robotsAllowed, t) {
  if (robotsAllowed === 1) {
    return { status: 'conforme', label: t('collect.robotsAllowed') }
  }
  if (robotsAllowed === 0) {
    return { status: 'bloque', label: t('collect.robotsBlocked') }
  }
  return { status: 'indetermine', label: t('collect.robotsUnknown') }
}

function collectKpiList(stats, t) {
  return [
    { key: 'texts', label: t('collect.kpiTexts'), val: stats.legal_texts },
    { key: 'docs', label: t('collect.kpiDocuments'), val: stats.source_documents },
    { key: 'articles', label: t('collect.kpiArticles'), val: stats.articles },
    {
      key: 'versions',
      label: t('collect.kpiVersions'),
      val: stats.versions_in_force,
      sub: t('collect.kpiVersionsTotal', {
        inForce: stats.versions_in_force,
        total: stats.article_versions,
      }),
    },
    { key: 'abrogated', label: t('collect.kpiAbrogated'), val: stats.abrogated_articles },
    { key: 'relations', label: t('collect.kpiRelations'), val: stats.text_relations },
    { key: 'fts', label: t('collect.kpiFts'), val: stats.fts_rows },
    { key: 'units', label: t('collect.kpiUnits'), val: stats.structural_units },
  ]
}

// @feature F1.1  CollectePage - live corpus inventory, source registry and collection trigger wired to /api/corpus/stats and /api/collect/run
// @tests   frontend/tests/AtelierPages.test.jsx
// @demo    npm run dev
export function CollectePage({ onOpenRevue }) {
  /**
   * Display real corpus statistics and registered legal sources from GET /api/corpus/stats,
   * and trigger collection via POST /api/collect/run with honest 501 handling when F1.5 is pending.
   *
   * Example:
   *   <CollectePage onOpenRevue={() => setActivePage('revue')} />
   */
  const { t, formatNumber } = useLocale()
  const [retryTick, setRetryTick] = useState(0)
  const [statsState, setStatsState] = useState({
    fetchId: -1,
    data: null,
    error: null,
  })
  const [selectedSource, setSelectedSource] = useState('')
  const [dryRun, setDryRun] = useState(true)
  const [runBusy, setRunBusy] = useState(false)
  const [runOutcome, setRunOutcome] = useState(null)

  useEffect(() => {
    const controller = new AbortController()
    const currentId = retryTick
    getCorpusStats({ signal: controller.signal })
      .then((data) => {
        setStatsState({ fetchId: currentId, data, error: null })
      })
      .catch((err) => {
        if (err?.name === 'AbortError') return
        setStatsState({ fetchId: currentId, data: null, error: err })
      })
    return () => controller.abort()
  }, [retryTick])

  const stats = statsState.data
  const statsLoading = statsState.fetchId !== retryTick && !stats
  const statsError = statsState.fetchId === retryTick ? statsState.error : null

  const handleRunCollection = async () => {
    setRunBusy(true)
    setRunOutcome(null)
    try {
      const result = await runCollection({
        source: selectedSource || null,
        dry_run: dryRun,
      })
      setRunOutcome({ kind: 'ok', result })
      setRetryTick((n) => n + 1)
    } catch (err) {
      setRunOutcome({ kind: 'error', error: err })
    } finally {
      setRunBusy(false)
    }
  }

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

        <div className="flex items-center gap-2.5 flex-wrap text-[13px]">
          <select
            aria-label={t('collect.sourceSelectLabel')}
            value={selectedSource}
            onChange={(e) => setSelectedSource(e.target.value)}
            className="input-shell h-9 px-2.5 rounded-[8px] bg-[var(--raised)] text-[var(--text-1)]"
          >
            <option value="">{t('collect.sourceAll')}</option>
            {(stats?.source_list || []).map((src) => (
              <option key={src.id} value={src.name}>
                {src.name}
              </option>
            ))}
          </select>

          <label className="inline-flex items-center gap-1.5 text-[var(--text-2)] cursor-pointer select-none">
            <input
              type="checkbox"
              checked={dryRun}
              onChange={(e) => setDryRun(e.target.checked)}
              className="rounded border-[var(--hairline)]"
            />
            <span>{t('collect.dryRunLabel')}</span>
          </label>

          <button
            type="button"
            onClick={() => setRetryTick((n) => n + 1)}
            className="btn-secondary h-9 px-3 text-[13px]"
          >
            {t('collect.refreshStats')}
          </button>

          {onOpenRevue && (
            <button
              type="button"
              onClick={onOpenRevue}
              className="btn-secondary h-9 px-3 text-[13px]"
            >
              {t('collect.openReviewQueue')}
            </button>
          )}

          <button
            type="button"
            disabled={runBusy}
            onClick={handleRunCollection}
            className="btn-primary h-9 px-4 text-[13.5px] disabled:opacity-50"
          >
            <Icon name="collect" size={16} />
            <span>
              {runBusy ? t('collect.runningCollect') : t('collect.startCollect')}
            </span>
          </button>
        </div>
      </div>

      {/* Triggered Collection Run Feedback (501 / Error / 200) */}
      {runOutcome?.kind === 'error' && runOutcome.error?.isNotAvailable && (
        <NotAvailableState
          feature={runOutcome.error.feature || 'F1.5'}
          owner={runOutcome.error.owner || 'Souki'}
        />
      )}

      {runOutcome?.kind === 'error' && !runOutcome.error?.isNotAvailable && (
        <ErrorState
          title={t('collect.title')}
          body={runOutcome.error?.message || t('state.errorTitle')}
        />
      )}

      {runOutcome?.kind === 'ok' && (
        <Callout
          variant="info"
          title={t('collect.runSuccessTitle')}
          body={t('collect.runSuccessBody', {
            status: runOutcome.result?.status || 'ok',
            source: runOutcome.result?.source || t('collect.sourceAll'),
            count: formatNumber(runOutcome.result?.documents_processed ?? 0),
          })}
        />
      )}

      {statsLoading && <LoadingState label={t('state.loading')} />}

      {!statsLoading && statsError && (
        <ErrorState
          title={t('collect.statsErrorTitle')}
          body={statsError.message}
          onRetry={() => setRetryTick((n) => n + 1)}
        />
      )}

      {stats && (
        <>
          {/* Live Corpus Inventory KPIs */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            {collectKpiList(stats, t).map((kpi) => (
              <div
                key={kpi.key}
                className="p-3.5 rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)]"
              >
                <div className="small-caps-label">{kpi.label}</div>
                <div className="text-[22px] font-semibold font-mono-code text-[var(--text-1)] tabular-nums mt-1">
                  {formatNumber(kpi.val)}
                </div>
                {kpi.sub && (
                  <div className="text-[11.5px] text-[var(--text-3)] mt-0.5 tabular-nums">
                    {kpi.sub}
                  </div>
                )}
              </div>
            ))}
          </div>

          {/* Breakdown + Sources Registry */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
            <JuriCard
              icon="under-hood"
              label={t('collect.breakdownHeader')}
              className="lg:col-span-5"
            >
              <div className="space-y-4 text-[13px]">
                <div className="space-y-1.5">
                  <div className="small-caps-label">{t('collect.byKind')}</div>
                  <div className="flex flex-wrap gap-1.5">
                    {Object.entries(stats.kinds || {}).map(([k, count]) => (
                      <span
                        key={k}
                        className="px-2.5 py-1 rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)] font-mono-code text-[12px] text-[var(--text-1)] tabular-nums"
                      >
                        {k}: {formatNumber(count)}
                      </span>
                    ))}
                  </div>
                </div>

                <div className="space-y-1.5">
                  <div className="small-caps-label">{t('collect.byLanguage')}</div>
                  <div className="flex flex-wrap gap-1.5">
                    {Object.entries(stats.languages || {}).map(([lang, count]) => (
                      <span
                        key={lang}
                        className="px-2.5 py-1 rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)] font-mono-code text-[12px] text-[var(--text-1)] uppercase tabular-nums"
                      >
                        {lang}: {formatNumber(count)}
                      </span>
                    ))}
                  </div>
                </div>

                <div className="space-y-1.5">
                  <div className="small-caps-label">{t('collect.embeddingsLabel')}</div>
                  {Object.keys(stats.embedding_models || {}).length === 0 ? (
                    <p className="text-[12.5px] text-[var(--text-3)]">
                      {t('collect.noEmbeddings')}
                    </p>
                  ) : (
                    <div className="space-y-1">
                      {Object.entries(stats.embedding_models).map(([model, count]) => (
                        <div
                          key={model}
                          className="flex items-center justify-between gap-2 px-2.5 py-1.5 rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)]"
                        >
                          <code className="font-mono-code text-[11.5px] text-[var(--text-2)] break-all">
                            {model}
                          </code>
                          <span className="font-mono-code text-[12px] text-[var(--text-1)] tabular-nums shrink-0">
                            {formatNumber(count)}
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </JuriCard>

            <JuriCard
              icon="lock"
              label={t('collect.sourcesHeader')}
              className="lg:col-span-7"
            >
              {(stats.source_list || []).length === 0 ? (
                <EmptyState title={t('collect.noSources')} />
              ) : (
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
                          {t('collect.colDocs')}
                        </th>
                      </tr>
                    </thead>
                    <tbody>
                      {stats.source_list.map((src) => {
                        const robots = robotsStatusMeta(src.robots_allowed, t)
                        return (
                          <tr
                            key={src.id}
                            className="border-b border-[var(--hairline)] align-top"
                          >
                            <td className="py-2.5 pe-3">
                              <div className="font-medium text-[var(--text-1)]">
                                {src.name}
                              </div>
                              {src.base_url && (
                                <a
                                  href={src.base_url}
                                  target="_blank"
                                  rel="noreferrer"
                                  className="text-[11.5px] text-[var(--accent)] hover:underline"
                                >
                                  <code>{src.base_url}</code>
                                </a>
                              )}
                              {src.notes && (
                                <div className="text-[11.5px] text-[var(--text-3)] mt-0.5">
                                  {src.notes}
                                </div>
                              )}
                            </td>
                            <td className="py-2.5 px-3 text-[var(--text-2)]">
                              {src.licence || '—'}
                            </td>
                            <td className="py-2.5 px-3">
                              <StatusPill status={robots.status} label={robots.label} />
                            </td>
                            <td className="py-2.5 ps-3 text-end font-mono-code text-[var(--text-1)] tabular-nums">
                              {formatNumber(src.document_count)}
                            </td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </JuriCard>
          </div>
        </>
      )}
    </SignatureScrollPane>
  )
}

const REVIEW_KINDS = [
  { kind: 'relation', labelKey: 'review.catRelations' },
  { kind: 'rule_card', labelKey: 'review.catRules' },
  { kind: 'concept_tag', labelKey: 'review.catConcepts' },
  { kind: 'boundary', labelKey: 'review.catBoundaries' },
]

function kindProgressStats(progress, kind) {
  const counts = progress?.[kind] || {}
  const open = Number(counts.open || 0)
  const accepted = Number(counts.accepted || 0)
  const rejected = Number(counts.rejected || 0)
  const edited = Number(counts.edited || 0)
  const done = accepted + rejected + edited
  const total = open + done
  const pct = total > 0 ? Math.round((done / total) * 100) : 0
  return { total, done, pct }
}

function ReviewTriageWorkspace({
  currentItem,
  reviewerName,
  editMode,
  editText,
  onChangeEditText,
  onStartEdit,
  onCancelEdit,
  onDecide,
  onSkip,
  submitBusy,
  submitError,
  narrowPaneTab,
  onChangeNarrowPaneTab,
  paneOpen,
  t,
}) {
  const { formatText } = useLocale()
  if (!currentItem) {
    return (
      <EmptyState
        title={t('review.emptyQueueTitle')}
        body={t('review.emptyQueueBody')}
      />
    )
  }

  const kindLabelKey =
    REVIEW_KINDS.find((k) => k.kind === currentItem.kind)?.labelKey ||
    'review.catRelations'

  return (
    <>
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <div className="inline-flex rounded-[8px] p-0.5 bg-[var(--sunken)] border border-[var(--hairline)] text-[12px]">
          {[
            { id: 'both', label: `${t('review.tabSource')} + ${t('review.tabExtraction')}` },
            { id: 'source', label: t('review.tabSource') },
            { id: 'extraction', label: t('review.tabExtraction') },
          ].map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => onChangeNarrowPaneTab(tab.id)}
              className={`px-2.5 py-1 rounded-[6px] cursor-pointer ${
                narrowPaneTab === tab.id
                  ? 'bg-[var(--raised)] text-[var(--text-1)] font-medium'
                  : 'text-[var(--text-2)]'
              }`}
            >
              {tab.label}
            </button>
          ))}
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
        {(narrowPaneTab === 'both' || narrowPaneTab === 'source') && (
          <JuriCard
            icon="source-page"
            label={t('review.sourceCardLabel')}
            footer={
              <span className="font-mono-code text-[11.5px]">
                {[
                  currentItem.source_document_id != null
                    ? t('review.sourceDocLabel', { id: currentItem.source_document_id })
                    : null,
                  currentItem.source_page != null
                    ? t('review.pageLabel', { page: currentItem.source_page })
                    : null,
                ]
                  .filter(Boolean)
                  .join(' · ') || t('review.sourceCardLabel')}
              </span>
            }
          >
            {currentItem.evidence ? (
              <p
                className="font-serif-law text-[16px] leading-[26px] text-[var(--text-1)] bg-[var(--accent-wash-subtle)] p-3 rounded-[8px] border-s-2 border-[var(--accent)]"
                lang="fr"
              >
                {currentItem.evidence}
              </p>
            ) : (
              <p className="text-[13px] text-[var(--text-3)]">{t('review.noEvidence')}</p>
            )}
          </JuriCard>
        )}

        {(narrowPaneTab === 'both' || narrowPaneTab === 'extraction') && (
          <JuriCard
            icon="review"
            label={`${t('review.extractionCardLabel')} (${t(kindLabelKey).toUpperCase()})`}
            actions={
              <span className="inline-flex items-center gap-1 text-[11.5px] font-mono-code text-[var(--text-3)]">
                {currentItem.status === 'accepted' ? (
                  <>
                    <Icon name="seal-verified" size={13} filled />
                    <span>{t('review.validatedBy')} {reviewerName}</span>
                  </>
                ) : (
                  <span>{currentItem.status}</span>
                )}
              </span>
            }
          >
            <div className="space-y-3 text-[14px]">
              <div className="flex items-center gap-2 flex-wrap">
                <EntityChip
                  variant="concept"
                  label={t('review.itemIdLabel', { id: currentItem.item_id })}
                />
                <span className="text-[12px] font-mono-code text-[var(--text-3)]">
                  {currentItem.kind}
                </span>
              </div>

              <p className="text-[14px] leading-[22px] text-[var(--text-1)]">
                {formatText(currentItem.summary)}
              </p>

              {editMode && (
                <div className="pt-2 border-t border-[var(--hairline)] space-y-2">
                  <label
                    htmlFor="review-edit-text"
                    className="block text-[12px] text-[var(--text-2)]"
                  >
                    {t('review.editFieldLabel')}
                  </label>
                  <textarea
                    id="review-edit-text"
                    rows={3}
                    value={editText}
                    onChange={(e) => onChangeEditText(e.target.value)}
                    className="w-full p-2.5 rounded-[8px] input-shell bg-[var(--sunken)] text-[13px] text-[var(--text-1)]"
                  />
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      disabled={submitBusy || !editText.trim()}
                      onClick={() => onDecide('edit', editText.trim())}
                      className="btn-primary h-8 px-3 text-[12.5px] disabled:opacity-50"
                    >
                      {t('review.saveEdit')}
                    </button>
                    <button
                      type="button"
                      onClick={onCancelEdit}
                      className="btn-ghost h-8 px-3 text-[12.5px]"
                    >
                      {t('review.cancelEdit')}
                    </button>
                  </div>
                </div>
              )}
            </div>
          </JuriCard>
        )}
      </div>

      {submitError && (
        <ErrorState
          title={t('review.decisionError')}
          body={submitError.message}
        />
      )}

      {/* Action Bar */}
      <div className="rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-3.5 flex items-center justify-between flex-wrap gap-3">
        <div className="flex items-center gap-2 flex-wrap">
          <button
            type="button"
            disabled={submitBusy}
            onClick={() => onDecide('accept')}
            className="btn-primary h-9 px-4 text-[13.5px] disabled:opacity-50"
          >
            <span>{submitBusy ? t('review.submitting') : t('review.accept')}</span>
            <kbd className="px-1.5 py-0.5 rounded bg-[var(--canvas)]/20 text-[11px] font-mono-code">
              A
            </kbd>
          </button>

          <button
            type="button"
            disabled={submitBusy}
            onClick={onStartEdit}
            className="btn-secondary h-9 px-3.5 text-[13px] disabled:opacity-50"
          >
            <span>{t('review.edit')}</span>
            <kbd className="px-1.5 py-0.5 rounded bg-[var(--sunken)] border border-[var(--hairline)] text-[11px] font-mono-code">
              E
            </kbd>
          </button>

          <button
            type="button"
            disabled={submitBusy}
            onClick={() => onDecide('reject')}
            className="btn-secondary h-9 px-3.5 text-[13px] hover:text-[var(--rouille)] disabled:opacity-50"
          >
            <span>{t('review.reject')}</span>
            <kbd className="px-1.5 py-0.5 rounded bg-[var(--sunken)] text-[11px] font-mono-code">
              R
            </kbd>
          </button>
        </div>

        <button
          type="button"
          onClick={onSkip}
          className="btn-ghost h-9 px-3 text-[13px]"
        >
          <span>{t('review.skip')}</span>
          <kbd className="px-1.5 py-0.5 rounded bg-[var(--sunken)] border border-[var(--hairline)] text-[11px] font-mono-code">
            S
          </kbd>
        </button>
      </div>
    </>
  )
}

// @feature F2.6  RevuePage - human review triage workspace wired to /api/review/items and /api/review/{kind}/{id}
// @tests   frontend/tests/AtelierPages.test.jsx
// @demo    npm run dev
export function RevuePage({ paneOpen = false }) {
  /**
   * Load queued extractions from GET /api/review/items, show progress by ReviewKind,
   * handle HTTP 501 honestly when F2.6 is pending, and submit accept/edit/reject decisions.
   *
   * Example:
   *   <RevuePage paneOpen={false} />
   */
  const { t, formatNumber } = useLocale()
  const [kindFilter, setKindFilter] = useState('all')
  const [statusFilter, setStatusFilter] = useState('open')
  const [selectedIdx, setSelectedIdx] = useState(0)
  const [reviewerName, setReviewerName] = useState(() => {
    try {
      return localStorage.getItem('juri_reviewer_name') || 'reviewer-1'
    } catch {
      return 'reviewer-1'
    }
  })
  const [editMode, setEditMode] = useState(false)
  const [editText, setEditText] = useState('')
  const [narrowPaneTab, setNarrowPaneTab] = useState('both')
  const [retryTick, setRetryTick] = useState(0)
  const [submitBusy, setSubmitBusy] = useState(false)
  const [submitError, setSubmitError] = useState(null)

  const queryKey = `${kindFilter}|${statusFilter}|${retryTick}`
  const [queueState, setQueueState] = useState({
    queryKey: '',
    items: [],
    progress: {},
    error: null,
  })

  useEffect(() => {
    const controller = new AbortController()
    const currentKey = queryKey
    listReviewItems({
      kind: kindFilter === 'all' ? null : kindFilter,
      status: statusFilter,
      signal: controller.signal,
    })
      .then((res) => {
        setQueueState({
          queryKey: currentKey,
          items: res?.items || [],
          progress: res?.progress || {},
          error: null,
        })
      })
      .catch((err) => {
        if (err?.name === 'AbortError') return
        setQueueState({
          queryKey: currentKey,
          items: [],
          progress: {},
          error: err,
        })
      })
    return () => controller.abort()
  }, [queryKey, kindFilter, statusFilter])

  const loading = queueState.queryKey !== queryKey
  const queueError = queueState.queryKey === queryKey ? queueState.error : null
  const items = queueState.items
  const progress = queueState.progress
  const safeIdx = items.length > 0 ? Math.min(selectedIdx, items.length - 1) : 0
  const currentItem = items[safeIdx] || null

  const handleReviewerChange = (nextVal) => {
    setReviewerName(nextVal)
    try {
      localStorage.setItem('juri_reviewer_name', nextVal)
    } catch {
      // Ignore storage write errors
    }
  }

  const handleDecide = useCallback(
    async (action, editedText = null) => {
      if (!currentItem || submitBusy) return
      setSubmitBusy(true)
      setSubmitError(null)
      try {
        await submitReviewDecision(currentItem.kind, currentItem.item_id, {
          decision: action,
          reviewer: reviewerName.trim() || 'reviewer-1',
          edited_text: action === 'edit' ? editedText : null,
        })
        setEditMode(false)
        setEditText('')
        setRetryTick((n) => n + 1)
      } catch (err) {
        setSubmitError(err)
      } finally {
        setSubmitBusy(false)
      }
    },
    [currentItem, reviewerName, submitBusy]
  )

  const handleSkip = useCallback(() => {
    setEditMode(false)
    setSelectedIdx((i) => Math.min(Math.max(items.length - 1, 0), i + 1))
  }, [items.length])

  const startEdit = useCallback(() => {
    if (!currentItem) return
    setEditMode((prev) => {
      const next = !prev
      if (next) setEditText(currentItem.summary || '')
      return next
    })
  }, [currentItem])

  useEffect(() => {
    const onKey = (e) => {
      const tag = document.activeElement?.tagName?.toLowerCase()
      if (tag === 'input' || tag === 'textarea' || tag === 'select') return
      if (!currentItem) return
      if (e.key === 'j' || e.key === 'J') {
        setEditMode(false)
        setSelectedIdx((i) => Math.min(items.length - 1, i + 1))
      } else if (e.key === 'k' || e.key === 'K') {
        setEditMode(false)
        setSelectedIdx((i) => Math.max(0, i - 1))
      } else if (e.key === 'a' || e.key === 'A') {
        handleDecide('accept')
      } else if (e.key === 'e' || e.key === 'E') {
        startEdit()
      } else if (e.key === 'r' || e.key === 'R') {
        handleDecide('reject')
      } else if (e.key === 's' || e.key === 'S') {
        handleSkip()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [currentItem, items.length, handleDecide, handleSkip, startEdit])

  return (
    <SignatureScrollPane className="p-6 max-w-[1320px] mx-auto w-full space-y-5">
      {/* Header */}
      <div className="flex items-end justify-between gap-4 flex-wrap pb-4 border-b border-[var(--hairline)]">
        <div>
          <div className="small-caps-label mb-1">{t('review.kicker')}</div>
          <h1 className="font-serif-law text-[28px] leading-[34px] text-[var(--text-1)]">
            {t('review.title')}
          </h1>
          <p className="text-[14px] text-[var(--text-2)]">{t('review.subtitle')}</p>
        </div>

        <div className="flex items-center gap-3 flex-wrap text-[13px]">
          <div className="flex items-center gap-1.5">
            <label htmlFor="review-status-filter" className="text-[var(--text-3)]">
              {t('review.filterStatus')} :
            </label>
            <select
              id="review-status-filter"
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value)
                setSelectedIdx(0)
              }}
              className="input-shell h-8 px-2 rounded-[8px] bg-[var(--raised)] text-[var(--text-1)]"
            >
              <option value="open">{t('review.statusOpen')}</option>
              <option value="accepted">{t('review.statusAccepted')}</option>
              <option value="rejected">{t('review.statusRejected')}</option>
              <option value="edited">{t('review.statusEdited')}</option>
              <option value="all">{t('review.statusAll')}</option>
            </select>
          </div>

          <div className="flex items-center gap-2">
            <span className="text-[var(--text-3)]">{t('review.reviewerLabel')}</span>
            <div className="input-shell h-8 px-2.5 rounded-[8px] flex items-center">
              <input
                type="text"
                value={reviewerName}
                onChange={(e) => handleReviewerChange(e.target.value)}
                aria-label={t('review.reviewerAria')}
                className="bg-transparent text-[13px] text-[var(--text-1)] font-medium w-36"
              />
            </div>
          </div>
        </div>
      </div>

      {loading && <LoadingState label={t('state.loading')} />}

      {!loading && queueError?.isNotAvailable && (
        <NotAvailableState
          feature={queueError.feature || 'F2.6'}
          owner={queueError.owner || 'Souki'}
          onRetry={() => setRetryTick((n) => n + 1)}
        />
      )}

      {!loading && queueError && !queueError.isNotAvailable && (
        <ErrorState
          title={t('review.errorTitle')}
          body={queueError.message}
          onRetry={() => setRetryTick((n) => n + 1)}
        />
      )}

      {!loading && !queueError && (
        <>
          {/* Progress Overview Cards from live progress map */}
          <div
            style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))' }}
            className="grid gap-3"
          >
            {REVIEW_KINDS.map((cat) => {
              const active = kindFilter === cat.kind
              const stats = kindProgressStats(progress, cat.kind)
              return (
                <button
                  key={cat.kind}
                  type="button"
                  onClick={() => {
                    setKindFilter(active ? 'all' : cat.kind)
                    setSelectedIdx(0)
                    setEditMode(false)
                  }}
                  className={`p-3.5 rounded-[12px] border text-start transition-colors cursor-pointer space-y-2 ${
                    active
                      ? 'bg-[var(--raised)] border-[var(--accent-border)] ring-2 ring-[var(--accent-wash)]'
                      : 'bg-[var(--raised)] border-[var(--hairline)] hover:bg-[var(--hover-wash)]'
                  }`}
                >
                  <div className="space-y-0.5">
                    <div className="font-medium text-[13px] text-[var(--text-1)] leading-snug">
                      {t(cat.labelKey)}
                    </div>
                    <div className="text-[12px] text-[var(--accent)] font-mono-code tabular-nums">
                      {t('review.progressSummary', {
                        done: formatNumber(stats.done),
                        total: formatNumber(stats.total),
                      })}
                    </div>
                  </div>
                  <div className="h-1.5 w-full rounded-full bg-[var(--sunken)] overflow-hidden">
                    <div
                      className="h-full bg-[var(--accent)] rounded-full"
                      style={{ width: `${stats.pct}%` }}
                    />
                  </div>
                </button>
              )
            })}
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
            {/* Queue list */}
            <div className="lg:col-span-4 rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-3 space-y-2">
              <div className="flex items-center justify-between gap-2 flex-wrap px-1">
                <span className="small-caps-label">
                  {t('review.queueHeader', { count: items.length })}
                </span>
                <span className="text-[11px] font-mono-code text-[var(--text-3)]">
                  {t('review.navigateHint')}
                </span>
              </div>

              {items.map((it, idx) => {
                const isSelected =
                  it.kind === currentItem?.kind && it.item_id === currentItem?.item_id
                return (
                  <button
                    key={`${it.kind}-${it.item_id}`}
                    type="button"
                    onClick={() => {
                      setSelectedIdx(idx)
                      setEditMode(false)
                    }}
                    className={`w-full p-3 rounded-[10px] text-start border transition-colors cursor-pointer space-y-1 ${
                      isSelected
                        ? 'bg-[var(--sunken)] border-[var(--text-3)]'
                        : 'bg-transparent border-transparent hover:bg-[var(--hover-wash)]'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2 text-[12px] flex-wrap">
                      <span className="font-semibold text-[var(--accent)]">
                        {it.kind} #{it.item_id}
                      </span>
                      <span className="text-[var(--text-3)] font-mono-code">
                        {it.status}
                      </span>
                    </div>
                    <div className="text-[13.5px] font-medium text-[var(--text-1)] line-clamp-2">
                      {it.summary}
                    </div>
                  </button>
                )
              })}
            </div>

            <div className="lg:col-span-8 space-y-4 min-w-0">
              <ReviewTriageWorkspace
                currentItem={currentItem}
                reviewerName={reviewerName}
                editMode={editMode}
                editText={editText}
                onChangeEditText={setEditText}
                onStartEdit={startEdit}
                onCancelEdit={() => setEditMode(false)}
                onDecide={handleDecide}
                onSkip={handleSkip}
                submitBusy={submitBusy}
                submitError={submitError}
                narrowPaneTab={narrowPaneTab}
                onChangeNarrowPaneTab={setNarrowPaneTab}
                paneOpen={paneOpen}
                t={t}
              />
            </div>
          </div>
        </>
      )}
    </SignatureScrollPane>
  )
}

function SplitBadge({ split, t }) {
  const isHeldout = split === 'heldout'
  return (
    <span
      className={`px-2 py-0.5 rounded-full text-[10.5px] font-mono-code font-semibold border ${
        isHeldout
          ? 'bg-[var(--ambre-wash)] border-[var(--ambre-border)] text-[var(--ambre)]'
          : 'bg-[var(--accent-wash-subtle)] border-[var(--accent-border)] text-[var(--accent)]'
      }`}
    >
      {isHeldout ? t('eval.badgeHeldout') : t('eval.badgeDev')}
    </span>
  )
}

function formatMetricPct(val, summaryN, notComputableLabel) {
  if (val === null || val === undefined || summaryN === 0) return notComputableLabel
  return `${(Number(val) * 100).toFixed(1)}%`
}

function formatNullablePct(val, notComputableLabel) {
  if (val === null || val === undefined) return notComputableLabel
  return `${(Number(val) * 100).toFixed(1)}%`
}

// @feature F6.6  EvaluationPage - benchmark runner wired to /api/eval/* with Dev/Held-out split, skipped count, and run comparison
// @tests   frontend/tests/AtelierPages.test.jsx
// @demo    npm run dev
export function EvaluationPage() {
  /**
   * List saved evaluation runs, start new retrieval/LLM benchmark runs with strict dev vs held-out separation,
   * inspect stratified and per-question outcomes, and compare two same-split runs.
   *
   * Example:
   *   <EvaluationPage />
   */
  const { t } = useLocale()
  const [splitTab, setSplitTab] = useState('all')
  const [selectedRunId, setSelectedRunId] = useState(null)
  const [statusFilter, setStatusFilter] = useState('all')
  const [showCompareRuns, setShowCompareRuns] = useState(false)
  const [compareIds, setCompareIds] = useState({ before: null, after: null })

  const [formConfig, setFormConfig] = useState({
    name: 'bm25-dev-check',
    retriever: 'hybrid',
    split: 'dev',
    k: 10,
    use_llm: false,
  })
  const [heldoutConfirmed, setHeldoutConfirmed] = useState(false)
  const [runBusy, setRunBusy] = useState(false)
  const [runError, setRunError] = useState(null)

  const [runsRetry, setRunsRetry] = useState(0)
  const [runsState, setRunsState] = useState({
    fetchId: -1,
    runs: [],
    error: null,
  })

  const [reportCache, setReportCache] = useState({})
  const [reportErrorState, setReportErrorState] = useState({ id: null, error: null })
  const [reportRetry, setReportRetry] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    const currentId = runsRetry
    listEvalRuns({ signal: controller.signal })
      .then((res) => {
        setRunsState({ fetchId: currentId, runs: res?.runs || [], error: null })
      })
      .catch((err) => {
        if (err?.name === 'AbortError') return
        setRunsState({ fetchId: currentId, runs: [], error: err })
      })
    return () => controller.abort()
  }, [runsRetry])

  const allRuns = runsState.runs
  const runsLoading = runsState.fetchId !== runsRetry
  const runsError = runsState.fetchId === runsRetry ? runsState.error : null

  const filteredRuns = allRuns.filter((r) => {
    const rSplit = r.split || r.config?.split || 'dev'
    if (splitTab !== 'all' && rSplit !== splitTab) return false
    return true
  })

  const activeRunId =
    selectedRunId && filteredRuns.some((r) => r.id === selectedRunId)
      ? selectedRunId
      : filteredRuns[0]?.id ?? null

  useEffect(() => {
    if (!activeRunId || reportCache[activeRunId]) return
    const controller = new AbortController()
    getEvalRun(activeRunId, { signal: controller.signal })
      .then((rep) => {
        setReportCache((prev) => ({ ...prev, [activeRunId]: rep }))
        setReportErrorState({ id: null, error: null })
      })
      .catch((err) => {
        if (err?.name === 'AbortError') return
        setReportErrorState({ id: activeRunId, error: err })
      })
    return () => controller.abort()
  }, [activeRunId, reportCache, reportRetry])

  const compareBeforeId = compareIds.before ?? allRuns[1]?.id ?? null
  const compareAfterId = compareIds.after ?? allRuns[0]?.id ?? null

  useEffect(() => {
    if (!showCompareRuns) return
    const controller = new AbortController()
    ;[compareBeforeId, compareAfterId].forEach((rid) => {
      if (rid && !reportCache[rid]) {
        getEvalRun(rid, { signal: controller.signal })
          .then((rep) => {
            setReportCache((prev) => ({ ...prev, [rid]: rep }))
          })
          .catch(() => {})
      }
    })
    return () => controller.abort()
  }, [showCompareRuns, compareBeforeId, compareAfterId, reportCache])

  const handleStartRun = async (e) => {
    e.preventDefault()
    if (formConfig.split === 'heldout' && !heldoutConfirmed) return
    setRunBusy(true)
    setRunError(null)
    try {
      const report = await runEvaluation({
        config: {
          ...formConfig,
          k: Number(formConfig.k) || 10,
        },
        store: true,
      })
      if (report?.run_id) {
        setReportCache((prev) => ({ ...prev, [report.run_id]: report }))
        setSelectedRunId(report.run_id)
      }
      setSplitTab(formConfig.split === 'heldout' ? 'heldout' : 'dev')
      setHeldoutConfirmed(false)
      setRunsRetry((n) => n + 1)
    } catch (err) {
      setRunError(err)
    } finally {
      setRunBusy(false)
    }
  }

  const activeReport = activeRunId ? reportCache[activeRunId] || null : null
  const activeSummary = activeReport?.summary || null
  const reportLoading = Boolean(
    activeRunId &&
      !activeReport &&
      reportErrorState.id !== activeRunId
  )
  const reportError =
    reportErrorState.id === activeRunId ? reportErrorState.error : null

  const outcomes = (activeReport?.outcomes || []).filter((o) => {
    if (statusFilter !== 'all' && o.status !== statusFilter) return false
    return true
  })

  const notComputable = t('eval.notComputable')
  const comparison =
    showCompareRuns && compareBeforeId && compareAfterId
      ? compareEvalRuns(reportCache[compareBeforeId], reportCache[compareAfterId])
      : null

  return (
    <SignatureScrollPane className="p-6 max-w-[1320px] mx-auto w-full space-y-6">
      {/* Header */}
      <div className="flex items-end justify-between gap-4 flex-wrap pb-4 border-b border-[var(--hairline)]">
        <div>
          <div className="small-caps-label mb-1">{t('eval.kicker')}</div>
          <h1 className="font-serif-law text-[28px] leading-[34px] text-[var(--text-1)]">
            {t('eval.title')}
          </h1>
          <p className="text-[14px] text-[var(--text-2)]">{t('eval.subtitle')}</p>
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          <button
            type="button"
            disabled={allRuns.length < 2}
            onClick={() => setShowCompareRuns((v) => !v)}
            className="btn-secondary h-9 px-3.5 text-[13px] disabled:opacity-50"
          >
            {showCompareRuns ? t('eval.hideCompareRuns') : t('eval.compareRuns')}
          </button>
        </div>
      </div>

      {/* Start New Run Card */}
      <JuriCard icon="eval" label={t('eval.startRunTitle')}>
        <form onSubmit={handleStartRun} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-[13px]">
            <div className="space-y-1">
              <label htmlFor="eval-run-name" className="block text-[12px] text-[var(--text-2)]">
                {t('eval.fieldName')}
              </label>
              <div className="input-shell h-9 px-2.5 rounded-[8px] flex items-center">
                <input
                  id="eval-run-name"
                  type="text"
                  required
                  value={formConfig.name}
                  onChange={(e) =>
                    setFormConfig((prev) => ({ ...prev, name: e.target.value }))
                  }
                  className="w-full bg-transparent text-[var(--text-1)]"
                />
              </div>
            </div>

            <div className="space-y-1">
              <label htmlFor="eval-retriever" className="block text-[12px] text-[var(--text-2)]">
                {t('eval.fieldRetriever')}
              </label>
              <select
                id="eval-retriever"
                value={formConfig.retriever}
                onChange={(e) =>
                  setFormConfig((prev) => ({ ...prev, retriever: e.target.value }))
                }
                className="w-full h-9 px-2.5 rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)] text-[var(--text-1)]"
              >
                <option value="bm25">bm25</option>
                <option value="dense">dense</option>
                <option value="hybrid">hybrid</option>
                <option value="hybrid_ontology">hybrid_ontology</option>
                <option value="hybrid_graph">hybrid_graph</option>
              </select>
            </div>

            <div className="space-y-1">
              <label htmlFor="eval-split" className="block text-[12px] text-[var(--text-2)]">
                {t('eval.fieldSplit')}
              </label>
              <select
                id="eval-split"
                value={formConfig.split}
                onChange={(e) => {
                  setFormConfig((prev) => ({ ...prev, split: e.target.value }))
                  setHeldoutConfirmed(false)
                }}
                className="w-full h-9 px-2.5 rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)] text-[var(--text-1)]"
              >
                <option value="dev">dev</option>
                <option value="heldout">heldout</option>
              </select>
            </div>

            <div className="space-y-1">
              <label htmlFor="eval-k" className="block text-[12px] text-[var(--text-2)]">
                {t('eval.fieldK')}
              </label>
              <div className="input-shell h-9 px-2.5 rounded-[8px] flex items-center">
                <input
                  id="eval-k"
                  type="number"
                  min={1}
                  max={100}
                  value={formConfig.k}
                  onChange={(e) =>
                    setFormConfig((prev) => ({ ...prev, k: e.target.value }))
                  }
                  className="w-full bg-transparent text-[var(--text-1)] tabular-nums"
                />
              </div>
            </div>
          </div>

          <div className="flex items-center justify-between gap-3 flex-wrap">
            <label className="inline-flex items-center gap-2 text-[13px] text-[var(--text-1)] cursor-pointer">
              <input
                type="checkbox"
                checked={formConfig.use_llm}
                onChange={(e) =>
                  setFormConfig((prev) => ({ ...prev, use_llm: e.target.checked }))
                }
              />
              <span>{t('eval.fieldUseLlm')}</span>
            </label>

            <button
              type="submit"
              disabled={runBusy || (formConfig.split === 'heldout' && !heldoutConfirmed)}
              className="btn-primary h-9 px-4 text-[13.5px] disabled:opacity-50"
            >
              <Icon name="eval" size={15} />
              <span>
                {runBusy ? t('eval.runningBenchmark') : t('eval.launchRunBtn')}
              </span>
            </button>
          </div>

          {formConfig.split === 'heldout' && (
            <div className="rounded-[10px] bg-[var(--ambre-wash)] border border-[var(--ambre-border)] p-3.5 space-y-2 text-[13px] text-[var(--ambre)]">
              <p className="font-medium">{t('eval.heldoutWarning')}</p>
              <label className="inline-flex items-center gap-2 text-[var(--text-1)] cursor-pointer">
                <input
                  type="checkbox"
                  checked={heldoutConfirmed}
                  onChange={(e) => setHeldoutConfirmed(e.target.checked)}
                />
                <span>{t('eval.heldoutConfirmLabel')}</span>
              </label>
            </div>
          )}

          {runError && (
            <ErrorState
              body={runError.message || String(runError)}
              onRetry={() => setRunError(null)}
            />
          )}
        </form>
      </JuriCard>

      {/* Run List + Split Tabs */}
      {runsLoading ? (
        <LoadingState />
      ) : runsError ? (
        <ErrorState
          body={runsError.message || String(runsError)}
          onRetry={() => setRunsRetry((n) => n + 1)}
        />
      ) : allRuns.length === 0 ? (
        <EmptyState
          icon="eval"
          title={t('eval.emptyRunsTitle')}
          body={t('eval.emptyRunsBody')}
        />
      ) : (
        <>
          <div className="space-y-3">
            <div className="flex items-center justify-between gap-3 flex-wrap">
              <span className="small-caps-label">{t('eval.savedRunsHeader')}</span>
              <div className="inline-flex rounded-[9px] p-0.5 bg-[var(--sunken)] border border-[var(--hairline)] text-[12.5px]">
                {[
                  { id: 'all', label: t('eval.splitAll') },
                  { id: 'dev', label: t('eval.splitDev') },
                  { id: 'heldout', label: t('eval.splitHeldout') },
                ].map((tab) => (
                  <button
                    key={tab.id}
                    type="button"
                    onClick={() => setSplitTab(tab.id)}
                    className={`px-3 py-1 rounded-[7px] cursor-pointer ${
                      splitTab === tab.id
                        ? 'bg-[var(--raised)] text-[var(--text-1)] font-medium border border-[var(--hairline)]'
                        : 'text-[var(--text-2)]'
                    }`}
                  >
                    {tab.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="flex flex-wrap gap-2">
              {filteredRuns.map((r) => {
                const rSplit = r.split || r.config?.split || 'dev'
                const active = r.id === activeRunId
                return (
                  <button
                    key={r.id}
                    type="button"
                    onClick={() => setSelectedRunId(r.id)}
                    className={`px-3 py-2 rounded-[10px] border text-start transition-colors cursor-pointer space-y-0.5 ${
                      active
                        ? 'bg-[var(--raised)] border-[var(--accent)] ring-2 ring-[var(--accent-wash)]'
                        : 'bg-[var(--raised)]/60 border-[var(--hairline)] hover:bg-[var(--raised)]'
                    }`}
                  >
                    <div className="flex items-center gap-2">
                      <span className="font-mono-code text-[12px] font-semibold text-[var(--text-1)]">
                        #{r.id} · {r.config?.name || r.started_at}
                      </span>
                      <SplitBadge split={rSplit} t={t} />
                    </div>
                    <div className="text-[11.5px] text-[var(--text-3)] tabular-nums">
                      {r.config?.retriever || '—'} · k={r.config?.k ?? '—'} ·{' '}
                      {r.ok_count}/{r.total_questions} ok · {r.skipped_count}{' '}
                      {t('eval.filterSkipped').toLowerCase()}
                    </div>
                  </button>
                )
              })}
            </div>
          </div>

          {/* 2-Run Comparison Panel */}
          {showCompareRuns && (
            <JuriCard icon="version" label={t('eval.compareSelectTitle')}>
              <div className="space-y-4">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-[13px]">
                  <div className="space-y-1">
                    <label htmlFor="cmp-before" className="text-[12px] text-[var(--text-2)]">
                      {t('eval.compareRunA')}
                    </label>
                    <select
                      id="cmp-before"
                      value={compareBeforeId ?? ''}
                      onChange={(e) =>
                        setCompareIds((prev) => ({
                          ...prev,
                          before: Number(e.target.value),
                        }))
                      }
                      className="w-full h-9 px-2.5 rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)] text-[var(--text-1)]"
                    >
                      {allRuns.map((r) => (
                        <option key={r.id} value={r.id}>
                          #{r.id} · {r.config?.name || r.started_at} ({r.split || r.config?.split})
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="space-y-1">
                    <label htmlFor="cmp-after" className="text-[12px] text-[var(--text-2)]">
                      {t('eval.compareRunB')}
                    </label>
                    <select
                      id="cmp-after"
                      value={compareAfterId ?? ''}
                      onChange={(e) =>
                        setCompareIds((prev) => ({
                          ...prev,
                          after: Number(e.target.value),
                        }))
                      }
                      className="w-full h-9 px-2.5 rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)] text-[var(--text-1)]"
                    >
                      {allRuns.map((r) => (
                        <option key={r.id} value={r.id}>
                          #{r.id} · {r.config?.name || r.started_at} ({r.split || r.config?.split})
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                {!comparison ? (
                  <LoadingState compact />
                ) : !comparison.compatible ? (
                  <Callout
                    type="warning"
                    label={t('eval.compareSelectTitle')}
                    body={
                      comparison.reason === 'split_mismatch'
                        ? t('eval.splitMismatchWarning')
                        : t('state.loading')
                    }
                  />
                ) : (
                  <div className="space-y-3">
                    <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-2">
                      {comparison.deltas.map((d) => {
                        const fmtVal = (v) =>
                          v === null || v === undefined
                            ? notComputable
                            : d.format === 'int'
                              ? String(v)
                              : Number(v).toFixed(3)
                        const deltaSign =
                          d.delta === null || d.delta === 0
                            ? ''
                            : d.delta > 0
                              ? '+'
                              : ''
                        return (
                          <div
                            key={d.key}
                            className="p-2.5 rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)] space-y-1 text-[12px]"
                          >
                            <div className="small-caps-label">{t(d.labelKey)}</div>
                            <div className="font-mono-code font-semibold text-[var(--text-1)] tabular-nums">
                              {fmtVal(d.after)}
                            </div>
                            <div
                              className={`text-[11px] font-mono-code tabular-nums ${
                                d.delta > 0
                                  ? 'text-[var(--accent)]'
                                  : d.delta < 0
                                    ? 'text-[var(--rouille)]'
                                    : 'text-[var(--text-3)]'
                              }`}
                            >
                              {d.delta === null
                                ? notComputable
                                : `${deltaSign}${d.format === 'int' ? d.delta : d.delta.toFixed(3)}`}
                            </div>
                          </div>
                        )
                      })}
                    </div>

                    <div className="flex flex-wrap gap-1.5 text-[12px]">
                      {comparison.changes
                        .filter((c) => c.trend !== 'same')
                        .slice(0, 12)
                        .map((c) => (
                          <span
                            key={c.external_id}
                            className="px-2 py-0.5 rounded bg-[var(--sunken)] border border-[var(--hairline)] font-mono-code"
                          >
                            {c.external_id}: {c.trend}
                          </span>
                        ))}
                    </div>
                  </div>
                )}
              </div>
            </JuriCard>
          )}

          {/* Selected Run Report Details */}
          {reportLoading ? (
            <LoadingState />
          ) : reportError ? (
            <ErrorState
              body={reportError.message || String(reportError)}
              onRetry={() => setReportRetry((n) => n + 1)}
            />
          ) : (
            activeReport &&
            activeSummary && (
              <>
                <div className="flex items-center justify-between gap-2 flex-wrap text-[12.5px] text-[var(--text-2)]">
                  <div className="flex items-center gap-2">
                    <SplitBadge split={activeReport.config?.split} t={t} />
                    <span className="font-semibold text-[var(--text-1)]">
                      {activeReport.config?.name}
                    </span>
                    <span className="font-mono-code">
                      ({activeReport.config?.retriever} · k={activeReport.config?.k})
                    </span>
                  </div>
                  <span className="font-mono-code tabular-nums">
                    {t('eval.llmCallsCount', { count: activeReport.llm_calls ?? 0 })}
                  </span>
                </div>

                {/* Metric Tiles */}
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3.5">
                  {[
                    {
                      label: t('eval.metricScored'),
                      value: String(activeSummary.n),
                    },
                    {
                      label: t('eval.metricSkipped'),
                      value: String(activeSummary.skipped ?? 0),
                      highlight: activeSummary.skipped > 0,
                    },
                    {
                      label: t('eval.metricRecall1'),
                      value: formatMetricPct(
                        activeSummary.hit_at_1,
                        activeSummary.n,
                        notComputable
                      ),
                    },
                    {
                      label: t('eval.metricRecall3'),
                      value: formatMetricPct(
                        activeSummary.hit_at_3,
                        activeSummary.n,
                        notComputable
                      ),
                    },
                    {
                      label: t('eval.metricRecall5'),
                      value: formatMetricPct(
                        activeSummary.hit_at_5,
                        activeSummary.n,
                        notComputable
                      ),
                    },
                    {
                      label: t('eval.metricMrr'),
                      value:
                        activeSummary.n === 0
                          ? notComputable
                          : Number(activeSummary.mrr ?? 0).toFixed(3),
                    },
                    {
                      label: t('eval.metricCitation'),
                      value: formatNullablePct(
                        activeSummary.citation_validity,
                        notComputable
                      ),
                    },
                    {
                      label: t('eval.metricRefusal'),
                      value: formatNullablePct(
                        activeSummary.refusal_accuracy,
                        notComputable
                      ),
                    },
                  ].map((tile) => (
                    <div
                      key={tile.label}
                      className={`rounded-[12px] border p-4 space-y-2 ${
                        tile.highlight
                          ? 'bg-[var(--ambre-wash)] border-[var(--ambre-border)]'
                          : 'bg-[var(--raised)] border-[var(--hairline)]'
                      }`}
                    >
                      <div className="small-caps-label">{tile.label}</div>
                      <div className="font-serif-law text-[26px] leading-[32px] text-[var(--text-1)] tabular-nums">
                        {tile.value}
                      </div>
                    </div>
                  ))}
                </div>

                {/* Stratified Breakdowns */}
                {(Object.keys(activeReport.by_language || {}).length > 0 ||
                  Object.keys(activeReport.by_level || {}).length > 0) && (
                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                    {[
                      {
                        title: t('eval.byLanguageHeader'),
                        entries: Object.entries(activeReport.by_language || {}),
                      },
                      {
                        title: t('eval.byLevelHeader'),
                        entries: Object.entries(activeReport.by_level || {}),
                      },
                    ]
                      .filter((grp) => grp.entries.length > 0)
                      .map((grp) => (
                        <JuriCard key={grp.title} icon="eval" label={grp.title}>
                          <div className="overflow-x-auto juri-scroll">
                            <table className="w-full text-start border-collapse text-[13px] tabular-nums">
                              <thead>
                                <tr className="border-b border-[var(--hairline)]">
                                  <th className="py-1.5 pe-2 small-caps-label text-start">
                                    {t('eval.colGroup')}
                                  </th>
                                  <th className="py-1.5 px-2 small-caps-label text-end">n</th>
                                  <th className="py-1.5 px-2 small-caps-label text-end">
                                    {t('eval.metricRecall1')}
                                  </th>
                                  <th className="py-1.5 px-2 small-caps-label text-end">
                                    {t('eval.metricRecall5')}
                                  </th>
                                  <th className="py-1.5 ps-2 small-caps-label text-end">MRR</th>
                                </tr>
                              </thead>
                              <tbody>
                                {grp.entries.map(([k, ms]) => (
                                  <tr key={k} className="border-b border-[var(--hairline)] h-9">
                                    <td className="py-1.5 pe-2 font-mono-code font-medium">
                                      {k}
                                    </td>
                                    <td className="py-1.5 px-2 text-end">{ms.n}</td>
                                    <td className="py-1.5 px-2 text-end">
                                      {formatMetricPct(ms.hit_at_1, ms.n, notComputable)}
                                    </td>
                                    <td className="py-1.5 px-2 text-end">
                                      {formatMetricPct(ms.hit_at_5, ms.n, notComputable)}
                                    </td>
                                    <td className="py-1.5 ps-2 text-end">
                                      {ms.n === 0 ? notComputable : Number(ms.mrr ?? 0).toFixed(3)}
                                    </td>
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          </div>
                        </JuriCard>
                      ))}
                  </div>
                )}

                {/* Per-question Outcomes Table */}
                <JuriCard
                  icon="citation"
                  label={t('eval.perQuestionHeader')}
                  actions={
                    <div className="flex items-center gap-1 flex-wrap">
                      {[
                        { id: 'all', label: t('eval.filterAll') },
                        { id: 'ok', label: t('eval.filterPassed') },
                        { id: 'skipped', label: t('eval.filterSkipped') },
                        { id: 'failed', label: t('eval.filterFailed') },
                      ].map((vf) => (
                        <button
                          key={vf.id}
                          type="button"
                          onClick={() => setStatusFilter(vf.id)}
                          className={`btn-chip px-2.5 py-0.5 text-[11.5px] ${
                            statusFilter === vf.id ? 'btn-chip-active' : ''
                          }`}
                        >
                          {vf.label}
                        </button>
                      ))}
                    </div>
                  }
                >
                  <div className="juri-scroll overflow-x-auto">
                    <table className="w-full text-start border-collapse text-[13px]">
                      <thead>
                        <tr className="border-b border-[var(--hairline)]">
                          <th className="py-2 pe-3 small-caps-label text-start">
                            {t('eval.colExternalId')}
                          </th>
                          <th className="py-2 px-3 small-caps-label text-start">
                            {t('eval.colRetrievedRefs')}
                          </th>
                          <th className="py-2 px-3 small-caps-label text-center">
                            {t('eval.colRankObtained')}
                          </th>
                          <th className="py-2 px-3 small-caps-label text-start">
                            {t('eval.colAnswerStatus')}
                          </th>
                          <th className="py-2 ps-3 small-caps-label text-end">
                            {t('eval.colVerdict')}
                          </th>
                        </tr>
                      </thead>
                      <tbody>
                        {outcomes.map((o) => {
                          const pillStatus =
                            o.status === 'ok'
                              ? 'reussie'
                              : o.status === 'skipped'
                                ? 'ignoree'
                                : 'echec'
                          return (
                            <tr
                              key={o.external_id}
                              className="h-[44px] border-b border-[var(--hairline)]"
                            >
                              <td className="py-2 pe-3 font-mono-code font-medium text-[var(--text-1)]">
                                {o.external_id}
                              </td>
                              <td className="py-2 px-3">
                                <div className="flex items-center gap-1 flex-wrap">
                                  {(o.retrieved_refs || []).slice(0, 3).map((ref, idx) => (
                                    <EntityChip key={idx} variant="article" label={ref} />
                                  ))}
                                </div>
                              </td>
                              <td className="py-2 px-3 text-center font-mono-code tabular-nums">
                                {o.rank_of_expected ?? '—'}
                              </td>
                              <td className="py-2 px-3 text-[var(--text-2)]">
                                {o.answer_status || '—'}
                              </td>
                              <td className="py-2 ps-3 text-end">
                                <StatusPill status={pillStatus} label={o.status} />
                              </td>
                            </tr>
                          )
                        })}
                      </tbody>
                    </table>
                  </div>
                </JuriCard>
              </>
            )
          )}
        </>
      )}

      {/* Known System Limits & F1.5 Collection Relevance Filter (v2) */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <JuriCard icon="warning" label={t('eval.limitsTitle')}>
          <ul className="space-y-1.5 text-[13px] text-[var(--text-2)] list-disc ps-5">
            <li>{t('eval.limitCorpusCoverage')}</li>
            <li>{t('eval.limitPartialArabic')}</li>
            <li>{t('eval.limitConstitutionOrigin')}</li>
          </ul>
        </JuriCard>

        <JuriCard icon="collect" label={t('eval.f15Title')}>
          <div className="space-y-2 text-[13px] text-[var(--text-2)]">
            <p>{t('eval.f15Subtitle')}</p>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 tabular-nums font-mono-code text-[12.5px]">
              <div className="p-2 rounded bg-[var(--sunken)] border border-[var(--hairline)]">
                <div className="text-[10.5px] text-[var(--text-3)]">F1 (v2)</div>
                <div className="font-semibold text-[var(--text-1)]">0.8000</div>
              </div>
              <div className="p-2 rounded bg-[var(--sunken)] border border-[var(--hairline)]">
                <div className="text-[10.5px] text-[var(--text-3)]">Precision</div>
                <div className="font-semibold text-[var(--text-1)]">0.7692</div>
              </div>
              <div className="p-2 rounded bg-[var(--sunken)] border border-[var(--hairline)]">
                <div className="text-[10.5px] text-[var(--text-3)]">Recall</div>
                <div className="font-semibold text-[var(--text-1)]">0.8333</div>
              </div>
              <div className="p-2 rounded bg-[var(--sunken)] border border-[var(--hairline)]">
                <div className="text-[10.5px] text-[var(--text-3)]">LLM calls</div>
                <div className="font-semibold text-[var(--text-1)]">5 (5/5)</div>
              </div>
            </div>
            <p className="text-[12px] text-[var(--text-3)]">{t('eval.f15VerificationNote')}</p>
          </div>
        </JuriCard>
      </div>
    </SignatureScrollPane>
  )
}
