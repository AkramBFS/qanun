import { useState, useRef } from 'react'
import { Icon } from '../primitives/Icons'
import {
  RankDot,
  EntityChip,
  Callout,
  ConfidenceMeter,
} from '../primitives/Primitives'
import { ResultTile, DerivationLadder } from './DerivationLadder'
import { useLocale, textDirection } from '../../i18n'
import { formatRefKeyLabel, parseArticleRef } from '../../api/client'
import llmAloneComparisons from '../../data/llmAloneComparisons.json'

function normalizeQuestionKey(q) {
  return String(q || '')
    .trim()
    .replace(/\s+/g, ' ')
    .toLowerCase()
}

function formatPlainBaselineText(text) {
  return String(text || '')
    .replace(/\*\*(.*?)\*\*/g, '$1')
    .replace(/^>\s?/gm, '')
    .trim()
}

function inferNormRankFromRef(ref) {
  const low = String(ref || '').toLowerCase()
  if (low.startsWith('constitution-')) return 1
  if (low.startsWith('decret-executif-') || low.startsWith('decret-presidentiel-')) return 3
  if (low.startsWith('arrete-')) return 4
  if (low.startsWith('circulaire-')) return 5
  return 2
}

function splitInlineClaims(shortAnswer, claims = []) {
  if (!shortAnswer) return { segments: [], trailingClaims: claims }
  let cursor = 0
  const segments = []
  const trailingClaims = []

  claims.forEach((cl) => {
    const idx = cl.sentence ? shortAnswer.indexOf(cl.sentence, cursor) : -1
    if (idx !== -1) {
      if (idx > cursor) {
        segments.push({ text: shortAnswer.slice(cursor, idx), claims: [] })
      }
      segments.push({ text: cl.sentence, claims: [cl] })
      cursor = idx + cl.sentence.length
    } else {
      trailingClaims.push(cl)
    }
  })

  if (cursor < shortAnswer.length) {
    segments.push({ text: shortAnswer.slice(cursor), claims: [] })
  }

  return { segments, trailingClaims }
}

