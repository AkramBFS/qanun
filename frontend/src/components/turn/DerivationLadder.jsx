import { useState } from 'react'
import { Icon } from '../primitives/Icons'
import { EntityChip } from '../primitives/Primitives'
import { useLocale } from '../../i18n'
import { formatRefKeyLabel, parseArticleRef } from '../../api/client'

function formatRefBadge(articleRef) {
  const parsed = parseArticleRef(articleRef)
  if (!parsed) return articleRef || ''
  return `${formatRefKeyLabel(parsed.refKey)} · art. ${parsed.number}`
}

// @feature F5.4  ResultTile - headline calculation readout tile leading section (A)
// @tests   frontend/tests/DerivationLadder.test.jsx
// @demo    npm run dev
export function ResultTile({ resultTile, onOpenCitation }) {
  /**
   * Render the deterministic computation headline tile above the short answer.
   *
   * Example:
   *   <ResultTile resultTile={{ value: '15 days', label: 'Notice', ref: 'loi-90-11#73' }} />
   */
  const { t, pick, formatText } = useLocale()
  if (!resultTile) return null

  const ref = resultTile.ref || resultTile.article_ref || resultTile.art_id || null
  const valueText = formatText(pick(resultTile.value ?? resultTile.output))
  const unitText = resultTile.unit ? formatText(pick(resultTile.unit)) : ''
  const captionText = formatText(pick(resultTile.caption ?? resultTile.detail ?? resultTile.label))

  return (
    <div className="mb-3 p-3.5 rounded-[10px] bg-[var(--sunken)] border border-[var(--hairline)] flex items-center justify-between flex-wrap gap-3">
      <div>
        <div className="small-caps-label mb-1">{t('derivation.resultTitle')}</div>
        <div className="flex items-baseline gap-2">
          <span className="font-serif-law text-[28px] leading-[34px] font-medium text-[var(--text-1)] tabular-nums">
            {valueText}
          </span>
          {unitText && (
            <span className="text-[15px] text-[var(--text-2)]">{unitText}</span>
          )}
        </div>
        <div className="text-[12.5px] text-[var(--text-2)] mt-1 flex items-center gap-2 flex-wrap">
          {captionText && <span>{captionText}</span>}
          {ref && (
            <EntityChip
              variant="article"
              label={formatRefBadge(ref)}
              onClick={() => onOpenCitation && onOpenCitation(ref)}
            />
          )}
        </div>
      </div>
      <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[var(--raised)] border border-[var(--hairline)] text-[11.5px] text-[var(--accent)]">
        <Icon name="actor-code" size={13} />
        <span>{t('derivation.computedByCode')}</span>
      </div>
    </div>
  )
}

