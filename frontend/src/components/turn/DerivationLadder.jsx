import { useState } from 'react'
import { Icon } from '../primitives/Icons'
import { EntityChip } from '../primitives/Primitives'
import { formatFr } from '../../i18n/fr'

// @feature F5.4  ResultTile - headline calculation readout tile leading section (a)
// @tests   frontend/tests/DerivationLadder.test.jsx
// @demo    npm run dev
export function ResultTile({ resultTile, onOpenCitation }) {
  if (!resultTile) return null
  return (
    <div className="mb-4 p-4 rounded-[12px] bg-[var(--sunken)] border border-[var(--hairline)] flex items-center justify-between flex-wrap gap-3">
      <div>
        <div className="small-caps-label mb-1">RÉSULTAT</div>
        <div className="flex items-baseline gap-2">
          <span className="font-serif-law text-[34px] leading-[38px] font-medium text-[var(--text-1)] tabular-nums">
            {resultTile.value}
          </span>
          <span className="text-[15.5px] text-[var(--text-2)]">{resultTile.unit}</span>
        </div>
        <div className="text-[13px] text-[var(--text-2)] mt-1 flex items-center gap-2 flex-wrap">
          <span>{formatFr(resultTile.caption)}</span>
          {resultTile.art_id && (
            <EntityChip
              variant="article"
              label="Loi ‹n› · art. ‹n›"
              onClick={() => onOpenCitation && onOpenCitation(resultTile.art_id)}
            />
          )}
        </div>
      </div>
      <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[var(--raised)] border border-[var(--hairline)] text-[12px] text-[var(--accent)]">
        <Icon name="actor-code" size={14} />
        <span>Calculé par du code</span>
      </div>
    </div>
  )
}