// @feature F6.1  ClaimMarker - superscript rounded numeral chip with hover-card and Article tab trigger
// @tests   frontend/tests/AnswerSheet.test.jsx
// @demo    npm run dev
export function ClaimMarker({
  claim,
  citation,
  normRank = 2,
  verified = true,
  highlighted = false,
  onClick,
}) {
  /**
   * Render an interactive superscript claim badge linking a claim sentence to its cited article version.
   *
   * Example:
   *   <ClaimMarker claim={{ marker: 1, ref: 'loi-90-11#39', version_id: 4 }} onClick={openCitation} />
   */
  const { t } = useLocale()
  const [hovered, setHovered] = useState(false)
  const timerRef = useRef(null)

  const handleEnter = () => {
    timerRef.current = setTimeout(() => setHovered(true), 150)
  }
  const handleLeave = () => {
    if (timerRef.current) clearTimeout(timerRef.current)
    setHovered(false)
  }

  const rankNum = Number(normRank) || 2
  const isCirculaire = rankNum === 5
  const rankColorMap = {
    1: 'var(--rank-1)',
    2: 'var(--rank-2)',
    3: 'var(--rank-3)',
    4: 'var(--rank-4)',
    5: 'var(--rank-5)',
  }
  const color = rankColorMap[rankNum] || 'var(--accent)'
  const parsed = parseArticleRef(claim.ref)
  const refLabel = parsed
    ? `${formatRefKeyLabel(parsed.refKey)} · art. ${parsed.number}`
    : claim.ref

  const quoteLang = citation?.language || 'fr'
  const quoteDir = textDirection(quoteLang)

  return (
    <bdi dir="ltr" className="inline-block">
      <span
        className="relative inline-flex items-center align-super ms-1"
        onMouseEnter={handleEnter}
        onMouseLeave={handleLeave}
      >
        <button
          type="button"
          onClick={() => onClick && onClick(claim.ref, claim.version_id, claim.quote, claim.marker)}
          aria-label={t('claim.aria', { marker: claim.marker, label: refLabel })}
          className={`inline-flex items-center justify-center min-w-[16px] h-[16px] px-1 rounded-[4px] text-[10.5px] font-semibold tabular-nums leading-none transition-all duration-150 cursor-pointer ${
            isCirculaire ? 'border border-dashed' : 'border'
          } ${highlighted ? 'scale-110 ring-2 ring-[var(--accent-wash)]' : ''}`}
          style={{
            backgroundColor: verified && !isCirculaire ? color : 'transparent',
            color: verified && !isCirculaire ? '#FAF9F6' : color,
            borderColor: color,
          }}
        >
          {claim.marker}
        </button>

        {hovered && (
          <div
            role="tooltip"
            dir="ltr"
            className="absolute bottom-full start-0 mb-2 z-50 w-[330px] sm:w-[350px] p-3 rounded-[10px] bg-[var(--raised)] border border-[var(--hairline)] text-start pointer-events-none"
            style={{ boxShadow: 'var(--float-shadow)' }}
          >
            <div className="flex items-center justify-between gap-2 mb-1.5">
              <div className="flex items-center gap-1.5 min-w-0">
                <RankDot rank={rankNum} />
                <bdi dir="ltr" className="text-[12px] font-semibold text-[var(--text-1)] truncate">
                  {refLabel}
                </bdi>
              </div>
              <span className="inline-flex items-center gap-1 text-[10.5px] text-[var(--accent)] shrink-0">
                <Icon name="seal-verified" size={11} filled={verified} />
                <span>
                  {verified ? t('claim.validated') : t('claim.unvalidated')}
                </span>
              </span>
            </div>
            {citation && (
              <div className="text-[11px] text-[var(--text-3)] mb-1.5 flex items-center justify-between gap-2">
                <span>
                  {citation.valid_from || '—'} → {citation.valid_to || t('answer.inForce')}
                </span>
                <span className="px-1.5 py-0.2 rounded bg-[var(--sunken)] text-[10px]">
                  {citation.language === 'ar' ? 'AR' : t('common.sourceTextFr')}
                </span>
              </div>
            )}
            {claim.quote && (
              <div
                dir={quoteDir}
                lang={quoteLang}
                className="font-serif-law text-[14px] leading-[21px] text-[var(--text-1)] bg-[var(--accent-wash)] px-2 py-1 rounded-[5px] line-clamp-3"
              >
                «&nbsp;{claim.quote}&nbsp;»
              </div>
            )}
            <div className="mt-1.5 text-[11px] text-[var(--text-3)] flex justify-between">
              <span>{claim.version_id ? `v#${claim.version_id}` : ''}</span>
              <span className="text-[var(--accent)]">{t('claim.clickToOpen')}</span>
            </div>
          </div>
        )}
      </span>
    </bdi>
  )
}