// @feature F5.4  DerivationLadder - 4-tier Proof Trace ladder (Facts used -> Rule fired -> Computation -> Final result, Sec. 6.4)
// @tests   frontend/tests/DerivationLadder.test.jsx
// @demo    npm run dev
export function DerivationLadder({
  derivation,
  resultTile,
  horizontal = false,
  onOpenCitation,
}) {
  /**
   * Render deterministic F5.4 derivation steps (backend DerivationStep[] or structured ladder).
   *
   * Example:
   *   <DerivationLadder derivation={answer.derivation} onOpenCitation={openCitation} />
   */
  const { t, pick, formatText } = useLocale()
  const [showUnfired, setShowUnfired] = useState(false)
  if (!derivation) return null

  if (Array.isArray(derivation)) {
    if (derivation.length === 0) return null
    const facts = derivation.filter((s) => s.kind === 'fact')
    const rules = derivation.filter((s) => s.kind === 'rule')
    const computations = derivation.filter((s) => s.kind === 'computation')
    const results = derivation.filter((s) => s.kind === 'result')

    return (
      <div
        className={`relative ${
          horizontal
            ? 'grid grid-cols-1 xl:grid-cols-4 gap-3 items-start'
            : 'space-y-3 ps-3.5 border-s-2 border-[var(--hairline)]'
        }`}
      >
        {facts.length > 0 && (
          <div className="relative rounded-[10px] bg-[var(--raised)] border border-[var(--hairline)] p-3">
            <div className="flex items-center justify-between mb-2">
              <span className="small-caps-label">{t('derivation.tier1')}</span>
              <span className="text-[11px] text-[var(--text-3)]">
                {t('derivation.fromQuestion')}
              </span>
            </div>
            <div className="space-y-1.5">
              {facts.map((step, i) => (
                <div
                  key={i}
                  className="p-2 rounded-[6px] bg-[var(--sunken)] border border-[var(--hairline)] text-[12.5px] space-y-1"
                >
                  <div className="font-medium text-[var(--text-1)]">{step.label}</div>
                  {step.detail && (
                    <div className="text-[var(--text-2)]">{step.detail}</div>
                  )}
                  {step.inputs && Object.keys(step.inputs).length > 0 && (
                    <div className="flex flex-wrap gap-1.5 pt-0.5">
                      {Object.entries(step.inputs).map(([k, v]) => (
                        <span
                          key={k}
                          className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-[var(--raised)] border border-[var(--hairline)] text-[11.5px]"
                        >
                          <span className="text-[var(--text-2)]">{k}:</span>
                          <span className="font-medium tabular-nums">{String(v)}</span>
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        {rules.length > 0 && (
          <div className="relative rounded-[10px] bg-[var(--raised)] border border-[var(--hairline)] p-3 space-y-2">
            <div className="flex items-center justify-between">
              <span className="small-caps-label">{t('derivation.tier2')}</span>
              <Icon name="rule" size={14} className="text-[var(--accent)]" />
            </div>
            <div className="space-y-2">
              {rules.map((step, i) => (
                <div
                  key={i}
                  className="p-2.5 rounded-[8px] border bg-[var(--accent-wash-subtle)] border-[var(--accent-border)] space-y-1.5"
                >
                  <div className="flex items-center justify-between gap-2 flex-wrap">
                    <span className="text-[12.5px] font-medium text-[var(--text-1)]">
                      {step.label}
                    </span>
                    {step.rule_id && (
                      <code className="text-[11px] font-mono-code px-1.5 py-0.5 rounded bg-[var(--raised)] border border-[var(--hairline)] text-[var(--text-2)]">
                        {step.rule_id}
                      </code>
                    )}
                  </div>
                  {step.detail && (
                    <div className="text-[12.5px] text-[var(--text-2)]">{step.detail}</div>
                  )}
                  {step.output && (
                    <div className="text-[12px] font-mono-code text-[var(--accent)]">
                      → {step.output}
                    </div>
                  )}
                  {step.article_ref && (
                    <div className="pt-1 border-t border-[var(--hairline)]">
                      <EntityChip
                        variant="article"
                        label={formatRefBadge(step.article_ref)}
                        onClick={() => onOpenCitation && onOpenCitation(step.article_ref)}
                      />
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        {computations.length > 0 && (
          <div className="relative rounded-t-[10px] bg-[var(--sunken)] border border-[var(--hairline)] p-3 receipt-serrated">
            <div className="flex items-center justify-between mb-2">
              <span className="small-caps-label">{t('derivation.tier3')}</span>
              <span className="inline-flex items-center gap-1 text-[11px] font-mono-code text-[var(--accent)]">
                <Icon name="actor-code" size={11} />
                <span>{t('derivation.computedByCode')}</span>
              </span>
            </div>
            <div className="space-y-1.5 font-mono-code text-[12px] tabular-nums">
              {computations.map((step, idx) => (
                <div key={idx} className="space-y-0.5">
                  <div className="flex items-baseline justify-between gap-2 text-[var(--text-1)]">
                    <span className="font-medium">{step.label}</span>
                    {step.output && (
                      <span className="text-[var(--accent)] font-semibold">{step.output}</span>
                    )}
                  </div>
                  {step.detail && (
                    <div className="text-[11.5px] text-[var(--text-3)] font-sans-ui">
                      {step.detail}
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        {results.length > 0 && (
          <div className="relative rounded-[10px] bg-[var(--raised)] border border-[var(--accent-border)] p-3 space-y-1">
            <div className="small-caps-label">{t('derivation.tier4')}</div>
            {results.map((step, i) => (
              <div key={i} className="space-y-1">
                <div className="font-serif-law text-[22px] leading-[28px] text-[var(--text-1)] tabular-nums">
                  {step.output || step.label}
                </div>
                {step.detail && (
                  <div className="text-[12.5px] text-[var(--text-2)]">{step.detail}</div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    )
  }

  const rules = derivation.rules || []
  const multipleRules = rules.length > 1

  return (
    <div
      className={`relative ${
        horizontal
          ? 'grid grid-cols-1 xl:grid-cols-4 gap-3 items-start'
          : 'space-y-3 ps-3.5 border-s-2 border-[var(--hairline)]'
      }`}
    >
      {/* Tier 1: Facts used */}
      <div className="relative rounded-[10px] bg-[var(--raised)] border border-[var(--hairline)] p-3">
        <div className="flex items-center justify-between mb-2">
          <span className="small-caps-label">{t('derivation.tier1')}</span>
          <span className="text-[11px] text-[var(--text-3)]">
            {t('derivation.fromQuestion')}
          </span>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {(derivation.facts || []).map((f, i) => (
            <span
              key={i}
              className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-[5px] bg-[var(--sunken)] border border-[var(--hairline)] text-[12px] text-[var(--text-1)]"
              title={formatText(pick(f.source))}
            >
              <span className="text-[var(--text-2)]">{formatText(pick(f.label))}:</span>
              <span className="font-medium tabular-nums">{formatText(pick(f.value))}</span>
            </span>
          ))}
        </div>
      </div>

      {/* Tier 2: Rule fired */}
      <div className="relative rounded-[10px] bg-[var(--raised)] border border-[var(--hairline)] p-3 space-y-2">
        <div className="flex items-center justify-between">
          <span className="small-caps-label">
            {multipleRules ? t('derivation.tier2Multi') : t('derivation.tier2Single')}
          </span>
          <Icon name="rule" size={14} className="text-[var(--accent)]" />
        </div>

        <div className={multipleRules ? 'grid grid-cols-1 md:grid-cols-2 gap-2' : 'space-y-2'}>
          {rules.map((r) => (
            <div
              key={r.id}
              className={`p-2.5 rounded-[8px] border ${
                r.winner
                  ? 'bg-[var(--accent-wash-subtle)] border-[var(--accent-border)]'
                  : 'bg-[var(--sunken)] border-[var(--hairline)]'
              } space-y-1.5`}
            >
              {r.branch_label && (
                <div className="text-[11px] font-medium text-[var(--accent)]">
                  {formatText(pick(r.branch_label))}
                </div>
              )}
              <div className="text-[12.5px] leading-relaxed text-[var(--text-1)]">
                <span className="font-medium">{t('derivation.if')} </span>
                {(r.conditions || []).map((cond, idx) => (
                  <span key={idx}>
                    <span className="inline-block px-1.5 py-0.5 mx-0.5 rounded-[4px] bg-[var(--raised)] border border-[var(--hairline)] font-mono-code text-[11px]">
                      {cond}
                    </span>
                    {idx < r.conditions.length - 1 ? ` ${t('derivation.and')} ` : ''}
                  </span>
                ))}
                <span className="font-medium">{t('derivation.then')} </span>
                <span className="inline-block px-1.5 py-0.5 rounded-[4px] bg-[var(--accent-wash)] text-[var(--accent)] font-mono-code text-[11px] font-medium">
                  {r.conclusion}
                </span>
              </div>
              <div className="flex items-center justify-between gap-2 pt-1.5 border-t border-[var(--hairline)] text-[11px] text-[var(--text-3)]">
                <EntityChip
                  variant="article"
                  label={`${r.art_label} (${formatText(pick(r.version_badge))})`}
                  onClick={() => onOpenCitation && onOpenCitation(r.art_ref || r.art_id)}
                />
                <span className="inline-flex items-center gap-1 text-[var(--accent)]">
                  <Icon name="seal-verified" size={11} filled />
                  <span>{r.validated_by}</span>
                </span>
              </div>
            </div>
          ))}
        </div>

        {derivation.unfired_rules && derivation.unfired_rules.length > 0 && (
          <div className="pt-0.5">
            <button
              type="button"
              onClick={() => setShowUnfired((v) => !v)}
              className="text-[11.5px] text-[var(--text-3)] hover:text-[var(--text-1)] inline-flex items-center gap-1 cursor-pointer"
            >
              <Icon
                name="chevron-right"
                size={11}
                className={`transition-transform ${showUnfired ? 'rotate-90' : ''}`}
              />
              <span>
                {t('derivation.unfiredRules', { count: derivation.unfired_rules.length })}
              </span>
            </button>
            {showUnfired && (
              <div className="mt-1 space-y-1 ps-3 border-s border-[var(--hairline)] text-[11.5px] text-[var(--text-3)]">
                {derivation.unfired_rules.map((u, i) => (
                  <div key={i}>
                    <span className="font-mono-code">{u.id}</span> —{' '}
                    {formatText(pick(u.reason))}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Tier 3: Computation */}
      <div className="relative rounded-t-[10px] bg-[var(--sunken)] border border-[var(--hairline)] p-3 receipt-serrated mb-2">
        <div className="flex items-center justify-between mb-2">
          <span className="small-caps-label">{t('derivation.tier3')}</span>
          <span className="inline-flex items-center gap-1 text-[11px] font-mono-code text-[var(--accent)]">
            <Icon name="actor-code" size={11} />
            <span>{t('derivation.computedByCode')}</span>
          </span>
        </div>
        <div className="space-y-1 font-mono-code text-[12px] tabular-nums">
          {(derivation.calculator_tape || []).map((line, idx) => (
            <div
              key={idx}
              className={`flex items-baseline justify-between gap-2 ${
                line.bold
                  ? 'pt-1.5 border-t border-[var(--hairline)] font-semibold text-[var(--accent)]'
                  : 'text-[var(--text-2)]'
              }`}
            >
              <span className="truncate">{formatText(pick(line.step))}</span>
              <span className="flex-1 border-b border-dotted border-[var(--hairline)] mx-1" />
              <span className="text-[var(--text-3)] text-[11px]">{line.op}</span>
              <span className="ms-2 text-[var(--text-1)]">
                {formatText(pick(line.val))}
              </span>
            </div>
          ))}
        </div>
      </div>

      {/* Tier 4: Final result */}
      {resultTile && (
        <div className="relative rounded-[10px] bg-[var(--raised)] border border-[var(--accent-border)] p-3">
          <div className="small-caps-label mb-1">{t('derivation.tier4')}</div>
          <div className="flex items-baseline gap-2">
            <span className="font-serif-law text-[26px] leading-[32px] text-[var(--text-1)] tabular-nums">
              {formatText(pick(resultTile.value))}
            </span>
            <span className="text-[13.5px] text-[var(--text-2)]">
              {formatText(pick(resultTile.unit))}
            </span>
          </div>
          <div className="text-[12px] text-[var(--text-3)] mt-1">
            {formatText(pick(resultTile.caption))}
          </div>
        </div>
      )}
    </div>
  )
}