// @feature F5.4  DerivationLadder - 4-tier Proof Trace ladder (Faits -> Règle -> Calcul -> Résultat)
// @tests   frontend/tests/DerivationLadder.test.jsx
// @demo    npm run dev
export function DerivationLadder({
  derivation,
  resultTile,
  horizontal = false,
  onOpenCitation,
}) {
  const [showUnfired, setShowUnfired] = useState(false)
  if (!derivation) return null

  const rules = derivation.rules || []
  const multipleRules = rules.length > 1

  return (
    <div
      className={`relative ${
        horizontal
          ? 'grid grid-cols-1 xl:grid-cols-4 gap-4 items-start'
          : 'space-y-4 ps-4 border-s-2 border-[var(--hairline)]'
      }`}
    >
      {/* Tier 1: Faits */}
      <div className="relative rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-3.5">
        <div className="flex items-center justify-between mb-2">
          <span className="small-caps-label">1 · FAITS EXTRAITS</span>
          <span className="text-[11.5px] text-[var(--text-3)]">issus de votre question</span>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {(derivation.facts || []).map((f, i) => (
            <span
              key={i}
              className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-[6px] bg-[var(--sunken)] border border-[var(--hairline)] text-[12.5px] text-[var(--text-1)]"
              title={f.source}
            >
              <span className="text-[var(--text-2)]">{formatFr(f.label)}&nbsp;:</span>
              <span className="font-medium tabular-nums">{f.value}</span>
            </span>
          ))}
        </div>
      </div>

      {/* Tier 2: Règle appliquée (splits into side-by-side branches when 2 rules fire, §9) */}
      <div className="relative rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-3.5 space-y-2.5">
        <div className="flex items-center justify-between">
          <span className="small-caps-label">
            2 · {multipleRules ? 'RÈGLES APPLIQUÉES (2 BRANCHES)' : 'RÈGLE APPLIQUÉE'}
          </span>
          <Icon name="rule" size={15} className="text-[var(--accent)]" />
        </div>

        <div className={multipleRules ? 'grid grid-cols-1 md:grid-cols-2 gap-2.5' : 'space-y-2'}>
          {rules.map((r) => (
            <div
              key={r.id}
              className={`p-3 rounded-[10px] border ${
                r.winner
                  ? 'bg-[var(--accent-wash-subtle)] border-[var(--accent-border)]'
                  : 'bg-[var(--sunken)] border-[var(--hairline)]'
              } space-y-2`}
            >
              {r.branch_label && (
                <div className="text-[11.5px] font-medium text-[var(--accent)]">
                  {formatFr(r.branch_label)}
                </div>
              )}
              <div className="text-[13px] leading-relaxed text-[var(--text-1)]">
                <span className="font-medium">Si </span>
                {(r.conditions || []).map((cond, idx) => (
                  <span key={idx}>
                    <span className="inline-block px-1.5 py-0.5 mx-0.5 rounded-[4px] bg-[var(--raised)] border border-[var(--hairline)] font-mono-code text-[11.5px]">
                      {cond}
                    </span>
                    {idx < r.conditions.length - 1 ? ' et ' : ''}
                  </span>
                ))}
                <span className="font-medium">, alors </span>
                <span className="inline-block px-1.5 py-0.5 rounded-[4px] bg-[var(--accent-wash)] text-[var(--accent)] font-mono-code text-[11.5px] font-medium">
                  {r.conclusion}
                </span>
              </div>
              <div className="flex items-center justify-between gap-2 pt-1.5 border-t border-[var(--hairline)] text-[11.5px] text-[var(--text-3)]">
                <EntityChip
                  variant="article"
                  label={`${r.art_label} (${r.version_badge})`}
                  onClick={() => onOpenCitation && onOpenCitation('fake-art-1')}
                />
                <span className="inline-flex items-center gap-1 text-[var(--accent)]">
                  <Icon name="seal-verified" size={12} filled />
                  <span>validé par {r.validated_by}</span>
                </span>
              </div>
            </div>
          ))}
        </div>

        {derivation.unfired_rules && derivation.unfired_rules.length > 0 && (
          <div className="pt-1">
            <button
              type="button"
              onClick={() => setShowUnfired((v) => !v)}
              className="text-[12px] text-[var(--text-3)] hover:text-[var(--text-1)] inline-flex items-center gap-1 cursor-pointer"
            >
              <Icon
                name="chevron-right"
                size={12}
                className={`transition-transform ${showUnfired ? 'rotate-90' : ''}`}
              />
              <span>Règles examinées, non applicables ({derivation.unfired_rules.length})</span>
            </button>
            {showUnfired && (
              <div className="mt-1.5 space-y-1 ps-3 border-s border-[var(--hairline)] text-[12px] text-[var(--text-3)]">
                {derivation.unfired_rules.map((u, i) => (
                  <div key={i}>
                    <span className="font-mono-code">{u.id}</span> — {formatFr(u.reason)}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Tier 3: Calcul (Calculator tape receipt paper with torn bottom edge, §9) */}
      <div className="relative rounded-t-[12px] bg-[var(--sunken)] border border-[var(--hairline)] p-3.5 receipt-serrated mb-2">
        <div className="flex items-center justify-between mb-2">
          <span className="small-caps-label">3 · RUBAN DE CALCUL</span>
          <span className="inline-flex items-center gap-1 text-[11.5px] font-mono-code text-[var(--accent)]">
            <Icon name="actor-code" size={12} />
            <span>Calculé par du code</span>
          </span>
        </div>
        <div className="space-y-1.5 font-mono-code text-[12.5px] tabular-nums">
          {(derivation.calculator_tape || []).map((line, idx) => (
            <div
              key={idx}
              className={`flex items-baseline justify-between gap-2 ${
                line.bold
                  ? 'pt-1.5 border-t border-[var(--hairline)] font-semibold text-[var(--accent)]'
                  : 'text-[var(--text-2)]'
              }`}
            >
              <span className="truncate">{formatFr(line.step)}</span>
              <span className="flex-1 border-b border-dotted border-[var(--hairline)] mx-1" />
              <span className="text-[var(--text-3)] text-[11.5px]">{line.op}</span>
              <span className="ms-2 text-[var(--text-1)]">{line.val}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Tier 4: Résultat */}
      {resultTile && (
        <div className="relative rounded-[12px] bg-[var(--raised)] border border-[var(--accent-border)] p-3.5">
          <div className="small-caps-label mb-1">4 · RÉSULTAT RETENU</div>
          <div className="flex items-baseline gap-2">
            <span className="font-serif-law text-[28px] leading-[34px] text-[var(--text-1)] tabular-nums">
              {resultTile.value}
            </span>
            <span className="text-[14px] text-[var(--text-2)]">{resultTile.unit}</span>
          </div>
          <div className="text-[12px] text-[var(--text-3)] mt-1">
            {formatFr(resultTile.caption)}
          </div>
        </div>
      )}
    </div>
  )
}
