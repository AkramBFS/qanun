import { useState, useEffect, useRef } from 'react'
import { Icon } from '../primitives/Icons'
import {
  RankDot,
  EntityChip,
  Callout,
  StatusPill,
  ConfidenceMeter,
} from '../primitives/Primitives'
import { ResultTile, DerivationLadder } from './DerivationLadder'
import { useLocale } from '../../i18n'

// @feature F6.1  ClaimMarker - superscript rounded numeral chip with hover-card and Article tab trigger
// @tests   frontend/tests/AnswerSheet.test.jsx
// @demo    npm run dev
export function ClaimMarker({
  claim,
  citation,
  verified = true,
  highlighted = false,
  onClick,
}) {
  const { t, pick, formatText } = useLocale()
  const [hovered, setHovered] = useState(false)
  const timerRef = useRef(null)

  const handleEnter = () => {
    timerRef.current = setTimeout(() => setHovered(true), 150)
  }
  const handleLeave = () => {
    if (timerRef.current) clearTimeout(timerRef.current)
    setHovered(false)
  }

  const rankNum = Number(claim.rank) || 2
  const isCirculaire = rankNum === 5
  const rankColorMap = {
    1: 'var(--rank-1)',
    2: 'var(--rank-2)',
    3: 'var(--rank-3)',
    4: 'var(--rank-4)',
    5: 'var(--rank-5)',
  }
  const color = rankColorMap[rankNum] || 'var(--accent)'

  return (
    <span
      className="relative inline-flex items-center align-super ms-1"
      onMouseEnter={handleEnter}
      onMouseLeave={handleLeave}
    >
      <button
        type="button"
        onClick={() => onClick && onClick(claim.art_id, claim.version_id)}
        aria-label={t('claim.aria', { marker: claim.marker, label: claim.label })}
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

      {hovered && citation && (
        <div
          role="tooltip"
          className="absolute bottom-full start-0 mb-2 z-50 w-[330px] sm:w-[350px] p-3 rounded-[10px] bg-[var(--raised)] border border-[var(--hairline)] text-start pointer-events-none"
          style={{ boxShadow: 'var(--float-shadow)' }}
        >
          <div className="flex items-center justify-between gap-2 mb-1.5">
            <div className="flex items-center gap-1.5 min-w-0">
              <RankDot rank={citation.rank} />
              <span className="text-[12px] font-semibold text-[var(--text-1)] truncate">
                {formatText(pick(citation.text_name))} · {citation.article_num}
              </span>
            </div>
            <span className="inline-flex items-center gap-1 text-[10.5px] text-[var(--accent)] shrink-0">
              <Icon name="seal-verified" size={11} filled={citation.validated} />
              <span>
                {citation.validated ? t('claim.validated') : t('claim.unvalidated')}
              </span>
            </span>
          </div>
          <div className="text-[11px] text-[var(--text-3)] mb-1.5 flex items-center justify-between gap-2">
            <span>{formatText(pick(citation.version_badge))}</span>
            <span className="px-1.5 py-0.2 rounded bg-[var(--sunken)] text-[10px]">
              {t('common.sourceTextFr')}
            </span>
          </div>
          <div className="font-serif-law text-[14px] leading-[21px] text-[var(--text-1)] bg-[var(--accent-wash)] px-2 py-1 rounded-[5px]">
            «&nbsp;{citation.supporting_sentence}&nbsp;»
          </div>
          <div className="mt-1.5 text-[11px] text-[var(--text-3)] flex justify-between">
            <span>{citation.jo_ref}</span>
            <span className="text-[var(--accent)]">{t('claim.clickToOpen')}</span>
          </div>
        </div>
      )}
    </span>
  )
}

