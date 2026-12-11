import { useState, useEffect } from 'react'
import { Icon } from '../primitives/Icons'
import {
  RankDot,
  EntityChip,
  StatusPill,
  Callout,
  EmptyState,
  LoadingState,
  ErrorState,
} from '../primitives/Primitives'
import { useLocale, textDirection } from '../../i18n'
import {
  formatRefKeyLabel,
  getArticleDetail,
  getArticleDiff,
  getVersionsDiff,
  parseArticleRef,
  sourceDocumentPageUrl,
} from '../../api/client'

function HighlightedParagraph({ text, quote }) {
  if (!quote || !text) return text
  const q = quote.trim()
  if (!q) return text
  const idx = text.indexOf(q)
  if (idx === -1) return text
  return (
    <>
      {text.slice(0, idx)}
      <mark className="bg-[var(--accent-wash)] text-[var(--text-1)] px-1 py-0.5 rounded-[4px]">
        {text.slice(idx, idx + q.length)}
      </mark>
      {text.slice(idx + q.length)}
    </>
  )
}

// @feature F6.2  CitationTab - official article citation reader with real versions, relations, and verbatim quote highlight
// @tests   frontend/tests/WorkbenchTabs.test.jsx
// @demo    npm run dev
export function CitationTab({
  article,
  loading = false,
  error = null,
  onRetry,
  selectedVersionId,
  onSelectVersion,
  onSwitchTab,
  onOpenArticleRef,
}) {
  /**
   * Display full text, versions, introducing source, and normative relations for the selected article.
   *
   * Example:
   *   <CitationTab article={citationView} onSelectVersion={setVersionId} />
   */
  const { t } = useLocale()
  const [copiedId, setCopiedId] = useState(null)

  if (loading) {
    return (
      <div className="p-5">
        <LoadingState />
      </div>
    )
  }

  if (error) {
    return (
      <div className="p-5">
        <ErrorState body={error.message || String(error)} onRetry={onRetry} />
      </div>
    )
  }

  const versions = article?.versions || []
  const currentVersion =
    (selectedVersionId
      ? versions.find((v) => v.version_id === selectedVersionId)
      : null) ||
    article?.currentVersion ||
    null
  if (!article || !currentVersion) {
    return (
      <div className="p-5">
        <EmptyState
          icon="citation"
          title={t('workbench.citation.emptyTitle')}
          body={t('workbench.citation.emptyBody')}
        />
      </div>
    )
  }

  const paragraphs = article.paragraphs || []
  const introducing = article.getIntroducingInfo
    ? article.getIntroducingInfo(currentVersion)
    : null
  const isSuperseded = Boolean(
    currentVersion.is_abrogated_marker ||
      currentVersion.valid_to ||
      (article.latestVersion &&
        article.latestVersion.version_id !== currentVersion.version_id)
  )
  const isAbrogated = Boolean(currentVersion.is_abrogated_marker || currentVersion.abrogated_on)
  const pillStatus = isAbrogated
    ? 'abroge'
    : currentVersion.valid_to
      ? 'remplace'
      : 'en_vigueur'
  const pillLabel = isAbrogated
    ? `${t('status.abroge')}${currentVersion.abrogated_on ? ` (${currentVersion.abrogated_on})` : ''}`
    : currentVersion.valid_to
      ? `${t('status.remplace')} (${currentVersion.valid_from || '—'} → ${currentVersion.valid_to})`
      : `${t('status.en_vigueur')} (${currentVersion.valid_from || '—'} → ${t('common.today').toLowerCase()})`

  const joMeta = [
    article.joYear ? `JO ${article.joYear}` : null,
    article.joNumber ? `n° ${article.joNumber}` : null,
    currentVersion.page_start ? `p. ${currentVersion.page_start}` : null,
  ]
    .filter(Boolean)
    .join(' · ')

  const copyRef = () => {
    const refText = `${article.textTitle}, art. ${article.number} (${currentVersion.valid_from || '—'} → ${currentVersion.valid_to || t('answer.inForce')})`
    if (navigator?.clipboard?.writeText) {
      navigator.clipboard.writeText(refText)
    }
    setCopiedId('ref')
    setTimeout(() => setCopiedId(null), 1400)
  }

  const copyQuote = () => {
    const qText = article.highlightQuote || paragraphs.join('\n\n')
    if (navigator?.clipboard?.writeText) {
      navigator.clipboard.writeText(qText)
    }
    setCopiedId('quote')
    setTimeout(() => setCopiedId(null), 1400)
  }

  const langBadge =
    currentVersion.language === 'ar' ? 'AR' : t('common.sourceTextFr')

  return (
    <div className="p-5 space-y-5">
      {/* Header: rank dot, text title, JO ref, heading breadcrumb */}
      <div className="space-y-2 border-b border-[var(--hairline)] pb-4">
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <div className="inline-flex items-center gap-2 min-w-0">
            <RankDot rank={article.rank || 2} />
            <span className="text-[12.5px] font-medium text-[var(--text-2)] truncate">
              {article.textTitle}
              {joMeta ? ` · ${joMeta}` : ''}
            </span>
          </div>
          <span className="px-2 py-0.5 rounded bg-[var(--sunken)] border border-[var(--hairline)] text-[11px] font-medium text-[var(--text-3)]">
            {langBadge}
          </span>
        </div>

        <h3 className="font-serif-law text-[22px] leading-[28px] text-[var(--text-1)]">
          Article {article.number}
        </h3>

        {currentVersion.heading_path && (
          <div className="text-[12px] text-[var(--text-3)]">
            {currentVersion.heading_path}
          </div>
        )}

        {/* Version Selector Pill + Validity Ribbon */}
        <div className="flex items-center justify-between gap-2 flex-wrap pt-1">
          <div className="inline-flex items-center gap-1 rounded-[8px] p-0.5 bg-[var(--sunken)] border border-[var(--hairline)] flex-wrap">
            {versions.map((v, idx) => {
              const active = v.version_id === currentVersion.version_id
              return (
                <button
                  key={v.version_id}
                  type="button"
                  onClick={() => onSelectVersion && onSelectVersion(v.version_id)}
                  className={`px-2.5 py-1 rounded-[6px] text-[12px] font-mono-code transition-colors cursor-pointer ${
                    active
                      ? 'bg-[var(--raised)] text-[var(--text-1)] font-semibold border border-[var(--hairline)]'
                      : 'text-[var(--text-2)] hover:text-[var(--text-1)]'
                  }`}
                >
                  v{idx + 1} · {v.valid_from || '—'}
                </button>
              )
            })}
          </div>

          <StatusPill status={pillStatus} label={pillLabel} />
        </div>
      </div>

      {/* Superseded / Abrogated Warning Banner */}
      {isSuperseded && (
        <Callout
          type="warning"
          label={t('workbench.citation.supersededTitle')}
          body={t('workbench.citation.supersededBody')}
          actionLabel={t('answer.viewInTimeMachine')}
          onAction={() => onSwitchTab && onSwitchTab('timemachine')}
        />
      )}

      {/* Consolidated Snapshot Note */}
      {currentVersion.snapshot_not_before && (
        <Callout
          type="info"
          label={t('callout.note')}
          body={t('workbench.citation.snapshotNote', {
            date: currentVersion.snapshot_not_before,
          })}
        />
      )}

      {/* Conditional OCR Notice Banner */}
      {(article.extractionMethod || '').toLowerCase().includes('ocr') && (
        <div className="rounded-[10px] bg-[var(--ambre-wash)] border border-[var(--ambre-border)] px-3.5 py-2.5 flex items-center justify-between gap-3 text-[12.5px] text-[var(--ambre)]">
          <div className="flex items-center gap-2">
            <Icon name="ocr-scan" size={16} />
            <span>{t('workbench.citation.ocrNotice')}</span>
          </div>
          <button
            type="button"
            onClick={() => onSwitchTab && onSwitchTab('source')}
            className="underline font-medium shrink-0 cursor-pointer"
          >
            {t('workbench.citation.openSourcePage')}
          </button>
        </div>
      )}

      {/* Article Body */}
      <div
        dir={textDirection(currentVersion.language)}
        lang={currentVersion.language || 'fr'}
        className="space-y-3 py-1"
      >
        {paragraphs.map((para, idx) => {
          const hasHighlight =
            article.highlightQuote && para.includes(article.highlightQuote.trim())
          return (
            <div
              key={idx}
              className={`relative ps-8 pe-3 py-2 rounded-[6px] transition-colors ${
                hasHighlight
                  ? 'bg-[var(--accent-wash-subtle)] border-s-2 border-[var(--accent)]'
                  : ''
              }`}
            >
              <span className="absolute start-2 top-2.5 font-mono-code text-[11px] text-[var(--text-3)] select-none">
                {idx + 1}.
              </span>
              <p className="font-serif-law text-[17px] leading-[28px] text-[var(--text-1)]">
                <HighlightedParagraph text={para} quote={article.highlightQuote} />
              </p>
            </div>
          )
        })}
      </div>

      {/* Introducing Text & Relations Strip */}
      <div className="rounded-[10px] bg-[var(--sunken)] border border-[var(--hairline)] p-3.5 space-y-2.5">
        <div className="small-caps-label">{t('workbench.citation.textRelations')}</div>
        {introducing && (
          <div className="text-[12.5px] text-[var(--text-2)]">
            {t('workbench.citation.introducedBy')}{' '}
            <strong>{introducing.label}</strong>
            {introducing.effectiveDate ? ` (${introducing.effectiveDate})` : ''}
          </div>
        )}
        <div className="text-[12px] text-[var(--text-3)] flex flex-wrap gap-3">
          <span>
            {t('workbench.citation.versionKind')}: <strong>{currentVersion.version_kind}</strong>
          </span>
          <span>
            {t('panel.validityPeriod')}:{' '}
            <strong>
              {currentVersion.valid_from || '—'} → {currentVersion.valid_to || t('answer.inForce')}
            </strong>
          </span>
        </div>

        {(article.relations || []).length === 0 ? (
          <p className="text-[12px] text-[var(--text-3)] italic">
            {t('workbench.citation.noRelations')}
          </p>
        ) : (
          <div className="flex flex-wrap gap-2 pt-1">
            {article.relations.map((rel) => {
              const targetRef =
                rel.to_article_ref ||
                (rel.from_ref_key && rel.from_ref_key !== article.refKey
                  ? null
                  : null)
              const labelText =
                rel.from_ref_key === article.refKey
                  ? rel.to_article_ref || formatRefKeyLabel(rel.to_ref_key)
                  : formatRefKeyLabel(rel.from_ref_key)
              return (
                <div
                  key={rel.id}
                  className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-[6px] bg-[var(--raised)] border border-[var(--hairline)] text-[12px]"
                >
                  <span className="font-mono-code font-medium text-[var(--ardoise)]">
                    {rel.relation_type}
                  </span>
                  {targetRef && onOpenArticleRef ? (
                    <button
                      type="button"
                      onClick={() => onOpenArticleRef(targetRef)}
                      className="text-[var(--accent)] hover:underline cursor-pointer"
                    >
                      {labelText}
                    </button>
                  ) : (
                    <span className="text-[var(--text-1)]">{labelText}</span>
                  )}
                  {rel.effective_date && (
                    <span className="text-[var(--text-3)]">({rel.effective_date})</span>
                  )}
                  <Icon
                    name="seal-verified"
                    size={12}
                    filled={rel.status === 'verified'}
                    className={
                      rel.status === 'verified' ? 'text-[var(--accent)]' : 'text-[var(--ambre)]'
                    }
                  />
                </div>
              )
            })}
          </div>
        )}
      </div>

      {/* Footer Actions */}
      <div className="pt-3 border-t border-[var(--hairline)] flex items-center justify-between gap-2 flex-wrap text-[12.5px]">
        <div className="flex items-center gap-2 flex-wrap">
          <button
            type="button"
            onClick={copyRef}
            className="btn-secondary h-8 px-2.5 text-[12px]"
          >
            <Icon name="copy" size={13} />
            <span>
              {copiedId === 'ref'
                ? t('workbench.citation.copiedRef')
                : t('workbench.citation.copyRef')}
            </span>
          </button>
          <button
            type="button"
            onClick={copyQuote}
            className="btn-secondary h-8 px-2.5 text-[12px]"
          >
            <Icon name="quote" size={13} />
            <span>
              {copiedId === 'quote'
                ? t('workbench.citation.copiedQuote')
                : t('workbench.citation.copyQuote')}
            </span>
          </button>
          {article.sourceUrl && (
            <a
              href={article.sourceUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="btn-secondary h-8 px-2.5 text-[12px] inline-flex items-center gap-1.5"
            >
              <Icon name="source-page" size={13} />
              <span>{t('workbench.citation.openSourceUrl')}</span>
            </a>
          )}
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => onSwitchTab && onSwitchTab('source')}
            className="text-[var(--accent)] hover:underline font-medium cursor-pointer"
          >
            {t('workbench.citation.openSourcePage')}
          </button>
          <span className="text-[var(--hairline)]">·</span>
          <button
            type="button"
            onClick={() => onSwitchTab && onSwitchTab('timemachine')}
            className="text-[var(--accent)] hover:underline font-medium cursor-pointer"
          >
            {t('workbench.citation.openTimeMachine')}
          </button>
        </div>
      </div>
    </div>
  )
}

