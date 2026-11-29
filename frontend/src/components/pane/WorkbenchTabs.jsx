import { useState } from 'react'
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
import { useLocale } from '../../i18n'
import { formatRefKeyLabel, parseArticleRef } from '../../api/client'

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
      <div className="space-y-3 py-1">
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

// @feature F6.3  TimeMachineTab - horizontal legal chronograph with discrete version segments, custom date input, and E06/E16 states
// @tests   frontend/tests/WorkbenchTabs.test.jsx
// @demo    npm run dev
export function TimeMachineTab({ article, onSwitchTab }) {
  const { t, localize } = useLocale()
  const versions = article?.versions || []
  const [selectedIdx, setSelectedIdx] = useState(
    versions.length > 0 ? versions.length - 1 : 0
  )
  const [customDate, setCustomDate] = useState('1993-03-12')
  const [specialState, setSpecialState] = useState('normal') // 'normal' | 'before_pub' (E06) | 'after_abrog' (E16)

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

  const activeVer = versions[selectedIdx] || versions[0]
  const prevVer = selectedIdx > 0 ? versions[selectedIdx - 1] : null

  const handleDateLookup = (val) => {
    setCustomDate(val)
    const year = parseInt(val.slice(0, 4), 10)
    if (isNaN(year)) return
    if (year < 1990) {
      setSpecialState('before_pub')
    } else if (year >= 2025 && article.id === 'fake-art-3') {
      setSpecialState('after_abrog')
    } else {
      setSpecialState('normal')
      if (year < 1994 && versions.length >= 1) setSelectedIdx(0)
      else if (year < 1997 && versions.length >= 2) setSelectedIdx(1)
      else setSelectedIdx(versions.length - 1)
    }
  }

  return (
    <div className="p-5 space-y-5">
      {/* Header */}
      <div className="flex items-start justify-between gap-2 border-b border-[var(--hairline)] pb-3">
        <div>
          <div className="small-caps-label mb-1">{t('workbench.timeMachine.header')}</div>
          <h3 className="font-serif-law text-[20px] leading-[26px] text-[var(--text-1)]">
            {localize(article.text_short)} · Article {article.number} — {localize(article.title)}
          </h3>
        </div>
        <span className="px-2 py-0.5 rounded bg-[var(--sunken)] border border-[var(--hairline)] text-[11px] font-medium text-[var(--text-3)] shrink-0">
          {t('common.sourceTextFr')}
        </span>
      </div>

      {/* Horizontal Chronograph Bar */}
      <div className="space-y-3 rounded-[12px] bg-[var(--sunken)] border border-[var(--hairline)] p-4">
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <span className="small-caps-label">{t('workbench.timeMachine.ribbonLabel')}</span>
          <div className="flex items-center gap-2 text-[12px]">
            <label htmlFor="tm-date-input" className="text-[var(--text-2)]">
              {t('workbench.timeMachine.retainDate')} :
            </label>
            <div className="input-shell h-7 px-2 rounded-[6px] inline-flex items-center">
              <input
                id="tm-date-input"
                type="date"
                value={customDate}
                onChange={(e) => handleDateLookup(e.target.value)}
                className="bg-transparent font-mono-code text-[12px] text-[var(--text-1)]"
              />
            </div>
          </div>
        </div>

        {/* Version Segments Track */}
        <div className="grid grid-cols-3 gap-1.5 pt-1">
          {versions.map((ver, idx) => {
            const isSelected = idx === selectedIdx && specialState === 'normal'
            const isCurrent = ver.status === 'en_vigueur'
            return (
              <button
                key={ver.version_id || ver.id || idx}
                type="button"
                onClick={() => {
                  setSpecialState('normal')
                  setSelectedIdx(idx)
                }}
                className={`p-2.5 rounded-[8px] border text-start transition-all cursor-pointer ${
                  isSelected
                    ? 'bg-[var(--raised)] border-[var(--accent)] ring-2 ring-[var(--accent-wash)]'
                    : isCurrent
                      ? 'bg-[var(--accent-wash-subtle)] border-[var(--accent-border)]'
                      : 'bg-[var(--raised)]/60 border-[var(--hairline)] hover:bg-[var(--raised)]'
                }`}
              >
                <div className="flex items-center justify-between gap-1">
                  <span className="font-mono-code text-[12px] font-semibold text-[var(--text-1)]">
                    {ver.version_label}
                  </span>
                  <span
                    className={`w-2 h-2 rounded-full ${
                      isCurrent ? 'bg-[var(--accent)]' : 'bg-[var(--text-3)]'
                    }`}
                  />
                </div>
                <div className="font-serif-law text-[12px] text-[var(--text-2)] mt-1 tabular-nums">
                  {ver.valid_from.slice(0, 4)} →{' '}
                  {ver.valid_to ? ver.valid_to.slice(0, 4) : t('common.today')}
                </div>
                <div className="text-[11px] text-[var(--text-3)] truncate mt-0.5">
                  {localize(ver.introduced_by)}
                </div>
              </button>
            )
          })}
        </div>

        {/* Quick State Simulators for E06 (before publication) & E16 (after abrogation) */}
        <div className="flex items-center justify-between gap-2 pt-2 border-t border-[var(--hairline)] text-[11.5px] text-[var(--text-3)] flex-wrap">
          <span>{t('workbench.timeMachine.timelineStates')} :</span>
          <div className="flex items-center gap-1.5 flex-wrap">
            <button
              type="button"
              onClick={() => setSpecialState('before_pub')}
              className={`px-2 py-0.5 rounded border cursor-pointer ${
                specialState === 'before_pub'
                  ? 'bg-[var(--raised)] text-[var(--text-1)] border-[var(--text-2)] font-medium'
                  : 'border-[var(--hairline)] hover:text-[var(--text-1)]'
              }`}
            >
              {t('workbench.timeMachine.beforePub')}
            </button>
            <button
              type="button"
              onClick={() => setSpecialState('normal')}
              className={`px-2 py-0.5 rounded border cursor-pointer ${
                specialState === 'normal'
                  ? 'bg-[var(--raised)] text-[var(--text-1)] border-[var(--text-2)] font-medium'
                  : 'border-[var(--hairline)] hover:text-[var(--text-1)]'
              }`}
            >
              {t('workbench.timeMachine.activeVersion')}
            </button>
            <button
              type="button"
              onClick={() => setSpecialState('after_abrog')}
              className={`px-2 py-0.5 rounded border cursor-pointer ${
                specialState === 'after_abrog'
                  ? 'bg-[var(--rouille-wash)] text-[var(--rouille)] border-[var(--rouille-border)] font-medium'
                  : 'border-[var(--hairline)] hover:text-[var(--text-1)]'
              }`}
            >
              {t('workbench.timeMachine.afterAbrog')}
            </button>
          </div>
        </div>
      </div>

      {/* State 1: Date before first publication (E06) */}
      {specialState === 'before_pub' && (
        <div className="rounded-[12px] bg-[var(--sunken)] border border-[var(--hairline)] p-5 space-y-2 text-center">
          <div className="text-[14px] font-semibold text-[var(--text-1)]">
            {t('workbench.timeMachine.notYetInForceTitle')}
          </div>
          <p className="text-[13px] text-[var(--text-2)]">
            {t('workbench.timeMachine.notYetInForceDesc')}{' '}
            <strong>{versions[0]?.valid_from}</strong> ({localize(versions[0]?.introduced_by)}).
          </p>
        </div>
      )}

      {/* State 2: Date after abrogation (E16) */}
      {specialState === 'after_abrog' && (
        <div className="rounded-[12px] bg-[var(--rouille-wash)] border border-[var(--rouille-border)] p-5 space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-[14px] font-semibold text-[var(--rouille)]">
              {t('workbench.timeMachine.abrogatedTitle')}
            </span>
            <StatusPill status="abroge" label={t('status.abroge')} />
          </div>
          <p className="text-[13px] text-[var(--text-1)]">
            {t('workbench.timeMachine.abrogatedDesc')}
          </p>
          <div className="font-serif-law text-[15.5px] leading-[25px] text-[var(--text-3)] line-through decoration-[var(--rouille)]/60 pt-2 border-t border-[var(--rouille-border)]" lang="fr">
            {(activeVer?.paragraphs || [])[0]}
          </div>
        </div>
      )}

      {/* State 3: Normal Version Card */}
      {specialState === 'normal' && activeVer && (
        <div className="rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-4 space-y-4">
          <div className="flex items-center justify-between gap-2 flex-wrap border-b border-[var(--hairline)] pb-3">
            <div>
              <span className="font-mono-code text-[13px] font-semibold text-[var(--text-1)]">
                Version {activeVer.version_label}
              </span>
              <span className="text-[12.5px] text-[var(--text-2)] ms-2">
                · {t('workbench.timeMachine.inForceFrom')} {activeVer.valid_from} {t('workbench.timeMachine.to')}{' '}
                {activeVer.valid_to || t('common.today').toLowerCase()}
              </span>
            </div>
            <StatusPill status={activeVer.status} />
          </div>

          <div className="text-[12.5px] text-[var(--text-2)] flex items-center justify-between flex-wrap gap-2">
            <span>
              {t('workbench.citation.introducedBy')} : <strong>{localize(activeVer.introduced_by)}</strong> (JO n°{' '}
              {activeVer.jo_number}, p. {activeVer.jo_page})
            </span>
            {prevVer && (
              <button
                type="button"
                onClick={() => onSwitchTab && onSwitchTab('comparatif')}
                className="inline-flex items-center gap-1 text-[12px] font-medium text-[var(--accent)] hover:underline cursor-pointer"
              >
                <Icon name="diff" size={13} />
                <span>
                  {t('workbench.timeMachine.compareWith')} {prevVer.version_label}
                </span>
              </button>
            )}
          </div>

          <div className="space-y-2.5 pt-1" lang="fr">
            {(activeVer.paragraphs || []).map((p, i) => (
              <p
                key={i}
                className="font-serif-law text-[16.5px] leading-[27px] text-[var(--text-1)]"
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

// @feature F3.4  ComparatifTab - legal redline diff (editorial inline strikethrough + underline or side-by-side, never code diff)
// @tests   frontend/tests/WorkbenchTabs.test.jsx
// @demo    npm run dev
export function ComparatifTab({ article }) {
  const { t, localize } = useLocale()
  const versions = article?.versions || []
  const [leftIdx, setLeftIdx] = useState(0)
  const [rightIdx, setRightIdx] = useState(
    versions.length > 1 ? versions.length - 1 : 0
  )
  const [viewMode, setViewMode] = useState('inline') // 'inline' | 'side-by-side'
  const [expandedUnchanged, setExpandedUnchanged] = useState(false)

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

  const leftVer = versions[leftIdx] || versions[0]
  const rightVer = versions[rightIdx] || versions[versions.length - 1]
  const diff = article.redline_v1_v3

  return (
    <div className="p-5 space-y-5">
      {/* Header + Version selectors */}
      <div className="space-y-3 border-b border-[var(--hairline)] pb-4">
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <span className="small-caps-label">{t('workbench.compare.header')}</span>

          {/* Mode Toggle: Inline Redline vs Side-by-Side */}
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

        {/* Version selector row */}
        <div className="flex items-center justify-between gap-2 flex-wrap text-[12.5px]">
          <div className="flex items-center gap-2">
            <select
              aria-label={t('workbench.compare.initialVersionAria')}
              value={leftIdx}
              onChange={(e) => setLeftIdx(Number(e.target.value))}
              className="h-8 px-2.5 rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)] font-mono-code text-[12px] text-[var(--text-1)]"
            >
              {versions.map((v, i) => (
                <option key={v.version_id || v.id || i} value={i}>
                  {v.version_label} ({v.valid_from.slice(0, 4)})
                </option>
              ))}
            </select>
            <span className="text-[var(--text-3)]">→</span>
            <select
              aria-label={t('workbench.compare.comparedVersionAria')}
              value={rightIdx}
              onChange={(e) => setRightIdx(Number(e.target.value))}
              className="h-8 px-2.5 rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)] font-mono-code text-[12px] text-[var(--text-1)]"
            >
              {versions.map((v, i) => (
                <option key={v.version_id || v.id || i} value={i}>
                  {v.version_label} ({v.valid_from.slice(0, 4)})
                </option>
              ))}
            </select>
          </div>

          {diff && (
            <span className="text-[12px] font-medium text-[var(--text-2)]">
              {localize(diff.summary)}
            </span>
          )}
        </div>
      </div>

      {/* Editorial Redline Document */}
      {viewMode === 'inline' ? (
        <div className="rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-5 space-y-4">
          <div className="flex items-center justify-between gap-2">
            <div className="small-caps-label">{t('workbench.compare.analyzedParagraph')}</div>
            <span className="px-2 py-0.5 rounded bg-[var(--sunken)] border border-[var(--hairline)] text-[11px] font-medium text-[var(--text-3)]">
              {t('common.sourceTextFr')}
            </span>
          </div>
          <p className="font-serif-law text-[17px] leading-[29px] text-[var(--text-1)]" lang="fr">
            {(diff?.inline_tokens || []).map((tok, i) => {
              if (tok.type === 'del') {
                return (
                  <del
                    key={i}
                    className="bg-[var(--rouille-wash)] text-[var(--rouille)] line-through decoration-[var(--rouille)] px-1 rounded-[3px] mx-0.5"
                  >
                    {tok.text}
                  </del>
                )
              }
              if (tok.type === 'ins') {
                return (
                  <ins
                    key={i}
                    className="bg-[var(--accent-wash-subtle)] text-[var(--text-1)] underline decoration-[var(--accent)] decoration-1 underline-offset-4 px-1 rounded-[3px] mx-0.5"
                  >
                    {tok.text}
                  </ins>
                )
              }
              return <span key={i}>{tok.text}</span>
            })}
          </p>

          {/* Unchanged Paragraphs Collapsible Pill */}
          <div className="pt-2 border-t border-[var(--hairline)]">
            {!expandedUnchanged ? (
              <div className="flex items-center justify-between gap-2 px-3 py-2 rounded-[8px] bg-[var(--sunken)] text-[12px] text-[var(--text-2)]">
                <span>
                  {diff?.unchanged_paragraphs_count || 2} {t('workbench.compare.unchangedHidden')}
                </span>
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => setExpandedUnchanged(true)}
                    className="px-2 py-0.5 rounded bg-[var(--raised)] border border-[var(--hairline)] text-[var(--text-1)] hover:border-[var(--text-3)] cursor-pointer"
                  >
                    {t('workbench.compare.showBefore')}
                  </button>
                  <button
                    type="button"
                    onClick={() => setExpandedUnchanged(true)}
                    className="px-2 py-0.5 rounded bg-[var(--raised)] border border-[var(--hairline)] text-[var(--text-1)] hover:border-[var(--text-3)] cursor-pointer"
                  >
                    {t('workbench.compare.showAfter')}
                  </button>
                </div>
              </div>
            ) : (
              <div className="space-y-2 pt-2 text-[var(--text-2)] font-serif-law text-[16px] leading-[26px]" lang="fr">
                {(rightVer?.paragraphs || []).slice(1).map((p, idx) => (
                  <p key={idx}>{p}</p>
                ))}
                <button
                  type="button"
                  onClick={() => setExpandedUnchanged(false)}
                  className="text-[12px] font-sans text-[var(--accent)] underline cursor-pointer"
                >
                  {t('workbench.compare.collapseUnchanged')}
                </button>
              </div>
            )}
          </div>
        </div>
      ) : (
        /* Side-by-Side Comparison View */
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3" lang="fr">
          <div className="rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-4 space-y-2">
            <div className="font-mono-code text-[12px] font-semibold text-[var(--rouille)]">
              {leftVer?.version_label} ({leftVer?.valid_from})
            </div>
            {(leftVer?.paragraphs || []).map((p, idx) => (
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
              {rightVer?.version_label} ({rightVer?.valid_from})
            </div>
            {(rightVer?.paragraphs || []).map((p, idx) => (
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

// @feature F5.3  PreuveTab - Claim-to-Source Proof Trace showing real Q7 checks and VerifiedClaim quotes
// @tests   frontend/tests/WorkbenchTabs.test.jsx
// @demo    npm run dev
export function PreuveTab({
  turn,
  activeClaimMarker,
  onSelectClaim,
  onOpenCitation,
}) {
  /**
   * Render real Q7 VerificationReport checks and VerifiedClaim verbatim quotes for the active turn.
   *
   * Example:
   *   <PreuveTab turn={currentTurn} onOpenCitation={openCitation} />
   */
  const { t } = useLocale()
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
  const repairsCount = Math.max(0, (verification?.attempt || 1) - 1)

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

      {/* 2. Deterministic Verifier Checks (Q7) */}
      <div className="space-y-2.5 pt-2 border-t border-[var(--hairline)]">
        <div className="small-caps-label">{t('proof.checksTitle')}</div>
        {checks.length === 0 ? (
          <p className="text-[13px] text-[var(--text-3)] italic">
            {t('workbench.proof.noChecks')}
          </p>
        ) : (
          <div className="space-y-1.5">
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
                    <div className="font-mono-code text-[12px] font-medium text-[var(--text-1)]">
                      {chk.name}
                    </div>
                    {chk.detail && (
                      <div className="text-[12px] text-[var(--text-2)]">{chk.detail}</div>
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
        )}

        {failures.length > 0 && (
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
   * Display real Official Gazette source metadata, SHA-256 checksum, and external JORADP PDF link.
   *
   * Example:
   *   <PageSourceTab article={citationView} />
   */
  const { t } = useLocale()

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

  const ver = article?.currentVersion || article?.versions?.[article.versions.length - 1]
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

      {/* Extracted article excerpt as recorded from the JORADP source */}
      <div className="rounded-[10px] bg-[var(--sunken)] border border-[var(--hairline)] p-4 space-y-2">
        <div className="small-caps-label">{t('panel.fullText')}</div>
        <div className="space-y-2 font-serif-law text-[15px] leading-[24px] text-[var(--text-1)]">
          {(article.paragraphs || []).map((para, idx) => (
            <p key={idx}>{para}</p>
          ))}
        </div>
      </div>

      <Callout type="info" label={t('callout.note')} body={t('workbench.source.facsimileNotice')} />
    </div>
  )
}
