import { Icon } from '../primitives/Icons'
import { RankDot, EntityChip, StatusPill } from '../primitives/Primitives'
import { formatFr } from '../../i18n/fr'

// @feature F6.5  WorkLog - collapsible "A travaillé..." log with Level 1 groups, Level 2 stages, and Level 3 Under the hood detail
// @tests   frontend/tests/WorkLog.test.jsx
// @demo    npm run dev
export function WorkLog({
  workLog,
  isRunning = false,
  underTheHood = false,
  soutenanceMode = false,
  expanded,
  onToggleExpand,
  selectedStageId,
  onSelectStage,
  onOpenUnderHoodTab,
}) {
  if (!workLog) return null

  const allStages = (workLog.groups || []).flatMap((g) => g.stages || [])
  const totalMs = allStages.reduce((acc, s) => acc + (s.duration_ms || 100), 0) || 1000
  const showCodeTags = underTheHood || soutenanceMode

  const copyWhereCommand = (e, codeTag) => {
    e.stopPropagation()
    const featId = (codeTag || '').split('·')[0].trim()
    const cmd = `make where F=${featId}`
    if (navigator?.clipboard?.writeText) {
      navigator.clipboard.writeText(cmd)
    }
  }

  return (
    <div
      className="mb-3"
      role="region"
      aria-live="polite"
      aria-label="Journal de travail de l'agent"
    >
      {/* Collapsed / Header line (§8.1) */}
      <button
        type="button"
        onClick={onToggleExpand}
        className="inline-flex items-center gap-2 py-1 px-1.5 -ms-1.5 rounded-[8px] text-[14px] text-[var(--text-2)] hover:text-[var(--text-1)] hover:bg-[var(--hover-wash)] transition-colors cursor-pointer"
      >
        <Icon
          name="chevron-right"
          size={14}
          className={`transition-transform duration-180 ${expanded ? 'rotate-90' : ''}`}
        />
        {isRunning ? (
          <span className="inline-flex items-center gap-2 font-medium text-[var(--text-1)]">
            <Icon name="section" size={16} animated />
            <span>Travaille…</span>
            <span className="text-[var(--text-3)] font-normal">
              · Recherche et vérification des articles en vigueur…
            </span>
          </span>
        ) : (
          <span className="inline-flex items-center gap-1.5 flex-wrap">
            <span className="font-medium text-[var(--text-2)] tabular-nums">
              {formatFr(`A travaillé ${workLog.total_duration}`)}
            </span>
            {workLog.regenerations > 0 && (
              <span className="text-[var(--ambre)] font-medium">
                · {workLog.regenerations} régénération
              </span>
            )}
            {workLog.summary_dots && (
              <span className="text-[var(--text-3)] text-[13px]">
                · {formatFr(workLog.summary_dots)}
              </span>
            )}
          </span>
        )}
      </button>

      {/* Expanded Level 1 & Level 2 */}
      {expanded && (
        <div className="mt-2 ps-3 border-s border-[var(--hairline)] space-y-3">
          {/* Under the hood latency strip (§8.6) */}
          {underTheHood && allStages.length > 0 && (
            <div className="space-y-1">
              <div className="flex items-center justify-between text-[11px] text-[var(--text-3)]">
                <span className="small-caps-label">RÉPARTITION DES LATENCES (Q0 → Q8)</span>
                <span className="tabular-nums font-mono-code">
                  {workLog.model_calls} appel(s) Modèle · {workLog.code_steps} étapes Code
                </span>
              </div>
              <div className="h-2 w-full rounded-full overflow-hidden bg-[var(--sunken)] flex gap-0.5 p-0.5 border border-[var(--hairline)]">
                {allStages.map((s) => {
                  const widthPct = Math.max(4, Math.round(((s.duration_ms || 80) / totalMs) * 100))
                  const isModel = s.actor === 'model'
                  return (
                    <div
                      key={s.id}
                      style={{
                        width: `${widthPct}%`,
                        backgroundColor: isModel ? 'var(--ambre)' : 'var(--accent)',
                      }}
                      className="h-full rounded-full transition-all"
                      title={`${s.id} (${isModel ? 'Modèle' : 'Code'}) : ${s.duration}`}
                    />
                  )
                })}
              </div>
            </div>
          )}

          {/* Retry / Regeneration honest state notice (§8.1) */}
          {workLog.retry_notice && (
            <div className="rounded-[10px] bg-[var(--ambre-wash)] border border-[var(--ambre-border)] px-3 py-2 text-[13px]">
              <div className="flex items-center gap-2 font-medium text-[var(--ambre)]">
                <Icon name="warning" size={15} />
                <span>{formatFr(workLog.retry_notice)}</span>
              </div>
              {workLog.failed_checks_on_first_try && (
                <ul className="mt-1 ps-5 space-y-0.5 text-[12.5px] text-[var(--rouille)]">
                  {workLog.failed_checks_on_first_try.map((fc, idx) => (
                    <li key={idx}>✕ {formatFr(fc)}</li>
                  ))}
                </ul>
              )}
            </div>
          )}

          {/* Four nested action groups: Comprendre / Rechercher / Raisonner / Vérifier */}
          {(workLog.groups || []).map((group) => (
            <div key={group.id} className="space-y-1.5">
              <div className="flex items-baseline gap-2 text-[13.5px]">
                <span className="font-medium text-[var(--text-1)]">{group.title}</span>
                <span className="text-[13px] text-[var(--text-3)]">
                  — {formatFr(group.summary)}
                </span>
              </div>

              {/* Level 2 stage rows */}
              <div className="ps-3 border-s border-[var(--hairline)] space-y-1">
                {(group.stages || []).map((stage) => {
                  const isSelected = selectedStageId === stage.id
                  const isModel = stage.actor === 'model'
                  return (
                    <div key={stage.id} className="space-y-1.5">
                      <div
                        role="button"
                        tabIndex={0}
                        onClick={() => onSelectStage(isSelected ? null : stage.id)}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter' || e.key === ' ') {
                            e.preventDefault()
                            onSelectStage(isSelected ? null : stage.id)
                          }
                        }}
                        className={`relative flex items-center justify-between gap-2 px-2 py-1 rounded-[8px] text-[13px] transition-colors cursor-pointer ${
                          isSelected
                            ? 'bg-[var(--sunken)] text-[var(--text-1)]'
                            : 'text-[var(--text-2)] hover:bg-[var(--hover-wash)] hover:text-[var(--text-1)]'
                        }`}
                      >
                        <div className="flex items-center gap-2 min-w-0 flex-wrap">
                          {/* Node dot on hairline */}
                          <span className="w-1.5 h-1.5 rounded-full bg-[var(--text-3)] shrink-0" />
                          {/* Modèle vs Code marker (§1, §5.5, §8.1) */}
                          <span
                            className={`inline-flex items-center gap-1 px-1.5 py-0.5 rounded-[5px] text-[11px] font-medium border ${
                              isModel
                                ? 'bg-[var(--ambre-wash)] text-[var(--ambre)] border-[var(--ambre-border)]'
                                : 'bg-[var(--sunken)] text-[var(--accent)] border-[var(--hairline)]'
                            }`}
                            title={
                              isModel
                                ? 'Étape réalisée par le modèle (Gemini via LLMGateway)'
                                : 'Étape réalisée par du code déterministe'
                            }
                          >
                            <Icon name={isModel ? 'actor-model' : 'actor-code'} size={12} />
                            <span>{isModel ? 'Modèle' : 'Code'}</span>
                          </span>

                          <span className="truncate">{formatFr(stage.text)}</span>

                          {/* Code tag chip in mono when Under the hood or Soutenance is on (§8.6, §17) */}
                          {showCodeTags && stage.code_tag && (
                            <button
                              type="button"
                              onClick={(e) => copyWhereCommand(e, stage.code_tag)}
                              className="font-mono-code text-[11.5px] px-1.5 py-0.5 rounded-[5px] bg-[var(--raised)] border border-[var(--hairline)] text-[var(--text-2)] hover:text-[var(--accent)] hover:border-[var(--accent-border)] cursor-pointer"
                              title={`Cliquer pour copier : make where F=${stage.code_tag.split('·')[0].trim()}`}
                            >
                              {stage.code_tag}
                            </button>
                          )}
                        </div>

                        <div className="flex items-center gap-2.5 shrink-0 text-[12px]">
                          {stage.micro_result && (
                            <span className="text-[var(--text-2)]">{stage.micro_result}</span>
                          )}
                          <span className="text-[var(--text-3)] tabular-nums font-mono-code">
                            {stage.duration}
                          </span>
                        </div>
                      </div>

                      {/* Level 3 inline detail (§8.1 & §8.6) */}
                      {isSelected && (
                        <StageDetailInline
                          stage={stage}
                          underTheHood={underTheHood}
                          onOpenUnderHoodTab={onOpenUnderHoodTab}
                        />
                      )}
                    </div>
                  )
                })}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

// @feature F6.5  StageDetailInline - renders Level 3 human summary or rich Under the hood inspection
// @tests   frontend/tests/WorkLog.test.jsx
// @demo    npm run dev
export function StageDetailInline({ stage, underTheHood, onOpenUnderHoodTab }) {
  if (!stage) return null

  return (
    <div className="ms-4 p-3 rounded-[10px] bg-[var(--sunken)] border border-[var(--hairline)] text-[13px] space-y-2.5">
      <div className="flex items-center justify-between gap-2">
        <span className="text-[var(--text-1)]">{formatFr(stage.detail_summary)}</span>
        {onOpenUnderHoodTab && (
          <button
            type="button"
            onClick={() => onOpenUnderHoodTab(stage.id)}
            className="text-[12px] font-medium text-[var(--accent)] hover:underline shrink-0 cursor-pointer"
          >
            Voir dans Sous le capot →
          </button>
        )}
      </div>

      {/* Rich Q1 Query Analysis key-value grid (§8.6) */}
      {underTheHood && stage.q1_grid && (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-2 border-t border-[var(--hairline)] text-[12.5px]">
          <div>
            <span className="text-[var(--text-3)]">Dans le périmètre&nbsp;: </span>
            <span className="font-medium text-[var(--text-1)]">{stage.q1_grid.in_scope}</span>
          </div>
          <div>
            <span className="text-[var(--text-3)]">Difficulté&nbsp;: </span>
            <span className="font-medium text-[var(--text-1)]">{stage.q1_grid.difficulty}</span>
          </div>
          <div>
            <span className="text-[var(--text-3)]">Date retenue&nbsp;: </span>
            <EntityChip variant="date" label={stage.q1_grid.as_of_date} />
          </div>
          <div className="flex items-center gap-1 flex-wrap">
            <span className="text-[var(--text-3)]">Concepts&nbsp;: </span>
            {(stage.q1_grid.concepts || []).map((c, idx) => (
              <EntityChip key={idx} variant="concept" label={c} />
            ))}
          </div>
        </div>
      )}

      {/* Rich Q2 Ontology expansion arrows (§8.6) */}
      {underTheHood && stage.expansions && (
        <div className="pt-2 border-t border-[var(--hairline)] space-y-1.5">
          {stage.expansions.map((exp, idx) => (
            <div key={idx} className="flex items-center gap-2 flex-wrap">
              <EntityChip variant="concept" label={exp.from} />
              <span className="text-[var(--text-3)]">→</span>
              {exp.to.map((t, j) => (
                <EntityChip key={j} variant="concept" label={t} />
              ))}
            </div>
          ))}
        </div>
      )}

      {/* Rich Q3 Hybrid Retrieval 3-column bump ranking (§8.6) */}
      {underTheHood && stage.q3_columns && (
        <div className="pt-2 border-t border-[var(--hairline)] space-y-2">
          <div className="flex items-center justify-between">
            <span className="small-caps-label">CLASSEMENT COMPARÉ (BM25 · SÉMANTIQUE · FUSION RRF)</span>
            <EntityChip variant="date" label={stage.q3_columns.filter_label} />
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-2.5">
            {[
              { key: 'bm25', title: 'BM25 (FTS5)' },
              { key: 'dense', title: 'Sémantique (Dense)' },
              { key: 'rrf', title: 'Fusion RRF' },
            ].map((col) => (
              <div
                key={col.key}
                className="p-2 rounded-[8px] bg-[var(--raised)] border border-[var(--hairline)] space-y-1.5"
              >
                <div className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-3)]">
                  {col.title}
                </div>
                {(stage.q3_columns[col.key] || []).map((row) => (
                  <div key={row.art_id} className="space-y-0.5">
                    <div className="flex items-center justify-between text-[12px]">
                      <span className="font-medium text-[var(--text-1)] truncate">
                        #{row.rank} {row.label}
                      </span>
                      <span className="tabular-nums font-mono-code text-[11px] text-[var(--text-3)]">
                        {String(row.score).replace('.', ',')}
                      </span>
                    </div>
                    <div className="h-1 w-full rounded-full bg-[var(--sunken)] overflow-hidden">
                      <div
                        className="h-full bg-[var(--accent)] rounded-full"
                        style={{ width: `${Math.round(row.score * 100)}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