const SUPERSEDING_ARTICLE_MAP = {
  'loi-90-11#22->ordonnance-97-03': '2',
  'loi-90-11#23->ordonnance-97-03': '4',
  'loi-90-11#24->ordonnance-97-03': '5',
  'loi-90-11#25->ordonnance-97-03': '6',
  'loi-90-11#26->ordonnance-97-03': '7',
}

function formatVersionKindLabel(versionKind, t) {
  if (!versionKind) return t('workbench.versionKind.original')
  const known = {
    original: 'workbench.versionKind.original',
    amendment: 'workbench.versionKind.amendment',
    consolidated_snapshot: 'workbench.versionKind.consolidated_snapshot',
  }
  if (known[versionKind]) return t(known[versionKind])
  return String(versionKind).replace(/_/g, ' ')
}

function formatIsoDatesInText(text, formatDate) {
  if (!text || typeof text !== 'string') return text
  return text.replace(/\b\d{4}-\d{2}-\d{2}\b/g, (iso) => formatDate(iso))
}

// @feature F6.3  TimeMachineTab - queries GET /api/article/{ref_key}/{number}?as_of= with E10, E11, before_snapshot and replaced states
// @tests   frontend/tests/WorkbenchTabs.test.jsx
// @demo    npm run dev
export function TimeMachineTab({
  article,
  onSwitchTab,
  onCompareVersions,
  onOpenArticleRef,
}) {
  /**
   * Query the backend version lookup for a chosen observation date and show introducing text, replacement, E10, and E11 states.
   *
   * Example:
   *   <TimeMachineTab article={citationView} onCompareVersions={openCompare} />
   */
  const { t, formatDate } = useLocale()
  const versions = article?.versions || []
  const todayIso = new Date().toISOString().slice(0, 10)
  const [selectedDate, setSelectedDate] = useState(todayIso)
  const [lookupState, setLookupState] = useState({
    queryKey: null,
    response: null,
    error: null,
  })
  const [retryTick, setRetryTick] = useState(0)
  const [supersedingBusy, setSupersedingBusy] = useState(false)

  const currentKey =
    article?.refKey && article?.number && selectedDate
      ? `${article.refKey}#${article.number}@${selectedDate}#${retryTick}`
      : null

  useEffect(() => {
    if (!currentKey || !article?.refKey || !article?.number || !selectedDate) return
    const controller = new AbortController()
    getArticleDetail(article.refKey, article.number, {
      asOf: selectedDate,
      signal: controller.signal,
    })
      .then((res) => {
        setLookupState({ queryKey: currentKey, response: res, error: null })
      })
      .catch((err) => {
        if (err?.name === 'AbortError') return
        setLookupState({ queryKey: currentKey, response: null, error: err })
      })
    return () => controller.abort()
  }, [currentKey, article?.refKey, article?.number, selectedDate])

  if (!article || versions.length === 0) {
    return (
      <div className="p-5">
        <EmptyState
          icon="clock-history"
          title={t('workbench.citation.emptyTitle')}
          body={t('workbench.timeMachine.emptyBody')}
        />
      </div>
    )
  }

  const isLoading = Boolean(currentKey && lookupState.queryKey !== currentKey)
  const lookupError = lookupState.queryKey === currentKey ? lookupState.error : null
  const lookup =
    lookupState.queryKey === currentKey ? lookupState.response?.lookup || null : null
  const matchedVer = lookup?.version || null
  const introducing =
    matchedVer && article.getIntroducingInfo
      ? article.getIntroducingInfo(matchedVer)
      : null
  const matchedParagraphs =
    matchedVer?.paragraphs?.length > 0
      ? matchedVer.paragraphs
      : (matchedVer?.content || '')
          .split(/\n+/)
          .map((p) => p.trim())
          .filter(Boolean)

  const boundaryDates = versions
    .map((v) => v.valid_from)
    .filter(Boolean)
    .filter((d, i, arr) => arr.indexOf(d) === i)

  const latestVersion = article.latestVersion || versions[versions.length - 1]
  const canCompareWithToday = Boolean(
    matchedVer &&
      latestVersion &&
      matchedVer.version_id !== latestVersion.version_id &&
      (onCompareVersions || onSwitchTab)
  )

  return (
    <div className="p-5 space-y-5 min-w-0">
      {/* Header */}
      <div className="flex items-start justify-between gap-2 border-b border-[var(--hairline)] pb-3 min-w-0">
        <div className="min-w-0 flex-1">
          <div className="small-caps-label mb-1">{t('workbench.timeMachine.header')}</div>
          <h3 className="font-serif-law text-[20px] leading-[26px] text-[var(--text-1)] break-words [overflow-wrap:anywhere]">
            {article.textTitle} · Article {article.number}
          </h3>
        </div>
        <span className="px-2 py-0.5 rounded bg-[var(--sunken)] border border-[var(--hairline)] text-[11px] font-medium text-[var(--text-3)] shrink-0">
          {matchedVer?.language === 'ar' ? 'AR' : t('common.sourceTextFr')}
        </span>
      </div>

      {/* Chronograph Controls + Version Ribbon */}
      <div className="space-y-3 rounded-[12px] bg-[var(--sunken)] border border-[var(--hairline)] p-4 min-w-0">
        <div className="flex items-center justify-between gap-2 flex-wrap min-w-0">
          <span className="small-caps-label">{t('workbench.timeMachine.ribbonLabel')}</span>
          <div className="flex items-center gap-2 flex-wrap min-w-0 text-[12px]">
            <label htmlFor="tm-date-input" className="text-[var(--text-2)]">
              {t('timemachine.asOfLabel')}
            </label>
            <div className="input-shell h-7 px-2 rounded-[6px] inline-flex items-center">
              <input
                id="tm-date-input"
                type="date"
                value={selectedDate}
                onChange={(e) => {
                  if (e.target.value) setSelectedDate(e.target.value)
                }}
                className="bg-transparent font-mono-code text-[12px] text-[var(--text-1)]"
              />
            </div>
            <button
              type="button"
              onClick={() => setSelectedDate(todayIso)}
              className="btn-secondary h-7 px-2 text-[11.5px] shrink-0"
            >
              {t('timemachine.today')}
            </button>
          </div>
        </div>

        {/* Version Segments Track — layout-safe for narrow docked side panes */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-1 min-w-0">
          {versions.map((ver, idx) => {
            const isMatched = matchedVer?.version_id === ver.version_id
            const isCurrent = !ver.valid_to && !ver.is_abrogated_marker
            const verKindLabel = formatVersionKindLabel(ver.version_kind, t)
            const verLabel = `v${idx + 1} · ${verKindLabel}`
            return (
              <button
                key={ver.version_id}
                type="button"
                data-testid={`tm-version-card-${ver.version_id}`}
                onClick={() => ver.valid_from && setSelectedDate(ver.valid_from)}
                className={`min-w-0 w-full overflow-hidden p-2.5 rounded-[8px] border text-start transition-all cursor-pointer ${
                  isMatched
                    ? 'bg-[var(--raised)] border-[var(--accent)] ring-2 ring-[var(--accent-wash)]'
                    : isCurrent
                      ? 'bg-[var(--accent-wash-subtle)] border-[var(--accent-border)]'
                      : 'bg-[var(--raised)]/60 border-[var(--hairline)] hover:bg-[var(--raised)]'
                }`}
              >
                <div className="flex items-center justify-between gap-1.5 min-w-0">
                  <span
                    title={verLabel}
                    className="min-w-0 flex-1 truncate font-mono-code text-[12px] font-semibold text-[var(--text-1)]"
                  >
                    {verLabel}
                  </span>
                  <span
                    className={`w-2 h-2 rounded-full shrink-0 ${
                      isCurrent ? 'bg-[var(--accent)]' : 'bg-[var(--text-3)]'
                    }`}
                  />
                </div>
                <div className="min-w-0 font-serif-law text-[12px] text-[var(--text-2)] mt-1 tabular-nums break-words [overflow-wrap:anywhere]">
                  {ver.valid_from ? formatDate(ver.valid_from) : '—'} →{' '}
                  {ver.valid_to ? formatDate(ver.valid_to) : t('common.today')}
                </div>
              </button>
            )
          })}
        </div>

        {boundaryDates.length > 0 && (
          <div className="flex items-center gap-1.5 flex-wrap pt-2 border-t border-[var(--hairline)] text-[11.5px] text-[var(--text-3)] min-w-0">
            <span>{t('workbench.timeMachine.boundaryDates')}</span>
            {boundaryDates.map((d) => (
              <button
                key={d}
                type="button"
                title={formatDate(d)}
                onClick={() => setSelectedDate(d)}
                className={`px-2 py-0.5 rounded border cursor-pointer max-w-full truncate ${
                  selectedDate === d
                    ? 'bg-[var(--raised)] text-[var(--text-1)] border-[var(--text-2)] font-medium'
                    : 'border-[var(--hairline)] hover:text-[var(--text-1)]'
                }`}
              >
                {formatDate(d)}
              </button>
            ))}
          </div>
        )}
      </div>

      {isLoading ? (
        <LoadingState />
      ) : lookupError ? (
        <ErrorState
          body={lookupError.message || String(lookupError)}
          onRetry={() => {
            setLookupState({ queryKey: null, response: null, error: null })
            setRetryTick((n) => n + 1)
          }}
        />
      ) : !lookup ? (
        <EmptyState
          icon="clock-history"
          title={t('workbench.timeMachine.header')}
          body={t('workbench.timeMachine.pickDatePrompt')}
        />
      ) : lookup.status === 'not_yet_existing' ? (
        <div className="rounded-[12px] bg-[var(--sunken)] border border-[var(--hairline)] p-5 space-y-2 text-center min-w-0">
          <div className="text-[14px] font-semibold text-[var(--text-1)]">
            {t('workbench.timeMachine.notYetInForceTitle')}
          </div>
          <p className="text-[13px] text-[var(--text-2)] break-words [overflow-wrap:anywhere]">
            {formatIsoDatesInText(lookup.reason, formatDate) ||
              t('workbench.timeMachine.notYetInForceDesc')}
          </p>
          {versions[0]?.valid_from && (
            <p className="text-[12px] text-[var(--text-3)]">
              {formatDate(versions[0].valid_from)}
            </p>
          )}
        </div>
      ) : lookup.status === 'abrogated' ? (
        <div className="rounded-[12px] bg-[var(--rouille-wash)] border border-[var(--rouille-border)] p-5 space-y-3 min-w-0">
          <div className="flex items-center justify-between gap-2 flex-wrap">
            <span className="text-[14px] font-semibold text-[var(--rouille)]">
              {t('workbench.timeMachine.abrogatedTitle')}
            </span>
            <StatusPill status="abroge" label={t('status.abroge')} />
          </div>
          <p className="text-[13px] text-[var(--text-1)] break-words [overflow-wrap:anywhere]">
            {lookup.abrogated_on
              ? t('workbench.timeMachine.abrogatedOnDate', {
                  date: formatDate(lookup.abrogated_on),
                })
              : formatIsoDatesInText(lookup.reason, formatDate) ||
                t('workbench.timeMachine.abrogatedDesc')}
          </p>
          {lookup.abrogated_by && (
            <div className="text-[12.5px] text-[var(--text-2)] space-y-1 min-w-0 break-words [overflow-wrap:anywhere]">
              <div>
                {t('workbench.timeMachine.abrogatedBy')}{' '}
                <strong>
                  {lookup.abrogated_by.includes(' ')
                    ? lookup.abrogated_by
                    : formatRefKeyLabel(lookup.abrogated_by)}
                </strong>
              </div>
            </div>
          )}
          {lookup.abrogated_by && (onOpenArticleRef || onCompareVersions) && (() => {
            const mappedNum =
              SUPERSEDING_ARTICLE_MAP[
                `${article.refKey}#${article.number}->${lookup.abrogated_by}`
              ]
            if (!mappedNum) return null
            const targetRef = `${lookup.abrogated_by}#${mappedNum}`
            const targetLabel = `${formatRefKeyLabel(lookup.abrogated_by)} · Art. ${mappedNum}`
            const baseVer = versions[versions.length - 1]
            const handleCompareSuperseding = async () => {
              if (!onCompareVersions || !baseVer || supersedingBusy) return
              setSupersedingBusy(true)
              try {
                const detail = await getArticleDetail(lookup.abrogated_by, mappedNum)
                const rightVer = detail?.versions?.[detail.versions.length - 1]
                if (rightVer) {
                  onCompareVersions({
                    fromVersionId: baseVer.version_id,
                    toVersionId: rightVer.version_id,
                    crossArticle: true,
                    fromLabel: `${formatRefKeyLabel(article.refKey)} · Art. ${article.number}`,
                    toLabel: targetLabel,
                    leftVersion: baseVer,
                    rightVersion: rightVer,
                  })
                }
              } finally {
                setSupersedingBusy(false)
              }
            }
            return (
              <div className="flex items-center gap-3 flex-wrap pt-1">
                {onOpenArticleRef && (
                  <button
                    type="button"
                    onClick={() => onOpenArticleRef(targetRef)}
                    className="btn-secondary h-7 px-2.5 text-[12px] cursor-pointer"
                  >
                    {t('workbench.timeMachine.openSuperseding', { target: targetLabel })}
                  </button>
                )}
                {onCompareVersions && baseVer && (
                  <button
                    type="button"
                    disabled={supersedingBusy}
                    onClick={handleCompareSuperseding}
                    className="inline-flex items-center gap-1 text-[12px] font-medium text-[var(--accent)] hover:underline cursor-pointer disabled:opacity-50"
                  >
                    <Icon name="diff" size={13} />
                    <span>
                      {t('workbench.timeMachine.compareWithSuperseding', {
                        target: targetLabel,
                      })}
                    </span>
                  </button>
                )}
              </div>
            )
          })()}
        </div>
      ) : lookup.status === 'before_snapshot' ? (
        <Callout
          type="warning"
          label={t('workbench.timeMachine.beforeSnapshotTitle')}
          body={formatIsoDatesInText(lookup.reason, formatDate)}
        />
      ) : lookup.status === 'not_found' || !matchedVer ? (
        <EmptyState
          icon="clock-history"
          title={t('workbench.timeMachine.notFoundTitle')}
          body={formatIsoDatesInText(lookup.reason, formatDate)}
        />
      ) : (
        <div className="rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-4 space-y-4 min-w-0">
          <div className="flex items-center justify-between gap-2 flex-wrap border-b border-[var(--hairline)] pb-3 min-w-0">
            <div className="min-w-0 flex-1 break-words [overflow-wrap:anywhere]">
              <span
                title={formatVersionKindLabel(matchedVer.version_kind, t)}
                className="font-mono-code text-[13px] font-semibold text-[var(--text-1)] break-words [overflow-wrap:anywhere]"
              >
                v{Math.max(1, versions.findIndex((v) => v.version_id === matchedVer.version_id) + 1)}{' '}
                · {formatVersionKindLabel(matchedVer.version_kind, t)}
              </span>
              <span className="text-[12.5px] text-[var(--text-2)] ms-2">
                · {t('workbench.timeMachine.inForceFrom')}{' '}
                {matchedVer.valid_from ? formatDate(matchedVer.valid_from) : '—'}{' '}
                {t('workbench.timeMachine.to')}{' '}
                {matchedVer.valid_to
                  ? formatDate(matchedVer.valid_to)
                  : t('common.today').toLowerCase()}
              </span>
            </div>
            <StatusPill
              status={matchedVer.valid_to ? 'remplace' : 'en_vigueur'}
              label={matchedVer.valid_to ? t('status.remplace') : t('status.en_vigueur')}
            />
          </div>

          <div className="text-[12.5px] text-[var(--text-2)] flex items-center justify-between flex-wrap gap-2 min-w-0">
            <span className="min-w-0 break-words [overflow-wrap:anywhere]">
              {t('workbench.citation.introducedBy')}{' '}
              <strong>{introducing?.label || article.textTitle}</strong>
              {matchedVer.valid_to && (
                <span className="ms-2 text-[var(--ambre)]">
                  ·{' '}
                  {t('workbench.timeMachine.replacedOn', {
                    date: formatDate(matchedVer.valid_to),
                  })}
                </span>
              )}
            </span>

            {canCompareWithToday && (
              <button
                type="button"
                onClick={() => {
                  if (onCompareVersions) {
                    onCompareVersions({
                      fromVersionId: matchedVer.version_id,
                      toVersionId: latestVersion.version_id,
                    })
                  } else if (onSwitchTab) {
                    onSwitchTab('comparatif')
                  }
                }}
                className="inline-flex items-center gap-1 text-[12px] font-medium text-[var(--accent)] hover:underline cursor-pointer shrink-0"
              >
                <Icon name="diff" size={13} />
                <span>{t('workbench.timeMachine.compareWithToday')}</span>
              </button>
            )}
          </div>

          <div
            dir={textDirection(matchedVer.language)}
            lang={matchedVer.language || 'fr'}
            className="space-y-2.5 pt-1 min-w-0"
          >
            {matchedParagraphs.map((p, i) => (
              <p
                key={i}
                className="font-serif-law text-[16px] leading-[26px] text-[var(--text-1)] break-words [overflow-wrap:anywhere]"
              >
                {p}
              </p>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

// @feature F3.4  ComparatifTab - queries GET /api/article/{ref_key}/{number}/diff for real VersionDiff segments
// @tests   frontend/tests/WorkbenchTabs.test.jsx
// @demo    npm run dev
export function ComparatifTab({ article, comparePreset = null }) {
  /**
   * Fetch and display word-level differences between two historical versions of an article.
   *
   * Example:
   *   <ComparatifTab article={citationView} comparePreset={{ fromVersionId: 1, toVersionId: 2 }} />
   */
  const { t } = useLocale()
  const versions = article?.versions || []
  const isCrossArticle = Boolean(
    comparePreset?.crossArticle &&
      comparePreset?.fromVersionId &&
      comparePreset?.toVersionId
  )
  const defaultFrom =
    comparePreset?.fromVersionId ??
    (versions.length >= 2 ? versions[versions.length - 2].version_id : versions[0]?.version_id ?? null)
  const defaultTo =
    comparePreset?.toVersionId ??
    (versions.length >= 1 ? versions[versions.length - 1].version_id : null)

  const [fromId, setFromId] = useState(defaultFrom)
  const [toId, setToId] = useState(defaultTo)
  const [viewMode, setViewMode] = useState('inline')
  const [diffState, setDiffState] = useState({ pairKey: null, diff: null, error: null })
  const [retryTick, setRetryTick] = useState(0)

  const pairKey =
    isCrossArticle
      ? `cross:${fromId}->${toId}#${retryTick}`
      : article?.refKey &&
          article?.number &&
          versions.length >= 2 &&
          fromId !== null &&
          toId !== null &&
          fromId !== toId
        ? `${article.refKey}#${article.number}:${fromId}->${toId}#${retryTick}`
        : null

  useEffect(() => {
    if (!pairKey) return
    const controller = new AbortController()
    const req = isCrossArticle
      ? getVersionsDiff(fromId, toId, { signal: controller.signal })
      : getArticleDiff(article.refKey, article.number, fromId, toId, {
          signal: controller.signal,
        })
    req
      .then((res) => {
        setDiffState({ pairKey, diff: res, error: null })
      })
      .catch((err) => {
        if (err?.name === 'AbortError') return
        setDiffState({ pairKey, diff: null, error: err })
      })
    return () => controller.abort()
  }, [pairKey, isCrossArticle, article?.refKey, article?.number, fromId, toId])

  if (!isCrossArticle && (!article || versions.length === 0)) {
    return (
      <div className="p-5">
        <EmptyState
          icon="diff"
          title={t('workbench.citation.emptyTitle')}
          body={t('workbench.compare.emptyBody')}
        />
      </div>
    )
  }

  if (!isCrossArticle && versions.length < 2) {
    return (
      <div className="p-5 space-y-4">
        <EmptyState
          icon="diff"
          title={t('workbench.compare.singleVersionTitle')}
          body={t('workbench.compare.singleVersionBody', {
            date: versions[0]?.valid_from || '—',
          })}
        />
      </div>
    )
  }

  const leftVer = isCrossArticle
    ? comparePreset?.leftVersion || versions[0]
    : versions.find((v) => v.version_id === fromId) || versions[0]
  const rightVer = isCrossArticle
    ? comparePreset?.rightVersion || versions[versions.length - 1]
    : versions.find((v) => v.version_id === toId) || versions[versions.length - 1]
  const isLoading = Boolean(pairKey && diffState.pairKey !== pairKey)
  const diffError = diffState.pairKey === pairKey ? diffState.error : null
  const diff = diffState.pairKey === pairKey ? diffState.diff : null

  return (
    <div className="p-5 space-y-5">
      {/* Header + Mode Toggle */}
      <div className="space-y-3 border-b border-[var(--hairline)] pb-4">
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <span className="small-caps-label">{t('workbench.compare.header')}</span>

          <div className="inline-flex rounded-[8px] p-0.5 bg-[var(--sunken)] border border-[var(--hairline)] text-[12px]">
            <button
              type="button"
              onClick={() => setViewMode('inline')}
              className={`px-2.5 py-1 rounded-[6px] cursor-pointer ${
                viewMode === 'inline'
                  ? 'bg-[var(--raised)] text-[var(--text-1)] font-medium'
                  : 'text-[var(--text-2)]'
              }`}
            >
              {t('workbench.compare.inlineMode')}
            </button>
            <button
              type="button"
              onClick={() => setViewMode('side-by-side')}
              className={`px-2.5 py-1 rounded-[6px] cursor-pointer ${
                viewMode === 'side-by-side'
                  ? 'bg-[var(--raised)] text-[var(--text-1)] font-medium'
                  : 'text-[var(--text-2)]'
              }`}
            >
              {t('workbench.compare.sideBySideMode')}
            </button>
          </div>
        </div>

        {/* Version selectors */}
        <div className="flex items-center justify-between gap-2 flex-wrap text-[12.5px]">
          {isCrossArticle ? (
            <div className="flex items-center gap-2 flex-wrap font-mono-code text-[12px]">
              <span className="px-2.5 py-1 rounded-[8px] bg-[var(--rouille-wash)] text-[var(--rouille)] border border-[var(--rouille-border)]">
                {comparePreset?.fromLabel || `v#${fromId}`}
              </span>
              <span className="text-[var(--text-3)]">→</span>
              <span className="px-2.5 py-1 rounded-[8px] bg-[var(--accent-wash-subtle)] text-[var(--accent)] border border-[var(--accent-border)]">
                {comparePreset?.toLabel || `v#${toId}`}
              </span>
            </div>
          ) : (
            <div className="flex items-center gap-2">
              <select
                aria-label={t('workbench.compare.initialVersionAria')}
                value={fromId ?? ''}
                onChange={(e) => setFromId(Number(e.target.value))}
                className="h-8 px-2.5 rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)] font-mono-code text-[12px] text-[var(--text-1)]"
              >
                {versions.map((v, i) => (
                  <option key={v.version_id} value={v.version_id}>
                    v{i + 1} · {v.valid_from || '—'}
                  </option>
                ))}
              </select>
              <span className="text-[var(--text-3)]">→</span>
              <select
                aria-label={t('workbench.compare.comparedVersionAria')}
                value={toId ?? ''}
                onChange={(e) => setToId(Number(e.target.value))}
                className="h-8 px-2.5 rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)] font-mono-code text-[12px] text-[var(--text-1)]"
              >
                {versions.map((v, i) => (
                  <option key={v.version_id} value={v.version_id}>
                    v{i + 1} · {v.valid_from || '—'}
                  </option>
                ))}
              </select>
            </div>
          )}

          {diff && (
            <span className="text-[12px] font-medium text-[var(--text-2)] tabular-nums">
              {t('workbench.compare.statsSummary', {
                inserted: diff.inserted_words ?? 0,
                deleted: diff.deleted_words ?? 0,
              })}
            </span>
          )}
        </div>
      </div>

      {fromId === toId ? (
        <EmptyState
          icon="diff"
          title={t('workbench.compare.header')}
          body={t('workbench.compare.sameVersionHint')}
        />
      ) : viewMode === 'inline' ? (
        isLoading ? (
          <LoadingState />
        ) : diffError ? (
          <ErrorState
            body={diffError.message || String(diffError)}
            onRetry={() => {
              setDiffState({ pairKey: null, diff: null, error: null })
              setRetryTick((n) => n + 1)
            }}
          />
        ) : (
          <div className="rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-5 space-y-4">
            <div className="flex items-center justify-between gap-2">
              <div className="small-caps-label">{t('workbench.compare.analyzedParagraph')}</div>
              <span className="px-2 py-0.5 rounded bg-[var(--sunken)] border border-[var(--hairline)] text-[11px] font-medium text-[var(--text-3)]">
                {rightVer?.language === 'ar' ? 'AR' : t('common.sourceTextFr')}
              </span>
            </div>
            <p className="font-serif-law text-[17px] leading-[29px] text-[var(--text-1)]">
              {(diff?.segments || []).map((seg, i) => {
                if (seg.op === 'delete') {
                  return (
                    <del
                      key={i}
                      className="bg-[var(--rouille-wash)] text-[var(--rouille)] line-through decoration-[var(--rouille)] px-1 rounded-[3px] mx-0.5"
                    >
                      {seg.text}
                    </del>
                  )
                }
                if (seg.op === 'insert') {
                  return (
                    <ins
                      key={i}
                      className="bg-[var(--accent-wash-subtle)] text-[var(--text-1)] underline decoration-[var(--accent)] decoration-1 underline-offset-4 px-1 rounded-[3px] mx-0.5"
                    >
                      {seg.text}
                    </ins>
                  )
                }
                return <span key={i}>{seg.text} </span>
              })}
            </p>
          </div>
        )
      ) : (
        /* Side-by-Side Comparison View */
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          <div className="rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-4 space-y-2">
            <div className="font-mono-code text-[12px] font-semibold text-[var(--rouille)]">
              v#{leftVer?.version_id} ({leftVer?.valid_from || '—'})
            </div>
            {(leftVer?.paragraphs?.length > 0
              ? leftVer.paragraphs
              : (leftVer?.content || '').split(/\n+/).filter(Boolean)
            ).map((p, idx) => (
              <p
                key={idx}
                className="font-serif-law text-[15.5px] leading-[25px] text-[var(--text-1)]"
              >
                {p}
              </p>
            ))}
          </div>

          <div className="rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-4 space-y-2">
            <div className="font-mono-code text-[12px] font-semibold text-[var(--accent)]">
              v#{rightVer?.version_id} ({rightVer?.valid_from || '—'})
            </div>
            {(rightVer?.paragraphs?.length > 0
              ? rightVer.paragraphs
              : (rightVer?.content || '').split(/\n+/).filter(Boolean)
            ).map((p, idx) => (
              <p
                key={idx}
                className="font-serif-law text-[15.5px] leading-[25px] text-[var(--text-1)]"
              >
                {p}
              </p>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

function plainCheckLabel(checkName, t) {
  const key = `proof.check.${checkName}`
  const translated = t(key)
  return translated !== key ? translated : t('proof.check.unknown')
}

// @feature F5.3  PreuveTab - Claim-to-Source Proof Trace showing plain automatic checks and Developer details Q7 log
// @tests   frontend/tests/WorkbenchTabs.test.jsx
// @demo    npm run dev
export function PreuveTab({
  turn,
  developerMode = false,
  activeClaimMarker,
  onSelectClaim,
  onOpenCitation,
}) {
  /**
   * Render verified claims with verbatim quotes and automatic verification checks.
   * Default view presents a plain-language summary with expandable raw check details;
   * Developer details mode displays the raw Q7 verifier log directly.
   *
   * Example:
   *   <PreuveTab turn={currentTurn} developerMode={false} onOpenCitation={openCitation} />
   */
  const { t } = useLocale()
  const [expandedChecks, setExpandedChecks] = useState({})
  const answer = turn?.rawAnswer || null
  const claims = answer?.claims || []
  const verification = answer?.verification || null
  const checks = verification?.checks || []
  const failures = verification?.failures || []

  if (!answer || (!verification && claims.length === 0)) {
    return (
      <div className="p-5">
        <EmptyState
          icon="seal-verified"
          title={t('workbench.proof.emptyTitle')}
          body={t('workbench.proof.emptyBody')}
        />
      </div>
    )
  }

  const verifiedClaimsCount = claims.filter((c) => c.verified).length
  const passedChecksCount = checks.filter((c) => c.passed).length
  const failedChecks = checks.filter((c) => !c.passed)
  const repairsCount = Math.max(0, (verification?.attempt || 1) - 1)
  const failedSummary = failedChecks
    .map((chk) => plainCheckLabel(chk.name, t))
    .filter((v, i, arr) => arr.indexOf(v) === i)
    .join('; ')
  const checksHeadline =
    failedChecks.length === 0
      ? t('proof.checksAllPassed', { count: checks.length })
      : t('proof.checksSomeFailed', {
          failed: failedChecks.length,
          summary: failedSummary || failures.join('; '),
        })

  return (
    <div className="p-5 space-y-5">
      {/* Summary Header */}
      <div className="rounded-[12px] bg-[var(--sunken)] border border-[var(--hairline)] p-3.5 space-y-2">
        <div className="flex items-center justify-between gap-2">
          <span className="small-caps-label">{t('workbench.proof.header')}</span>
          <StatusPill
            status={verification?.passed === false ? 'echec' : 'reussie'}
            label={
              verification?.passed === false ? t('worklog.statusFailed') : t('status.reussie')
            }
          />
        </div>
        <div className="text-[12.5px] font-medium text-[var(--text-1)] tabular-nums flex flex-wrap gap-x-2 gap-y-1">
          <span>
            {t('workbench.proof.claimsCount', {
              verified: verifiedClaimsCount,
              total: claims.length,
            })}
          </span>
          <span>·</span>
          <span>
            {t('workbench.proof.checksCount', {
              passed: passedChecksCount,
              total: checks.length,
            })}
          </span>
          <span>·</span>
          <span>{t('workbench.proof.repairsCount', { count: repairsCount })}</span>
        </div>
      </div>

      {/* 1. Claims and Verbatim Quotes */}
      <div className="space-y-2.5">
        <div className="small-caps-label">{t('proof.claimsTitle')}</div>
        {claims.length === 0 ? (
          <p className="text-[13px] text-[var(--text-3)] italic">
            {t('workbench.proof.noClaims')}
          </p>
        ) : (
          <div className="space-y-3">
            {claims.map((c, idx) => {
              const marker = idx + 1
              const isFocused = activeClaimMarker === marker
              const parsed = parseArticleRef(c.ref)
              const citLabel = parsed
                ? `${formatRefKeyLabel(parsed.refKey)} · art. ${parsed.number}`
                : c.ref

              return (
                <div
                  key={`${c.ref}-${marker}`}
                  onClick={() => onSelectClaim && onSelectClaim(marker)}
                  className={`rounded-[12px] p-4 border transition-all cursor-pointer space-y-3 ${
                    isFocused
                      ? 'bg-[var(--raised)] border-[var(--accent)] ring-2 ring-[var(--accent-wash)]'
                      : 'bg-[var(--raised)] border-[var(--hairline)] hover:border-[var(--text-3)]'
                  }`}
                >
                  <div className="flex items-start justify-between gap-2.5">
                    <div className="flex items-start gap-2.5 min-w-0">
                      <span className="px-1.5 py-0.5 rounded bg-[var(--accent-wash)] text-[var(--accent)] font-mono-code text-[11px] font-semibold shrink-0 mt-0.5">
                        [{marker}]
                      </span>
                      <p className="text-[14px] leading-[21px] text-[var(--text-1)] font-medium">
                        {c.sentence}
                      </p>
                    </div>
                    <Icon
                      name={c.verified ? 'seal-verified' : 'warning'}
                      size={15}
                      filled={c.verified}
                      className={
                        c.verified ? 'text-[var(--accent)] shrink-0' : 'text-[var(--rouille)] shrink-0'
                      }
                    />
                  </div>

                  {/* Linked Citation Span */}
                  <div className="rounded-[8px] bg-[var(--sunken)] p-3 border-s-2 border-[var(--accent)] space-y-1.5">
                    <div className="flex items-center justify-between text-[12px] gap-2">
                      <EntityChip
                        variant="article"
                        label={citLabel}
                        onClick={(e) => {
                          e.stopPropagation()
                          onOpenCitation && onOpenCitation(c.ref, c.version_id, c.quote)
                        }}
                      />
                      {c.version_id && (
                        <span className="font-mono-code text-[11px] text-[var(--text-3)]">
                          v#{c.version_id}
                        </span>
                      )}
                    </div>
                    {c.quote && (
                      <p className="font-serif-law text-[14.5px] leading-[22px] text-[var(--text-2)] italic">
                        « {c.quote} »
                      </p>
                    )}
                  </div>

                  {/* Failed checks for this claim if any */}
                  {Array.isArray(c.failed_checks) && c.failed_checks.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {c.failed_checks.map((fc, fcIdx) => (
                        <span
                          key={fcIdx}
                          className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-[var(--rouille-wash)] border border-[var(--rouille-border)] text-[11px] text-[var(--rouille)] font-medium"
                        >
                          <Icon name="warning" size={11} />
                          <span>{fc}</span>
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        )}
      </div>

      {/* 2. Automatic Verification Checks (user-first by default, raw Q7 log in developerMode) */}
      <div className="space-y-2.5 pt-2 border-t border-[var(--hairline)]">
        <div className="small-caps-label">
          {developerMode ? t('proof.checksTitle') : t('proof.checksSummaryTitle')}
        </div>
        {checks.length === 0 ? (
          <p className="text-[13px] text-[var(--text-3)] italic">
            {t('workbench.proof.noChecks')}
          </p>
        ) : developerMode ? (
          <div className="space-y-1.5" data-testid="proof-developer-checks">
            {checks.map((chk, idx) => (
              <div
                key={`${chk.name}-${idx}`}
                className="p-2.5 rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)] flex items-start justify-between gap-2 text-[12.5px]"
              >
                <div className="flex items-start gap-2 min-w-0">
                  <Icon
                    name={chk.passed ? 'seal-verified' : 'warning'}
                    size={14}
                    filled={chk.passed}
                    className={
                      chk.passed
                        ? 'text-[var(--accent)] mt-0.5 shrink-0'
                        : 'text-[var(--rouille)] mt-0.5 shrink-0'
                    }
                  />
                  <div className="min-w-0 space-y-0.5">
                    <div className="font-mono-code text-[12px] font-medium text-[var(--text-1)] break-words [overflow-wrap:anywhere]">
                      {chk.name}
                    </div>
                    {chk.detail && (
                      <div className="text-[12px] text-[var(--text-2)] break-words [overflow-wrap:anywhere]">
                        {chk.detail}
                      </div>
                    )}
                  </div>
                </div>
                {chk.claim_index !== null && chk.claim_index !== undefined && (
                  <span className="font-mono-code text-[11px] text-[var(--text-3)] shrink-0">
                    [{chk.claim_index + 1}]
                  </span>
                )}
              </div>
            ))}
          </div>
        ) : (
          <div className="space-y-2" data-testid="proof-plain-checks">
            <div
              data-testid="proof-checks-summary"
              className={`p-2.5 rounded-[8px] border text-[13px] font-medium ${
                failedChecks.length === 0
                  ? 'bg-[var(--accent-wash-subtle)] border-[var(--accent-border)] text-[var(--accent)]'
                  : 'bg-[var(--rouille-wash)] border-[var(--rouille-border)] text-[var(--rouille)]'
              }`}
            >
              {checksHeadline}
            </div>
            <div className="space-y-1.5">
              {checks.map((chk, idx) => {
                const rowKey = `${chk.name}-${idx}`
                const isOpen = Boolean(expandedChecks[rowKey])
                return (
                  <div
                    key={rowKey}
                    className="rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)] text-[12.5px] overflow-hidden"
                  >
                    <button
                      type="button"
                      aria-expanded={isOpen}
                      onClick={() =>
                        setExpandedChecks((prev) => ({ ...prev, [rowKey]: !isOpen }))
                      }
                      className="w-full p-2.5 flex items-start justify-between gap-2 text-start hover:bg-[var(--hover-wash)] transition-colors cursor-pointer"
                    >
                      <div className="flex items-start gap-2 min-w-0">
                        <Icon
                          name={chk.passed ? 'seal-verified' : 'warning'}
                          size={14}
                          filled={chk.passed}
                          className={
                            chk.passed
                              ? 'text-[var(--accent)] mt-0.5 shrink-0'
                              : 'text-[var(--rouille)] mt-0.5 shrink-0'
                          }
                        />
                        <span className="text-[var(--text-1)] break-words [overflow-wrap:anywhere]">
                          {plainCheckLabel(chk.name, t)}
                        </span>
                      </div>
                      <div className="flex items-center gap-1.5 shrink-0">
                        {chk.claim_index !== null && chk.claim_index !== undefined && (
                          <span className="font-mono-code text-[11px] text-[var(--text-3)]">
                            [{chk.claim_index + 1}]
                          </span>
                        )}
                        <Icon
                          name="chevron-right"
                          size={11}
                          className={`text-[var(--text-3)] transition-transform ${
                            isOpen ? 'rotate-90' : ''
                          }`}
                        />
                      </div>
                    </button>
                    {isOpen && (
                      <div className="px-3 pb-2.5 pt-1.5 border-t border-[var(--hairline)] bg-[var(--raised)] text-[11.5px] text-[var(--text-2)] space-y-1">
                        <div className="flex items-baseline gap-1.5 flex-wrap">
                          <span className="text-[var(--text-3)]">{t('proof.rawCheckName')}:</span>
                          <code className="font-mono-code text-[var(--text-1)]">{chk.name}</code>
                        </div>
                        {chk.detail && (
                          <div className="flex items-baseline gap-1.5 flex-wrap">
                            <span className="text-[var(--text-3)]">{t('proof.rawDetail')}:</span>
                            <span className="break-words [overflow-wrap:anywhere]">{chk.detail}</span>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                )
              })}
            </div>
          </div>
        )}

        {developerMode && failures.length > 0 && (
          <Callout type="warning" label={t('worklog.statusFailed')} body={failures.join('; ')} />
        )}
      </div>
    </div>
  )
}

// @feature F1.3  PageSourceTab - real JORADP document provenance, extraction metadata, SHA-256 and source URL
// @tests   frontend/tests/WorkbenchTabs.test.jsx
// @demo    npm run dev
export function PageSourceTab({ article, loading = false, error = null, onRetry }) {
  /**
   * Display Official Gazette source metadata, live PDF facsimile page image, and JORADP link.
   *
   * Example:
   *   <PageSourceTab article={citationView} />
   */
  const { t } = useLocale()
  const ver = article?.currentVersion || article?.versions?.[article.versions.length - 1]
  const docId = ver?.source_document_id ?? article?.sourceDocumentId ?? null
  const minPage = ver?.page_start || 1
  const maxPage = Math.max(minPage, ver?.page_end || minPage, article?.pageCount || minPage)
  const articleKey = `${docId || ''}:${minPage}:${article?.ref || ''}`
  const [viewerState, setViewerState] = useState({
    key: articleKey,
    page: minPage,
    zoomed: false,
    error: false,
  })
  const pageNum = viewerState.key === articleKey ? viewerState.page : minPage
  const zoomed = viewerState.key === articleKey ? viewerState.zoomed : false
  const imgError = viewerState.key === articleKey ? viewerState.error : false

  if (loading) {
    return (
      <div className="p-5">
        <LoadingState />
      </div>
    )
  }

  if (error) {
    return (
      <div className="p-5">
        <ErrorState body={error.message || String(error)} onRetry={onRetry} />
      </div>
    )
  }

  if (!article || !ver) {
    return (
      <div className="p-5">
        <EmptyState
          icon="source-page"
          title={t('workbench.source.emptyTitle')}
          body={t('workbench.source.emptyBody')}
        />
      </div>
    )
  }

  const pagesLabel =
    ver.page_start && ver.page_end && ver.page_end !== ver.page_start
      ? `${ver.page_start}–${ver.page_end}`
      : ver.page_start
        ? `${ver.page_start}`
        : article.pageCount
          ? `${article.pageCount} p.`
          : '—'
  const facsimileUrl = docId ? sourceDocumentPageUrl(docId, pageNum) : null

  return (
    <div className="p-5 space-y-5">
      <div className="border-b border-[var(--hairline)] pb-3 space-y-1">
        <div className="small-caps-label">{t('workbench.source.header')}</div>
        <h3 className="font-serif-law text-[20px] leading-[26px] text-[var(--text-1)]">
          {article.textTitle} — Article {article.number}
        </h3>
        <div className="text-[12.5px] text-[var(--text-2)]">
          {t('workbench.source.gazetteSubtitle')}
        </div>
      </div>

      {/* Provenance metadata grid */}
      <div className="rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-4 space-y-3 text-[13px]">
        <div className="flex items-start justify-between gap-3">
          <span className="text-[var(--text-3)]">{t('workbench.source.documentTitle')}</span>
          <span className="font-medium text-[var(--text-1)] text-end">
            {article.sourceDocumentTitle || article.textTitle}
          </span>
        </div>
        <div className="flex items-center justify-between gap-3">
          <span className="text-[var(--text-3)]">{t('workbench.source.pagesRange')}</span>
          <span className="font-mono-code text-[var(--text-1)] tabular-nums">
            {article.joYear ? `JO ${article.joYear}` : ''}
            {article.joNumber ? ` n° ${article.joNumber}` : ''} · p. {pagesLabel}
          </span>
        </div>
        <div className="flex items-center justify-between gap-3">
          <span className="text-[var(--text-3)]">{t('workbench.source.extractionLabel')}</span>
          <span className="font-mono-code text-[var(--text-1)]">
            {article.extractionMethod || '—'}
          </span>
        </div>
        <div className="flex items-start justify-between gap-3">
          <span className="text-[var(--text-3)]">{t('workbench.source.shaLabel')}</span>
          <code className="font-mono-code text-[11.5px] text-[var(--text-2)] break-all text-end">
            {article.sha256 || '—'}
          </code>
        </div>
        {article.sourceUrl && (
          <div className="pt-2 border-t border-[var(--hairline)] flex items-center justify-between gap-3">
            <span className="text-[var(--text-3)]">{t('workbench.source.urlLabel')}</span>
            <a
              href={article.sourceUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="text-[var(--accent)] hover:underline font-medium truncate max-w-[320px]"
            >
              {article.sourceUrl}
            </a>
          </div>
        )}
      </div>

      {/* Live PDF page facsimile rendered via GET /api/source-documents/{id}/page/{p} */}
      {facsimileUrl && (
        <div className="rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-3.5 space-y-3">
          <div className="flex items-center justify-between gap-2 flex-wrap">
            <span className="small-caps-label">{t('workbench.source.facsimileTitle')}</span>
            <div className="inline-flex items-center gap-1.5 text-[12px]">
              <button
                type="button"
                disabled={pageNum <= 1}
                onClick={() =>
                  setViewerState({
                    key: articleKey,
                    page: Math.max(1, pageNum - 1),
                    zoomed,
                    error: false,
                  })
                }
                aria-label={t('workbench.source.prevPage')}
                className="btn-secondary px-2 py-1 rounded-[6px] disabled:opacity-40 cursor-pointer"
              >
                ←
              </button>
              <span className="font-mono-code tabular-nums px-1.5 text-[var(--text-2)]">
                p. {pageNum} / {maxPage}
              </span>
              <button
                type="button"
                disabled={pageNum >= maxPage}
                onClick={() =>
                  setViewerState({
                    key: articleKey,
                    page: Math.min(maxPage, pageNum + 1),
                    zoomed,
                    error: false,
                  })
                }
                aria-label={t('workbench.source.nextPage')}
                className="btn-secondary px-2 py-1 rounded-[6px] disabled:opacity-40 cursor-pointer"
              >
                →
              </button>
              <button
                type="button"
                onClick={() =>
                  setViewerState({
                    key: articleKey,
                    page: pageNum,
                    zoomed: !zoomed,
                    error: imgError,
                  })
                }
                className="btn-secondary px-2.5 py-1 rounded-[6px] ms-1 cursor-pointer"
              >
                {zoomed ? t('workbench.source.zoomOut') : t('workbench.source.zoomIn')}
              </button>
            </div>
          </div>
          {imgError ? (
            <Callout
              type="info"
              label={t('callout.note')}
              body={t('workbench.source.facsimileUnavailable')}
            />
          ) : (
            <div className="overflow-auto max-h-[520px] rounded-[8px] border border-[var(--hairline)] bg-[var(--sunken)] p-2">
              <img
                src={facsimileUrl}
                alt={`${article.textTitle} p. ${pageNum}`}
                onError={() =>
                  setViewerState({
                    key: articleKey,
                    page: pageNum,
                    zoomed,
                    error: true,
                  })
                }
                className={zoomed ? 'max-w-none w-[160%] h-auto' : 'w-full h-auto rounded-[4px]'}
              />
            </div>
          )}
        </div>
      )}

      {/* Extracted article excerpt as recorded from the JORADP source */}
      <div className="rounded-[10px] bg-[var(--sunken)] border border-[var(--hairline)] p-4 space-y-2">
        <div className="small-caps-label">{t('panel.fullText')}</div>
        <div className="space-y-2 font-serif-law text-[15px] leading-[24px] text-[var(--text-1)]">
          {(article.paragraphs || []).map((para, idx) => (
            <p key={idx}>{para}</p>
          ))}
        </div>
      </div>

      {!facsimileUrl && (
        <Callout
          type="info"
          label={t('callout.note')}
          body={t('workbench.source.facsimileUnavailable')}
        />
      )}
    </div>
  )
}