// @feature F5.5  AnswerSheet - unboxed verified legal answer document on the page with sections (A) Short answer, (B) Explanation, (C) Cited articles rows, (D) Confidence & limits (Sec. 6.3)
// @tests   frontend/tests/AnswerSheet.test.jsx
// @demo    npm run dev
export function AnswerSheet({
  turn,
  activeClaimMarker,
  onOpenPaneTab,
}) {
  const { t, pick, formatText } = useLocale()
  const answer = turn?.answer
  const [hoveredSentenceIdx, setHoveredSentenceIdx] = useState(null)
  const [showLadderInline, setShowLadderInline] = useState(false)
  const [verifiedCount, setVerifiedCount] = useState(0)
  const [sealStamped, setSealStamped] = useState(false)
  const [copiedNotice, setCopiedNotice] = useState(null)

  useEffect(() => {
    const totalMarkers = (answer?.citations || []).length || 3
    const timers = [
      setTimeout(() => {
        setVerifiedCount(0)
        setSealStamped(false)
      }, 0),
    ]
    for (let i = 1; i <= totalMarkers; i += 1) {
      timers.push(
        setTimeout(() => {
          setVerifiedCount(i)
        }, 120 + i * 60)
      )
    }
    timers.push(
      setTimeout(() => {
        setSealStamped(true)
      }, 180 + totalMarkers * 65)
    )
    return () => timers.forEach(clearTimeout)
  }, [turn?.id, answer?.citations])

  if (!answer) return null

  const citationsMap = {}
  ;(answer.citations || []).forEach((c) => {
    citationsMap[c.marker] = c
  })

  const handleCopy = () => {
    const shortText = (answer.short_answer || [])
      .map(
        (s) =>
          `${formatText(pick(s.text))} [${(s.claims || []).map((c) => c.marker).join(', ')}]`
      )
      .join('. ')
    const refs = (answer.citations || [])
      .map(
        (c) =>
          `[${c.marker}] ${formatText(pick(c.text_name))} ${c.article_num} (${formatText(
            pick(c.version_badge)
          )}) — ${c.jo_ref}`
      )
      .join('\n')
    if (navigator?.clipboard?.writeText) {
      navigator.clipboard.writeText(`${shortText}\n\n${refs}`)
    }
    setCopiedNotice(t('answer.copied'))
    setTimeout(() => setCopiedNotice(null), 1500)
  }

  const firstArtId = answer.citations?.[0]?.art_id || 'fake-art-1'

  return (
    <div className="space-y-6 pt-1">
      {/* Unboxed Answer Document (Sec. 6.3: no surrounding card, separated by headings and 24px spacing) */}
      <div className="space-y-6">
        {/* Heading row: "Answer" on the left, "Verified · 6/6" badge on the right (Sec. 6.3) */}
        <div className="flex items-center justify-between gap-3">
          <span className="small-caps-label">{t('answer.sectionA')}</span>
          <button
            type="button"
            onClick={() => onOpenPaneTab('preuve', { turnId: turn.id })}
            className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-[var(--accent-wash)] border border-[var(--accent-border)] text-[12px] font-medium text-[var(--accent)] hover:opacity-90 cursor-pointer transition-transform"
            title={t('answer.openProofTitle')}
          >
            <Icon name="seal-verified" size={14} filled={sealStamped} />
            <span>
              {formatText(pick(answer.seal_label)) ||
                t('answer.verifiedSeal', { passed: 6, total: 6 })}
            </span>
          </button>
        </div>

        {/* Section (A) Short answer */}
        <section className="space-y-3 pb-6 border-b border-[var(--hairline)]">
          {answer.result_tile && (
            <ResultTile
              resultTile={answer.result_tile}
              onOpenCitation={(artId) => onOpenPaneTab('citation', { artId })}
            />
          )}

          <div className="font-serif-law text-[19px] leading-[30px] text-[var(--text-1)]">
            {(answer.short_answer || []).map((sentence, idx) => {
              const isHighlighted =
                hoveredSentenceIdx === idx ||
                (sentence.claims || []).some((c) => c.marker === activeClaimMarker)
              return (
                <span
                  key={idx}
                  onMouseEnter={() => setHoveredSentenceIdx(idx)}
                  onMouseLeave={() => setHoveredSentenceIdx(null)}
                  className={`inline transition-colors rounded-[4px] px-0.5 ${
                    isHighlighted ? 'bg-[var(--accent-wash)]' : ''
                  }`}
                >
                  {formatText(pick(sentence.text))}.
                  {(sentence.claims || []).map((cl, cIdx) => (
                    <ClaimMarker
                      key={cIdx}
                      claim={cl}
                      citation={citationsMap[cl.marker]}
                      verified={verifiedCount >= cl.marker}
                      highlighted={isHighlighted}
                      onClick={(artId, verId) =>
                        onOpenPaneTab('citation', { artId, versionId: verId })
                      }
                    />
                  ))}{' '}
                </span>
              )
            })}
          </div>

          {/* Inline Derivation Ladder toggle for practical cases (Sec. 6.4) */}
          {answer.derivation && (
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
                    derivation={answer.derivation}
                    resultTile={answer.result_tile}
                    onOpenCitation={(artId) => onOpenPaneTab('citation', { artId })}
                  />
                </div>
              )}
            </div>
          )}
        </section>

        {/* Section (B) Explanation */}
        <section className="space-y-4 pb-6 border-b border-[var(--hairline)]">
          <div className="small-caps-label">{t('answer.sectionB')}</div>

          {/* Inline callouts with 3px left border (Sec. 6.3) */}
          {(answer.explanation?.callouts || []).map((cal, idx) => (
            <Callout
              key={idx}
              type={cal.type}
              label={cal.label}
              body={cal.body}
              actionLabel={cal.action_label}
              onAction={
                cal.action_tab
                  ? () => onOpenPaneTab(cal.action_tab, { artId: cal.art_id || firstArtId })
                  : undefined
              }
            />
          ))}

          {/* Subsections with h3, paragraphs, verbatim quotes, and at most one table */}
          {(answer.explanation?.sections || []).map((sec, idx) => {
            const headersList = Array.isArray(sec.table?.headers)
              ? sec.table.headers
              : pick(sec.table?.headers) || []

            return (
              <div key={idx} className="space-y-2.5">
                {sec.heading && (
                  <h3 className="font-sans-ui text-[15.5px] font-semibold text-[var(--text-1)] pt-1">
                    {formatText(pick(sec.heading))}
                  </h3>
                )}
                {(sec.paragraphs || []).map((p, pIdx) => (
                  <p
                    key={pIdx}
                    className="text-[15px] leading-[25px] text-[var(--text-1)]"
                  >
                    {formatText(pick(p))}
                  </p>
                ))}

                {/* Verbatim quoted French corpus excerpt with "Source text · French" badge (Sec. 3, Sec. 6.3) */}
                {sec.quote && (
                  <blockquote
                    className="my-3 ps-4 py-1.5 space-y-2"
                    style={{
                      borderInlineStartWidth: '2px',
                      borderInlineStartStyle: sec.quote.rank === 5 ? 'dashed' : 'solid',
                      borderInlineStartColor: `var(--rank-${sec.quote.rank || 2})`,
                    }}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="px-2 py-0.5 rounded bg-[var(--sunken)] border border-[var(--hairline)] text-[11px] text-[var(--text-3)]">
                        {t('common.sourceTextFr')}
                      </span>
                    </div>
                    <div className="font-serif-law text-[16.5px] leading-[27px] text-[var(--text-1)]">
                      <span>{sec.quote.before}</span>
                      <span className="bg-[var(--accent-wash)] px-1 py-0.5 rounded-[4px]">
                        {sec.quote.highlight}
                      </span>
                      <span>{sec.quote.after}</span>
                    </div>
                    {sec.quote.attribution && (
                      <footer className="flex items-center gap-1.5 flex-wrap text-[12.5px] text-[var(--text-3)]">
                        <EntityChip
                          variant="texte"
                          rank={sec.quote.rank}
                          label={sec.quote.attribution.text}
                          onClick={() =>
                            onOpenPaneTab('citation', { artId: sec.quote.attribution.art_id })
                          }
                        />
                        <EntityChip
                          variant="article"
                          label={sec.quote.attribution.article}
                          onClick={() =>
                            onOpenPaneTab('citation', { artId: sec.quote.attribution.art_id })
                          }
                        />
                        <EntityChip
                          variant="date"
                          label={sec.quote.attribution.validity}
                          onClick={() =>
                            onOpenPaneTab('timemachine', { artId: sec.quote.attribution.art_id })
                          }
                        />
                        <EntityChip
                          variant="page"
                          label={sec.quote.attribution.page}
                          onClick={() =>
                            onOpenPaneTab('citation', { artId: sec.quote.attribution.art_id })
                          }
                        />
                      </footer>
                    )}
                  </blockquote>
                )}

                {sec.table && (
                  <div className="juri-scroll overflow-x-auto pt-1">
                    <table className="w-full text-start border-collapse">
                      <thead>
                        <tr className="border-b border-[var(--hairline)]">
                          {headersList.map((h, hIdx) => (
                            <th
                              key={hIdx}
                              className="py-2 px-3 text-start small-caps-label whitespace-nowrap"
                            >
                              {h}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {(sec.table.rows || []).map((row, rIdx) => (
                          <tr
                            key={rIdx}
                            className="h-[42px] border-b border-[var(--hairline)] text-[13.5px]"
                          >
                            {row.map((cell, cIdx) => (
                              <td key={cIdx} className="py-2 px-3 text-[var(--text-1)]">
                                {typeof cell === 'object' && cell !== null && cell.status ? (
                                  <StatusPill status={cell.status} label={cell.label} />
                                ) : (
                                  formatText(pick(cell))
                                )}
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            )
          })}
        </section>

        {/* Section (C) Cited articles — compact list of rows, NOT big cards (Sec. 6.3) */}
        <section
          id={`citations-${turn.id}`}
          className="space-y-2.5 pb-6 border-b border-[var(--hairline)]"
        >
          <div className="flex items-center justify-between flex-wrap gap-2">
            <span className="small-caps-label">
              {t('answer.sectionC', { count: (answer.citations || []).length })}
            </span>
            <span className="text-[12px] text-[var(--text-3)]">{t('answer.sortedByNorm')}</span>
          </div>

          <div className="divide-y divide-[var(--hairline)] border-y border-[var(--hairline)]">
            {(answer.citations || []).map((cit) => (
              <div
                key={cit.marker}
                role="button"
                tabIndex={0}
                onClick={() =>
                  onOpenPaneTab('citation', {
                    artId: cit.art_id,
                    versionId: cit.version_id,
                  })
                }
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault()
                    onOpenPaneTab('citation', {
                      artId: cit.art_id,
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
                    <RankDot rank={cit.rank} />
                    <span className="font-medium text-[13.5px] text-[var(--text-1)]">
                      {formatText(pick(cit.text_name))} · {cit.article_num}
                    </span>
                    <span className="px-2 py-0.5 rounded-full bg-[var(--sunken)] text-[11.5px] text-[var(--text-2)]">
                      {formatText(pick(cit.version_badge))}
                    </span>
                    {cit.is_circulaire && (
                      <span className="px-2 py-0.5 rounded-full border border-dashed border-[var(--rank-5)] text-[11px] text-[var(--text-2)]">
                        {t('answer.adminInterpretation')}
                      </span>
                    )}
                  </div>

                  <div className="flex items-center gap-2 text-[11.5px] text-[var(--text-3)] shrink-0">
                    <span className="px-1.5 py-0.5 rounded bg-[var(--sunken)] text-[10.5px]">
                      {t('common.sourceTextFr')}
                    </span>
                    <span>{cit.jo_ref}</span>
                    <span className="text-[var(--accent)] font-medium">
                      {t('answer.openBtn')} →
                    </span>
                  </div>
                </div>

                <p className="font-serif-law text-[14.5px] leading-[22px] text-[var(--text-2)] ps-7 line-clamp-1">
                  «&nbsp;{cit.supporting_sentence}&nbsp;»
                </p>
              </div>
            ))}
          </div>
        </section>

        {/* Section (D) Confidence and limits (Sec. 6.3) */}
        <section className="space-y-3">
          <div className="small-caps-label">{t('answer.sectionD')}</div>
          {answer.confidence && (
            <ConfidenceMeter
              level={answer.confidence.level}
              label={answer.confidence.label}
              capped={answer.confidence.capped}
              capReason={answer.confidence.cap_reason}
              signals={answer.confidence.signals}
              limits={answer.confidence.limits}
            />
          )}
        </section>
      </div>

      {/* Quiet action row under the answer: small ghost buttons for Time Machine, Compare versions, Copy, and Proof (Sec. 6.3) */}
      <div className="pt-2 border-t border-[var(--hairline)] flex items-center justify-between flex-wrap gap-2">
        <div className="flex items-center gap-1 flex-wrap">
          <button
            type="button"
            onClick={() => onOpenPaneTab('timemachine', { artId: firstArtId })}
            className="btn-ghost h-8 px-2.5 rounded-[6px] inline-flex items-center gap-1.5 text-[12.5px] cursor-pointer"
          >
            <Icon name="time-machine" size={14} />
            <span>{t('answer.timeMachineBtn')}</span>
          </button>

          <button
            type="button"
            onClick={() => onOpenPaneTab('comparatif', { artId: firstArtId })}
            className="btn-ghost h-8 px-2.5 rounded-[6px] inline-flex items-center gap-1.5 text-[12.5px] cursor-pointer"
          >
            <Icon name="redline" size={14} />
            <span>{t('answer.compareBtn')}</span>
          </button>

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
          {t('answer.receiptChecks')} ·{' '}
          {t('answer.receiptSources', { count: (answer.citations || []).length })} ·{' '}
          {formatText(pick(turn.work_log?.total_duration))}
        </span>
      </div>
    </div>
  )
}