// @feature F5.5  AnswerSheet - unboxed verified legal answer document with four sections (Sec. 6.3)
// @tests   frontend/tests/AnswerSheet.test.jsx
// @demo    npm run dev
export function AnswerSheet({
  turn,
  activeClaimMarker,
  onOpenPaneTab,
}) {
  /**
   * Render the four-part verified legal answer document:
   * (A) Short answer with clickable claim chips, (B) Plain explanation,
   * (C) Cited articles sorted by norm rank, and (D) Deterministic confidence and limits.
   *
   * Example:
   *   <AnswerSheet turn={turn} onOpenPaneTab={handleOpenPaneTab} />
   */
  const { t, formatText } = useLocale()
  const answer = turn?.rawAnswer
  const [showLadderInline, setShowLadderInline] = useState(false)
  const [copiedNotice, setCopiedNotice] = useState(null)

  if (!answer) return null

  const answerLang = answer.language || turn?.language || 'fr'
  const answerDir = textDirection(answerLang)

  const retrievedByRef = turn.retrievedByRef || {}
  const citedList = [...(answer.cited_articles || [])]
    .map((cit, idx) => ({
      ...cit,
      marker: idx + 1,
      norm_rank: retrievedByRef[cit.ref]?.norm_rank ?? inferNormRankFromRef(cit.ref),
    }))
    .sort((a, b) => a.norm_rank - b.norm_rank)

  const matchingBaseline = (Array.isArray(llmAloneComparisons) ? llmAloneComparisons : []).find(
    (entry) =>
      normalizeQuestionKey(entry.question) ===
      normalizeQuestionKey(answer.question || turn?.question)
  )

  const citedByVersion = {}
  const citedByRef = {}
  citedList.forEach((c) => {
    if (c.version_id !== undefined && c.version_id !== null) {
      citedByVersion[c.version_id] = c
    }
    if (c.ref && !citedByRef[c.ref]) {
      citedByRef[c.ref] = c
    }
  })

  const claimsWithMarkers = (answer.claims || []).map((cl, idx) => {
    const matchedCit =
      citedByVersion[cl.version_id] || citedByRef[cl.ref] || null
    const normRank =
      retrievedByRef[cl.ref]?.norm_rank ?? matchedCit?.norm_rank ?? 2
    return {
      ...cl,
      marker: idx + 1,
      normRank,
      citation: matchedCit,
    }
  })

  const checks = answer.verification?.checks || []
  const totalChecks = checks.length || claimsWithMarkers.length
  const passedChecks =
    checks.length > 0
      ? checks.filter((c) => c.passed).length
      : claimsWithMarkers.filter((c) => c.verified).length

  const { segments, trailingClaims } = splitInlineClaims(
    answer.short_answer || '',
    claimsWithMarkers
  )

  const explanationParagraphs = (answer.explanation || '')
    .split(/\n+/)
    .map((p) => p.trim())
    .filter(Boolean)

  const derivationSteps = Array.isArray(answer.derivation) ? answer.derivation : []
  const resultStep = derivationSteps.find((s) => s.kind === 'result') || null

  const confidenceMap = {
    high: { level: 4, label: t('confidence.high') },
    medium: { level: 3, label: t('confidence.medium') },
    low: { level: 2, label: t('confidence.low') },
    insufficient: { level: 1, label: t('confidence.insufficient') },
  }
  const confMeta = confidenceMap[answer.confidence] || confidenceMap.insufficient
  const confidenceSignals = (answer.confidence_reasons || []).map((reason) => ({
    label: reason,
    value: '',
  }))
  const hasCircularCitation = citedList.some((c) => Number(c.norm_rank) === 5)
  const confidenceCapped = Boolean(
    hasCircularCitation || (answer.confidence === 'medium' && answer.confidence_reasons?.length > 0)
  )

  const firstCited = citedList[0] || claimsWithMarkers[0] || null
  const firstRef = firstCited?.ref || null
  const firstVerId = firstCited?.version_id ?? null

  const handleCopy = () => {
    const refs = citedList
      .map((c) => {
        const parsed = parseArticleRef(c.ref)
        const name = parsed
          ? `${formatRefKeyLabel(parsed.refKey)} art. ${parsed.number}`
          : c.ref
        return `[${c.marker}] ${name} (${c.valid_from || '—'} → ${c.valid_to || t('answer.inForce')})`
      })
      .join('\n')
    const text = [answer.short_answer, answer.explanation, refs]
      .filter(Boolean)
      .join('\n\n')
    if (navigator?.clipboard?.writeText) {
      navigator.clipboard.writeText(text)
    }
    setCopiedNotice(t('answer.copiedWithRefs'))
    setTimeout(() => setCopiedNotice(null), 1500)
  }

  return (
    <div className="space-y-6 pt-1">
      {turn.piiWarning && (
        <Callout
          type="warning"
          label={t('answer.piiNoticeTitle')}
          body={t('answer.piiNoticeBody', {
            categories: (turn.piiCategories || []).join(', ') || 'PII',
          })}
        />
      )}

      {turn.hasSuperseded && (
        <Callout
          type="warning"
          label={t('answer.supersededBannerTitle')}
          body={t('answer.supersededBannerBody')}
          actionLabel={firstRef ? t('answer.viewInTimeMachine') : undefined}
          onAction={
            firstRef
              ? () =>
                  onOpenPaneTab('timemachine', {
                    ref: firstRef,
                    versionId: firstVerId,
                  })
              : undefined
          }
        />
      )}

      <div className="space-y-6">
        {/* Heading row: "(A) Short answer" and verification badge */}
        <div className="flex items-center justify-between gap-3">
          <span className="small-caps-label">{t('answer.sectionA')}</span>
          {totalChecks > 0 && (
            <button
              type="button"
              onClick={() => onOpenPaneTab('preuve', { turnId: turn.id })}
              className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-[var(--accent-wash)] border border-[var(--accent-border)] text-[12px] font-medium text-[var(--accent)] hover:opacity-90 cursor-pointer"
              title={t('answer.openProofTitle')}
            >
              <Icon name="seal-verified" size={14} filled={passedChecks === totalChecks} />
              <span>
                {t('answer.verifiedSeal', { passed: passedChecks, total: totalChecks })}
              </span>
            </button>
          )}
        </div>

        {/* Section (A) Short answer */}
        <section className="space-y-3 pb-6 border-b border-[var(--hairline)]">
          {resultStep && (
            <ResultTile
              resultTile={resultStep}
              onOpenCitation={(ref) => onOpenPaneTab('citation', { ref })}
            />
          )}

          {answer.short_answer ? (
            <div
              dir={answerDir}
              lang={answerLang}
              data-testid="answer-short-prose"
              className="font-serif-law text-[19px] leading-[30px] text-[var(--text-1)]"
            >
              {segments.map((seg, idx) => (
                <span key={idx}>
                  {seg.text}
                  {seg.claims.map((cl) => (
                    <ClaimMarker
                      key={cl.marker}
                      claim={cl}
                      citation={cl.citation}
                      normRank={cl.normRank}
                      verified={cl.verified}
                      highlighted={activeClaimMarker === cl.marker}
                      onClick={(ref, verId, quote, marker) =>
                        onOpenPaneTab('citation', {
                          ref,
                          versionId: verId,
                          highlightQuote: quote,
                          claimMarker: marker,
                        })
                      }
                    />
                  ))}
                </span>
              ))}
              {trailingClaims.map((cl) => (
                <ClaimMarker
                  key={cl.marker}
                  claim={cl}
                  citation={cl.citation}
                  normRank={cl.normRank}
                  verified={cl.verified}
                  highlighted={activeClaimMarker === cl.marker}
                  onClick={(ref, verId, quote, marker) =>
                    onOpenPaneTab('citation', {
                      ref,
                      versionId: verId,
                      highlightQuote: quote,
                      claimMarker: marker,
                    })
                  }
                />
              ))}
            </div>
          ) : (
            <div
              dir={answerDir}
              lang={answerLang}
              data-testid="answer-short-prose"
              className="font-serif-law text-[19px] leading-[30px] text-[var(--text-1)] space-y-1"
            >
              {claimsWithMarkers.map((cl) => (
                <span key={cl.marker} className="inline">
                  {cl.sentence}
                  <ClaimMarker
                    claim={cl}
                    citation={cl.citation}
                    normRank={cl.normRank}
                    verified={cl.verified}
                    highlighted={activeClaimMarker === cl.marker}
                    onClick={(ref, verId, quote, marker) =>
                      onOpenPaneTab('citation', {
                        ref,
                        versionId: verId,
                        highlightQuote: quote,
                        claimMarker: marker,
                      })
                    }
                  />{' '}
                </span>
              ))}
            </div>
          )}

          {derivationSteps.length > 0 && (
            <div className="pt-2">
              <button
                type="button"
                onClick={() => setShowLadderInline((v) => !v)}
                className="btn-ghost inline-flex items-center gap-1.5 px-2.5 py-1 -ms-2.5 rounded-[6px] text-[13px] font-medium text-[var(--accent)] cursor-pointer"
              >
                <Icon name="rule" size={15} />
                <span>
                  {showLadderInline ? t('answer.hideLadder') : t('answer.showLadder')}
                </span>
                <Icon
                  name="chevron-down"
                  size={13}
                  className={`transition-transform ${showLadderInline ? 'rotate-180' : ''}`}
                />
              </button>
              {showLadderInline && (
                <div className="mt-3">
                  <DerivationLadder
                    derivation={derivationSteps}
                    onOpenCitation={(ref) => onOpenPaneTab('citation', { ref })}
                  />
                </div>
              )}
            </div>
          )}
        </section>

        {/* Section (B) Plain explanation */}
        <section className="space-y-3 pb-6 border-b border-[var(--hairline)]">
          <div className="small-caps-label">{t('answer.sectionB')}</div>

          {citedList
            .filter((c) => Boolean(c.snapshot_note))
            .slice(0, 1)
            .map((c) => (
              <Callout
                key={c.version_id}
                type="info"
                label={t('callout.note')}
                body={c.snapshot_note}
              />
            ))}

          {explanationParagraphs.length > 0 ? (
            explanationParagraphs.map((para, idx) => (
              <p
                key={idx}
                dir={answerDir}
                lang={answerLang}
                data-testid="answer-explanation-prose"
                className="text-[15px] leading-[25px] text-[var(--text-1)]"
              >
                {answerLang === 'fr' ? formatText(para) : para}
              </p>
            ))
          ) : (
            <p className="text-[14px] text-[var(--text-3)] italic">
              {t('answer.noExplanation')}
            </p>
          )}
        </section>

        {/* Section (C) Cited articles */}
        <section
          id={`citations-${turn.id}`}
          className="space-y-2.5 pb-6 border-b border-[var(--hairline)]"
        >
          <div className="flex items-center justify-between flex-wrap gap-2">
            <span className="small-caps-label">
              {t('answer.sectionC', { count: citedList.length })}
            </span>
            <span className="text-[12px] text-[var(--text-3)]">{t('answer.sortedByNorm')}</span>
          </div>

          {citedList.length === 0 ? (
            <p className="text-[13.5px] text-[var(--text-3)] italic">
              {t('answer.noCitations')}
            </p>
          ) : (
            <div className="divide-y divide-[var(--hairline)] border-y border-[var(--hairline)]">
              {citedList.map((cit) => {
                const parsed = parseArticleRef(cit.ref)
                const titleText = parsed
                  ? `${formatRefKeyLabel(parsed.refKey)} · art. ${parsed.number}`
                  : cit.ref
                const validityRange = cit.valid_to
                  ? `${cit.valid_from || '—'} → ${cit.valid_to}`
                  : `${cit.valid_from || '—'} · ${t('answer.inForce')}`
                const langBadge =
                  cit.language === 'ar' ? 'AR' : t('common.sourceTextFr')
                const citDir = textDirection(cit.language || 'fr')

                return (
                  <div
                    key={`${cit.ref}-${cit.version_id}`}
                    role="button"
                    tabIndex={0}
                    onClick={() =>
                      onOpenPaneTab('citation', {
                        ref: cit.ref,
                        versionId: cit.version_id,
                      })
                    }
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' || e.key === ' ') {
                        e.preventDefault()
                        onOpenPaneTab('citation', {
                          ref: cit.ref,
                          versionId: cit.version_id,
                        })
                      }
                    }}
                    className="py-2.5 px-2 hover:bg-[var(--hover-wash)] transition-colors cursor-pointer space-y-1"
                  >
                    <div className="flex items-center justify-between gap-2 flex-wrap">
                      <div className="flex items-center gap-2 min-w-0 flex-wrap">
                        <span className="inline-flex items-center justify-center w-5 h-5 rounded-[4px] bg-[var(--sunken)] border border-[var(--hairline)] text-[11px] font-semibold tabular-nums">
                          {cit.marker}
                        </span>
                        <RankDot rank={cit.norm_rank} />
                        <bdi dir="ltr" className="font-medium text-[13.5px] text-[var(--text-1)]">
                          {titleText}
                        </bdi>
                        <span className="px-2 py-0.5 rounded-full bg-[var(--sunken)] text-[11.5px] text-[var(--text-2)]">
                          {validityRange}
                        </span>
                        {parsed?.refKey === 'constitution-1996-extract' && (
                          <span className="px-2 py-0.5 rounded-full bg-[var(--ambre-wash)] border border-[var(--ambre-border)] text-[11px] text-[var(--ambre)]">
                            {t('answer.unverifiedOrigin1996')}
                          </span>
                        )}
                        {cit.superseded && (
                          <span className="px-2 py-0.5 rounded-full bg-[var(--ambre-wash)] border border-[var(--ambre-border)] text-[11px] text-[var(--ambre)]">
                            {t('status.remplace')}
                          </span>
                        )}
                        {Number(cit.norm_rank) === 5 && (
                          <span className="px-2 py-0.5 rounded-full border border-dashed border-[var(--rank-5)] text-[11px] text-[var(--text-2)]">
                            {t('answer.adminInterpretation')}
                          </span>
                        )}
                      </div>

                      <div className="flex items-center gap-2 text-[11.5px] text-[var(--text-3)] shrink-0">
                        <span className="px-1.5 py-0.5 rounded bg-[var(--sunken)] text-[10.5px]">
                          {langBadge}
                        </span>
                        {cit.pdf_page && <span>p. {cit.pdf_page}</span>}
                        <span className="text-[var(--accent)] font-medium">
                          {t('answer.openBtn')} →
                        </span>
                      </div>
                    </div>

                    {cit.text && (
                      <p
                        dir={citDir}
                        lang={cit.language || 'fr'}
                        data-testid="cited-article-quote"
                        className="font-serif-law text-[14.5px] leading-[22px] text-[var(--text-2)] ps-7 line-clamp-2"
                      >
                        «&nbsp;{cit.text}&nbsp;»
                      </p>
                    )}
                  </div>
                )
              })}
            </div>
          )}
        </section>

        {/* Section (D) Confidence and limits */}
        <section className="space-y-3">
          <div className="small-caps-label">{t('answer.sectionD')}</div>
          <ConfidenceMeter
            level={confMeta.level}
            label={confMeta.label}
            capped={confidenceCapped}
            capReason={
              hasCircularCitation
                ? t('confidence.cappedDefault')
                : answer.confidence_reasons?.[0] || ''
            }
            signals={
              confidenceSignals.length > 0
                ? confidenceSignals
                : [{ label: t('confidence.noSignals'), value: `${passedChecks}/${totalChecks}` }]
            }
            limits={answer.limitations || []}
            limitsDir={answerDir}
            limitsLang={answerLang}
          />
        </section>

        {matchingBaseline && (
          <details className="rounded-[10px] border border-[var(--hairline)] bg-[var(--sunken)]/60 p-3.5 text-[13px]">
            <summary className="cursor-pointer font-medium text-[var(--text-1)] flex items-center justify-between gap-2">
              <span>{t('answer.compareLlmAloneTitle')}</span>
              <span className="text-[11.5px] font-mono-code text-[var(--text-3)]">
                {matchingBaseline.model} · {matchingBaseline.date}
              </span>
            </summary>
            <div className="mt-3 space-y-2.5 pt-2.5 border-t border-[var(--hairline)]">
              <div className="text-[11.5px] text-[var(--text-3)]">
                {t('answer.compareLlmAloneMeta', {
                  model: matchingBaseline.model,
                  date: matchingBaseline.date,
                })}
              </div>
              <div className="px-2.5 py-1.5 rounded bg-[var(--raised)] border border-[var(--hairline)] text-[12.5px] text-[var(--text-1)]">
                « {matchingBaseline.question} »
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div className="p-3 rounded-[8px] bg-[var(--raised)] border border-[var(--rouille-border)]/60 space-y-1.5">
                  <div className="small-caps-label text-[var(--rouille)]">
                    {t('answer.compareLlmAloneSide')}
                  </div>
                  <p className="text-[12.5px] leading-[19px] text-[var(--text-2)] whitespace-pre-line">
                    {formatPlainBaselineText(matchingBaseline.llm_alone?.text)}
                  </p>
                </div>
                <div className="p-3 rounded-[8px] bg-[var(--raised)] border border-[var(--accent)]/40 space-y-1.5">
                  <div className="small-caps-label text-[var(--accent)]">
                    {t('answer.compareSystemSide')}
                  </div>
                  <p className="text-[13px] font-medium text-[var(--text-1)]">
                    {answer.short_answer || matchingBaseline.system?.short_answer}
                  </p>
                  <div className="flex flex-wrap gap-1 pt-1">
                    {(matchingBaseline.system?.citations || []).map((c, idx) => (
                      <EntityChip key={idx} variant="article" label={c.ref} />
                    ))}
                  </div>
                </div>
              </div>
            </div>
          </details>
        )}
      </div>

      {/* Quiet action row */}
      <div className="pt-2 border-t border-[var(--hairline)] flex items-center justify-between flex-wrap gap-2">
        <div className="flex items-center gap-1 flex-wrap">
          {firstRef && (
            <>
              <button
                type="button"
                onClick={() =>
                  onOpenPaneTab('timemachine', { ref: firstRef, versionId: firstVerId })
                }
                className="btn-ghost h-8 px-2.5 rounded-[6px] inline-flex items-center gap-1.5 text-[12.5px] cursor-pointer"
              >
                <Icon name="time-machine" size={14} />
                <span>{t('answer.timeMachineBtn')}</span>
              </button>

              <button
                type="button"
                onClick={() =>
                  onOpenPaneTab('comparatif', { ref: firstRef, versionId: firstVerId })
                }
                className="btn-ghost h-8 px-2.5 rounded-[6px] inline-flex items-center gap-1.5 text-[12.5px] cursor-pointer"
              >
                <Icon name="redline" size={14} />
                <span>{t('answer.compareBtn')}</span>
              </button>
            </>
          )}

          <button
            type="button"
            onClick={handleCopy}
            className="btn-ghost h-8 px-2.5 rounded-[6px] inline-flex items-center gap-1.5 text-[12.5px] cursor-pointer"
          >
            <Icon name="copy" size={14} />
            <span>{t('answer.copy')}</span>
          </button>

          <button
            type="button"
            onClick={() => onOpenPaneTab('preuve', { turnId: turn.id })}
            className="btn-ghost h-8 px-2.5 rounded-[6px] inline-flex items-center gap-1.5 text-[12.5px] text-[var(--accent)] font-medium cursor-pointer"
          >
            <Icon name="seal-verified" size={14} />
            <span>{t('answer.openProof')}</span>
          </button>

          {copiedNotice && (
            <span className="text-[12px] text-[var(--accent)] font-medium ms-1">
              {copiedNotice}
            </span>
          )}
        </div>

        <span className="text-[12px] text-[var(--text-3)] tabular-nums">
          {t('answer.receiptChecksDynamic', { passed: passedChecks, total: totalChecks })} ·{' '}
          {t('answer.receiptSources', { count: citedList.length })}
          {turn.work_log?.total_duration ? ` · ${turn.work_log.total_duration}` : ''}
        </span>
      </div>
    </div>
  )
}
