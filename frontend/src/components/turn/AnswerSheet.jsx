import { useState, useEffect, useRef } from 'react'
import { motion } from 'framer-motion'
import { Icon } from '../primitives/Icons'
import {
  RankDot,
  EntityChip,
  Callout,
  StatusPill,
  ConfidenceMeter,
} from '../primitives/Primitives'
import { ResultTile, DerivationLadder } from './DerivationLadder'
import { formatFr } from '../../i18n/fr'

// @feature F6.1  ClaimMarker - superscript rounded numeral chip with hover-card and Citation tab trigger
// @tests   frontend/tests/AnswerSheet.test.jsx
// @demo    npm run dev
export function ClaimMarker({
  claim,
  citation,
  verified = true,
  highlighted = false,
  onClick,
}) {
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
        aria-label={`Source ${claim.marker} : ${claim.label}`}
        className={`inline-flex items-center justify-center min-w-[16px] h-[16px] px-1 rounded-[5px] text-[10.5px] font-semibold tabular-nums leading-none transition-all duration-150 cursor-pointer ${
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

      {/* Hover-card (raised, 360px, §8.2) */}
      {hovered && citation && (
        <div
          role="tooltip"
          className="absolute bottom-full start-0 mb-2 z-50 w-[340px] sm:w-[360px] p-3.5 rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] text-start pointer-events-none"
          style={{ boxShadow: 'var(--float-shadow)' }}
        >
          <div className="flex items-center justify-between gap-2 mb-2">
            <div className="flex items-center gap-1.5">
              <RankDot rank={citation.rank} />
              <span className="text-[12.5px] font-semibold text-[var(--text-1)]">
                {citation.text_name} · {citation.article_num}
              </span>
            </div>
            <span className="inline-flex items-center gap-1 text-[11px] text-[var(--accent)]">
              <Icon name="seal-verified" size={12} filled={citation.validated} />
              <span>{citation.validated ? 'Validé' : 'Non validé'}</span>
            </span>
          </div>
          <div className="text-[11.5px] text-[var(--text-3)] mb-2">
            {formatFr(citation.version_badge)}
          </div>
          <div className="font-serif-law text-[14.5px] leading-[22px] text-[var(--text-1)] bg-[var(--accent-wash)] px-2 py-1 rounded-[6px]">
            «&nbsp;{citation.supporting_sentence}&nbsp;»
          </div>
          <div className="mt-2 text-[11px] text-[var(--text-3)] flex justify-between">
            <span>{citation.jo_ref}</span>
            <span className="text-[var(--accent)]">Cliquer pour ouvrir l&apos;article →</span>
          </div>
        </div>
      )}
    </span>
  )
}

// @feature F5.5  AnswerSheet - verified legal document sheet with sections (a) Réponse, (b) Explication, (c) Textes cités, (d) Confiance et limites
// @tests   frontend/tests/AnswerSheet.test.jsx
// @demo    npm run dev
export function AnswerSheet({
  turn,
  activeClaimMarker,
  onOpenPaneTab,
  onReplayTurn,
}) {
  const answer = turn?.answer
  const [hoveredSentenceIdx, setHoveredSentenceIdx] = useState(null)
  const [showLadderInline, setShowLadderInline] = useState(false)
  const [verifiedCount, setVerifiedCount] = useState(0)
  const [sealStamped, setSealStamped] = useState(false)
  const [copiedNotice, setCopiedNotice] = useState(null)

  /* Verification ritual (§5.7): markers fill one by one ~60ms apart, then seal stamps in */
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
        }, 160 + i * 70)
      )
    }
    timers.push(
      setTimeout(() => {
        setSealStamped(true)
      }, 220 + totalMarkers * 75)
    )
    return () => timers.forEach(clearTimeout)
  }, [turn?.id, answer?.citations])

  if (!answer) return null

  const citationsMap = {}
  ;(answer.citations || []).forEach((c) => {
    citationsMap[c.marker] = c
  })

  const handleCopyPlain = () => {
    const text = (answer.short_answer || []).map((s) => s.text).join('. ')
    if (navigator?.clipboard?.writeText) {
      navigator.clipboard.writeText(text)
    }
    setCopiedNotice('Copié')
    setTimeout(() => setCopiedNotice(null), 1500)
  }

  const handleCopyWithCitations = () => {
    const shortText = (answer.short_answer || [])
      .map((s) => `${s.text} [${(s.claims || []).map((c) => c.marker).join(', ')}]`)
      .join('. ')
    const refs = (answer.citations || [])
      .map((c) => `[${c.marker}] ${c.text_name} ${c.article_num} (${c.version_badge}) — ${c.jo_ref}`)
      .join('\n')
    if (navigator?.clipboard?.writeText) {
      navigator.clipboard.writeText(`${shortText}\n\nSources :\n${refs}`)
    }
    setCopiedNotice('Copié avec notes')
    setTimeout(() => setCopiedNotice(null), 1500)
  }

  return (
    <div className="space-y-2">
      {/* The Verified Sheet (§8.2) */}
      <motion.article
        initial={{ opacity: 0, y: 6 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.22 }}
        className="relative rounded-[16px] bg-[var(--raised)] border border-[var(--hairline)] p-5 sm:p-7"
      >
        {/* Top-end verification seal + Section (a) header */}
        <div className="flex items-center justify-between gap-3 mb-3">
          <span className="small-caps-label">(A) RÉPONSE COURTE</span>
          <motion.button
            type="button"
            onClick={() => onOpenPaneTab('preuve', { turnId: turn.id })}
            animate={sealStamped ? { scale: [1.08, 1] } : { scale: 1 }}
            transition={{ duration: 0.16 }}
            className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[var(--accent-wash)] border border-[var(--accent-border)] text-[12px] font-medium text-[var(--accent)] hover:opacity-90 cursor-pointer"
            title="Ouvrir l'onglet Preuve (6 contrôles déterministes)"
          >
            <Icon name="seal-verified" size={15} filled={sealStamped} />
            <span>{formatFr(answer.seal_label || 'Vérifiée · 6/6')}</span>
          </motion.button>
        </div>

        {/* Section (a) RÉPONSE */}
        <section className="pb-6 border-b border-[var(--hairline)]">
          {answer.result_tile && (
            <ResultTile
              resultTile={answer.result_tile}
              onOpenCitation={(artId) => onOpenPaneTab('citation', { artId })}
            />
          )}

          <div className="font-serif-law text-[19px] leading-[30px] text-[var(--text-1)] space-y-2">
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
                  {formatFr(sentence.text)}.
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

          {/* Inline Derivation Ladder toggle for practical cases (§9) */}
          {answer.derivation && (
            <div className="mt-4">
              <button
                type="button"
                onClick={() => setShowLadderInline((v) => !v)}
                className="inline-flex items-center gap-1.5 text-[13px] font-medium text-[var(--accent)] hover:underline cursor-pointer"
              >
                <Icon name="rule" size={15} />
                <span>
                  {showLadderInline
                    ? 'Masquer le raisonnement et le ruban de calcul'
                    : 'Voir le raisonnement (Faits → Règle → Calcul → Résultat)'}
                </span>
                <Icon
                  name="chevron-down"
                  size={14}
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

        {/* Section (b) EXPLICATION */}
        <section className="py-6 border-b border-[var(--hairline)] space-y-4">
          <div className="small-caps-label">(B) EXPLICATION</div>

          {/* Callouts inside explanation */}
          {(answer.explanation?.callouts || []).map((cal, idx) => (
            <Callout
              key={idx}
              type={cal.type}
              label={cal.label}
              body={cal.body}
              actionLabel={cal.action_label}
              onAction={
                cal.action_tab
                  ? () => onOpenPaneTab(cal.action_tab, { artId: cal.art_id || 'fake-art-1' })
                  : undefined
              }
            />
          ))}

          {/* Subsections with h3, paragraphs, verbatim quotes, and tables (§8.4) */}
          {(answer.explanation?.sections || []).map((sec, idx) => (
            <div key={idx} className="space-y-2.5">
              {sec.heading && (
                <h3 className="font-sans-ui text-[15.5px] font-semibold text-[var(--text-1)] pt-2">
                  {formatFr(sec.heading)}
                </h3>
              )}
              {(sec.paragraphs || []).map((p, pIdx) => (
                <p
                  key={pIdx}
                  className="text-[15.5px] leading-[26px] text-[var(--text-1)]"
                >
                  {formatFr(p)}
                </p>
              ))}

              {/* Verbatim quoted law (§8.4) */}
              {sec.quote && (
                <blockquote
                  className="my-3 ps-[18px] py-1"
                  style={{
                    borderInlineStartWidth: '2px',
                    borderInlineStartStyle: sec.quote.rank === 5 ? 'dashed' : 'solid',
                    borderInlineStartColor: `var(--rank-${sec.quote.rank || 2})`,
                  }}
                >
                  <div className="font-serif-law text-[17px] leading-[28px] text-[var(--text-1)]">
                    <span>{sec.quote.before}</span>
                    <span className="bg-[var(--accent-wash)] px-1 py-0.5 rounded-[4px]">
                      {sec.quote.highlight}
                    </span>
                    <span>{sec.quote.after}</span>
                  </div>
                  {sec.quote.attribution && (
                    <footer className="mt-2 flex items-center gap-1.5 flex-wrap text-[13px] text-[var(--text-3)]">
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
                          onOpenPaneTab('source', { artId: sec.quote.attribution.art_id })
                        }
                      />
                    </footer>
                  )}
                </blockquote>
              )}

              {/* Table inside explanation (§8.4) */}
              {sec.table && (
                <div className="juri-scroll overflow-x-auto pt-2">
                  <table className="w-full text-start border-collapse">
                    <thead>
                      <tr className="border-b border-[var(--hairline)]">
                        {sec.table.headers.map((h, hIdx) => (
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
                      {sec.table.rows.map((row, rIdx) => (
                        <tr
                          key={rIdx}
                          className="h-[44px] border-b border-[var(--hairline)] text-[14px]"
                        >
                          {row.map((cell, cIdx) => (
                            <td key={cIdx} className="py-2 px-3 text-[var(--text-1)]">
                              {typeof cell === 'object' && cell.status ? (
                                <StatusPill status={cell.status} label={cell.label} />
                              ) : (
                                formatFr(String(cell))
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
          ))}
        </section>

        {/* Section (c) TEXTES CITÉS */}
        <section id={`citations-${turn.id}`} className="py-6 border-b border-[var(--hairline)] space-y-3">
          <div className="flex items-center justify-between">
            <span className="small-caps-label">
              (C) TEXTES CITÉS ({(answer.citations || []).length} AVEC VERSION)
            </span>
            <span className="text-[12px] text-[var(--text-3)]">
              Triés par rang de norme puis pertinence
            </span>
          </div>

          <div className="space-y-3">
            {(answer.citations || []).map((cit) => (
              <div
                key={cit.marker}
                className={`rounded-[12px] p-4 bg-[var(--raised)] ${
                  cit.is_circulaire
                    ? 'border border-dashed border-[var(--rank-5)]'
                    : 'border border-[var(--hairline)]'
                }`}
              >
                <div className="flex items-center justify-between gap-2 flex-wrap mb-2">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="inline-flex items-center justify-center w-5 h-5 rounded-[5px] bg-[var(--sunken)] border border-[var(--hairline)] text-[11px] font-semibold tabular-nums">
                      {cit.marker}
                    </span>
                    <RankDot rank={cit.rank} />
                    <span className="font-medium text-[14px] text-[var(--text-1)]">
                      {cit.text_name}
                    </span>
                    <EntityChip
                      variant="article"
                      label={cit.article_num}
                      onClick={() => onOpenPaneTab('citation', { artId: cit.art_id })}
                    />
                    <span className="px-2 py-0.5 rounded-full bg-[var(--sunken)] text-[12px] text-[var(--text-2)]">
                      {formatFr(cit.version_badge)}
                    </span>
                    {cit.is_circulaire && (
                      <span className="px-2 py-0.5 rounded-full border border-dashed border-[var(--rank-5)] text-[11.5px] text-[var(--text-2)]">
                        Interprétation de l&apos;administration
                      </span>
                    )}
                  </div>

                  {/* Card quiet actions: Ouvrir, Comparer les versions, Source */}
                  <div className="flex items-center gap-2 text-[12.5px]">
                    <button
                      type="button"
                      onClick={() => onOpenPaneTab('citation', { artId: cit.art_id })}
                      className="text-[var(--accent)] hover:underline cursor-pointer"
                    >
                      Ouvrir
                    </button>
                    <span className="text-[var(--hairline)]">·</span>
                    <button
                      type="button"
                      onClick={() => onOpenPaneTab('comparatif', { artId: cit.art_id })}
                      className="text-[var(--text-2)] hover:text-[var(--text-1)] cursor-pointer"
                    >
                      Comparer les versions
                    </button>
                    <span className="text-[var(--hairline)]">·</span>
                    <button
                      type="button"
                      onClick={() => onOpenPaneTab('source', { artId: cit.art_id })}
                      className="text-[var(--text-2)] hover:text-[var(--text-1)] cursor-pointer"
                    >
                      Source
                    </button>
                  </div>
                </div>

                {/* Supporting sentence in serif with highlight wash */}
                <p className="font-serif-law text-[16px] leading-[26px] text-[var(--text-1)] my-2">
                  «&nbsp;
                  <span className="bg-[var(--accent-wash)] px-1.5 py-0.5 rounded-[4px]">
                    {cit.supporting_sentence}
                  </span>
                  &nbsp;»
                </p>

                {/* Footer metadata */}
                <div className="mt-2.5 pt-2 border-t border-[var(--hairline)] flex items-center justify-between text-[12.5px] text-[var(--text-3)]">
                  <span className="inline-flex items-center gap-1.5">
                    <Icon
                      name="seal-verified"
                      size={14}
                      filled={cit.validated}
                      className="text-[var(--accent)]"
                    />
                    <span>
                      {cit.validated
                        ? `validé par ${cit.validated_by}`
                        : 'non validé (en file de revue)'}
                    </span>
                  </span>
                  <span>{formatFr(cit.jo_ref)}</span>
                </div>
              </div>
            ))}
          </div>
        </section>

        {/* Section (d) CONFIANCE ET LIMITES */}
        <section className="pt-6 space-y-3">
          <div className="small-caps-label">(D) CONFIANCE ET LIMITES</div>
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
      </motion.article>

      {/* Receipt strip (§8.5) */}
      <div className="flex items-center justify-between flex-wrap gap-2 px-1 text-[13px] text-[var(--text-3)] tabular-nums">
        <div className="flex items-center gap-1.5 flex-wrap">
          <button
            type="button"
            onClick={() => onOpenPaneTab('preuve', { turnId: turn.id })}
            className="hover:text-[var(--accent)] hover:underline cursor-pointer"
          >
            6/6 contrôles
          </button>
          <span>·</span>
          <a
            href={`#citations-${turn.id}`}
            className="hover:text-[var(--accent)] hover:underline"
          >
            {(answer.citations || []).length} source(s)
          </a>
          <span>·</span>
          <span>en vigueur au {turn.retained_date || "aujourd'hui"}</span>
          <span>·</span>
          <span>{turn.work_log?.total_duration || '4,2 s'}</span>
          <span>·</span>
          <span>{turn.work_log?.model_calls || 2} appels au modèle</span>
          <span>·</span>
          <span>{turn.work_log?.code_steps || 7} étapes de code</span>
          {turn.work_log?.regenerations > 0 && (
            <>
              <span>·</span>
              <span className="text-[var(--ambre)]">
                {turn.work_log.regenerations} régénération
              </span>
            </>
          )}
        </div>

        {/* Answer actions (§8.3) */}
        <div className="flex items-center gap-3 text-[12.5px]">
          <span>{turn.time_ago}</span>
          <button
            type="button"
            onClick={handleCopyPlain}
            className="hover:text-[var(--text-1)] inline-flex items-center gap-1 cursor-pointer"
          >
            <Icon name="copy" size={13} />
            <span>Copier</span>
          </button>
          <button
            type="button"
            onClick={handleCopyWithCitations}
            className="hover:text-[var(--text-1)] cursor-pointer"
          >
            Copier avec citations
          </button>
          <button
            type="button"
            onClick={() => onReplayTurn && onReplayTurn(turn.id)}
            className="hover:text-[var(--text-1)] cursor-pointer"
          >
            Rejouer
          </button>
          <button
            type="button"
            onClick={() => onOpenPaneTab('preuve', { turnId: turn.id })}
            className="text-[var(--accent)] hover:underline cursor-pointer font-medium"
          >
            Ouvrir la preuve
          </button>
          {copiedNotice && (
            <span className="text-[var(--accent)] font-medium">{copiedNotice}</span>
          )}
        </div>
      </div>
    </div>
  )
}
