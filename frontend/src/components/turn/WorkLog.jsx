import { useState } from 'react'
import { Icon } from '../primitives/Icons'
import { EntityChip } from '../primitives/Primitives'
import { useLocale } from '../../i18n'

// @feature F6.5  WorkLog - inline agentic work log ("Worked for 4.2 s · 7 steps") with Model/Code badges, expandable step inspection, and Q6 model/cache details (Sec. 1.5, Sec. 1.6, Sec. 6.2)
// @tests   frontend/tests/WorkLog.test.jsx
// @demo    npm run dev
export function WorkLog({
  workLog,
  questionType,
  retainedDate,
  isRunning = false,
  expanded,
  onToggleExpand,
  selectedStageId,
  onSelectStage,
}) {
  const { t, pick, formatText } = useLocale()
  if (!workLog) return null

  const allStages = (workLog.groups || []).flatMap((g) => g.stages || [])
  const totalMs = allStages.reduce((acc, s) => acc + (s.duration_ms || 100), 0) || 1000
  const stepsCount = workLog.steps_count || allStages.length || 7
  const durationLabel = formatText(pick(workLog.total_duration))
  const modeLabel = formatText(pick(questionType))
  const dateLabel = formatText(pick(retainedDate))

  return (
    <div
      className="mb-4"
      role="region"
      aria-live="polite"
      aria-label={t('worklog.regionAria')}
    >
      {/* Collapsed / Header line + detected mode (Sec. 4.5, Sec. 6.2) */}
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <button
          type="button"
          onClick={onToggleExpand}
          aria-expanded={expanded}
          className="inline-flex items-center gap-2 py-1 px-2 -ms-2 rounded-[7px] text-[13.5px] text-[var(--text-2)] hover:text-[var(--text-1)] hover:bg-[var(--hover-wash)] transition-colors cursor-pointer"
        >
          <Icon
            name="chevron-right"
            size={13}
            className={`transition-transform duration-150 ${expanded ? 'rotate-90' : ''}`}
          />
          {isRunning ? (
            <span className="inline-flex items-center gap-2 font-medium text-[var(--text-1)]">
              <Icon name="section" size={15} animated />
              <span>{t('worklog.working')}</span>
              <span className="text-[var(--text-3)] font-normal">
                {t('worklog.workingSub')}
              </span>
            </span>
          ) : (
            <span className="inline-flex items-center gap-1.5 flex-wrap">
              <span className="font-medium text-[var(--text-2)] tabular-nums">
                {t('worklog.workedFor', { duration: durationLabel, steps: stepsCount })}
              </span>
              {workLog.regenerations > 0 && (
                <span className="text-[var(--ambre)] font-medium text-[12.5px]">
                  {t('worklog.regenerations', { count: workLog.regenerations })}
                </span>
              )}
              {workLog.summary_dots && (
                <span className="text-[var(--text-3)] text-[12.5px]">
                  · {formatText(pick(workLog.summary_dots))}
                </span>
              )}
            </span>
          )}
        </button>

        {modeLabel && (
          <span className="text-[12px] text-[var(--text-3)]">
            {t('thread.detectedMode', {
              mode: modeLabel,
              date: dateLabel || t('composer.dateToday'),
            })}
          </span>
        )}
      </div>

      {/* Expanded inline pipeline steps (Sec. 6.2) */}
      {(expanded || isRunning) && (
        <div className="mt-2 ps-3.5 border-s border-[var(--hairline)] space-y-3">
          {/* Proportional latency distribution strip (Q0 -> Q8) */}
          {allStages.length > 0 && (
            <div className="space-y-1 pt-0.5">
              <div className="flex items-center justify-between text-[11px] text-[var(--text-3)]">
                <span className="small-caps-label">{t('worklog.latencyTitle')}</span>
                <span className="tabular-nums font-mono-code">
                  {t('worklog.callsSummary', {
                    modelCalls: workLog.model_calls ?? 2,
                    codeSteps: workLog.code_steps ?? 5,
                  })}
                </span>
              </div>
              <div className="h-1.5 w-full rounded-full overflow-hidden bg-[var(--sunken)] flex gap-0.5 p-0.2">
                {allStages.map((s) => {
                  const widthPct = Math.max(4, Math.round(((s.duration_ms || 80) / totalMs) * 100))
                  const isModel = s.actor === 'model'
                  const sDuration = formatText(pick(s.duration))
                  return (
                    <div
                      key={s.id}
                      style={{
                        width: `${widthPct}%`,
                        backgroundColor: isModel ? 'var(--ambre)' : 'var(--accent)',
                      }}
                      className="h-full rounded-full transition-all"
                      title={`${s.id} (${isModel ? t('worklog.actorModel') : t('worklog.actorCode')}): ${sDuration}`}
                    />
                  )
                })}
              </div>
            </div>
          )}

          {/* Amber retry step notice when verification failed on attempt 1 (Sec. 6.2) */}
          {workLog.retry_notice && (
            <div className="rounded-[8px] bg-[var(--ambre-wash)] border border-[var(--ambre-border)] px-3 py-2 text-[12.5px]">
              <div className="flex items-center gap-2 font-medium text-[var(--ambre)]">
                <Icon name="warning" size={14} />
                <span>{formatText(pick(workLog.retry_notice))}</span>
              </div>
              {workLog.failed_checks_on_first_try && (
                <ul className="mt-1 ps-5 space-y-0.5 text-[12px] text-[var(--rouille)]">
                  {workLog.failed_checks_on_first_try.map((fc, idx) => (
                    <li key={idx}>✕ {formatText(pick(fc))}</li>
                  ))}
                </ul>
              )}
            </div>
          )}

          {/* Grouped pipeline steps: Understand (Q0-Q1), Retrieve (Q2-Q4), Compute (Q5), Draft (Q6), Verify & Compose (Q7-Q8) */}
          {(workLog.groups || []).map((group) => (
            <div key={group.id} className="space-y-1">
              <div className="flex items-baseline gap-2 text-[13px]">
                <span className="font-medium text-[var(--text-1)]">
                  {formatText(pick(group.title))}
                </span>
                <span className="text-[12.5px] text-[var(--text-3)]">
                  — {formatText(pick(group.summary))}
                </span>
              </div>

              <div className="ps-3 border-s border-[var(--hairline)] space-y-1">
                {(group.stages || []).map((stage) => {
                  const isSelected = selectedStageId === stage.id
                  const isModel = stage.actor === 'model'
                  const isStopped = stage.status_variant === 'stopped'
                  const isRetryPassed = stage.status_variant === 'retry_passed'
                  const statusIcon = isRunning
                    ? 'section'
                    : isStopped
                      ? 'stop'
                      : isRetryPassed
                        ? 'warning'
                        : 'check'
                  const statusColor = isStopped
                    ? 'text-[var(--rouille)]'
                    : isRetryPassed
                      ? 'text-[var(--ambre)]'
                      : 'text-[var(--accent)]'

                  return (
                    <div key={stage.id} className="space-y-1.5">
                      <div
                        role="button"
                        tabIndex={0}
                        aria-expanded={isSelected}
                        onClick={() => onSelectStage(isSelected ? null : stage.id)}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter' || e.key === ' ') {
                            e.preventDefault()
                            onSelectStage(isSelected ? null : stage.id)
                          }
                        }}
                        className={`flex items-center justify-between gap-2 px-2 py-1 rounded-[7px] text-[13px] transition-colors cursor-pointer ${
                          isSelected
                            ? 'bg-[var(--selected)] text-[var(--text-1)]'
                            : 'text-[var(--text-2)] hover:bg-[var(--hover-wash)] hover:text-[var(--text-1)]'
                        }`}
                      >
                        <div className="flex items-center gap-2 min-w-0 flex-wrap">
                          {/* Step status icon (spinner -> check/warning/stop, Sec. 6.2) */}
                          <span className={`shrink-0 ${statusColor}`}>
                            <Icon name={statusIcon} size={13} animated={isRunning} />
                          </span>

                          {/* Model vs Code badge */}
                          <span
                            className={`inline-flex items-center gap-1 px-1.5 py-0.2 rounded-[5px] text-[11px] font-medium border ${
                              isModel
                                ? 'bg-[var(--ambre-wash)] text-[var(--ambre)] border-[var(--ambre-border)]'
                                : 'bg-[var(--sunken)] text-[var(--accent)] border-[var(--hairline)]'
                            }`}
                            title={
                              isModel ? t('worklog.actorModelTip') : t('worklog.actorCodeTip')
                            }
                          >
                            <Icon name={isModel ? 'actor-model' : 'actor-code'} size={11} />
                            <span>
                              {isModel ? t('worklog.actorModel') : t('worklog.actorCode')}
                            </span>
                          </span>

                          <span className="truncate">{formatText(pick(stage.text))}</span>
                        </div>

                        <div className="flex items-center gap-2.5 shrink-0 text-[12px]">
                          {stage.micro_result && (
                            <span className="text-[var(--text-2)]">
                              {formatText(pick(stage.micro_result))}
                            </span>
                          )}
                          <span className="text-[var(--text-3)] tabular-nums font-mono-code">
                            {formatText(pick(stage.duration))}
                          </span>
                        </div>
                      </div>

                      {isSelected && <StageDetailInline stage={stage} />}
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

// @feature F6.5  StageDetailInline - renders expanded stage inspection (Q1 schema, Q3 hybrid scores, Q5 tool call, Q6 model/cache info, and copyable F-tag)
// @tests   frontend/tests/WorkLog.test.jsx
// @demo    npm run dev
export function StageDetailInline({ stage }) {
  const { t, pick, formatText } = useLocale()
  const [copiedCmd, setCopiedCmd] = useState(false)

  if (!stage) return null

  const featId = (stage.code_tag || '').split('·')[0].trim()
  const whereCmd = `make where F=${featId}`

  const handleCopyWhere = () => {
    if (navigator?.clipboard?.writeText) {
      navigator.clipboard.writeText(whereCmd)
    }
    setCopiedCmd(true)
    setTimeout(() => setCopiedCmd(false), 1500)
  }

  return (
    <div className="ms-5 p-3 rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)] text-[12.5px] space-y-2.5">
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <span className="text-[var(--text-1)]">{formatText(pick(stage.detail_summary))}</span>

        {stage.code_tag && (
          <button
            type="button"
            onClick={handleCopyWhere}
            title={t('worklog.copyWhereTitle', { cmd: whereCmd })}
            className="btn-secondary font-mono-code text-[11px] px-2 py-0.5 rounded-[5px] inline-flex items-center gap-1.5 cursor-pointer shrink-0"
          >
            <span>{stage.code_tag}</span>
            <Icon name="copy" size={11} />
            {copiedCmd && (
              <span className="text-[var(--accent)] font-sans-ui">{t('answer.copied')}</span>
            )}
          </button>
        )}
      </div>

      {/* Model & cache info in Q6 generation step (Sec. 1.6) */}
      {stage.model_info && (
        <div className="pt-2 border-t border-[var(--hairline)] font-mono-code text-[11.5px] text-[var(--text-2)] flex items-center gap-2">
          <Icon name="actor-model" size={13} className="text-[var(--ambre)]" />
          <span>{formatText(pick(stage.model_info))}</span>
        </div>
      )}

      {/* Deterministic tool call row in Q5 (Sec. 6.2) */}
      {stage.tool_call && (
        <div className="pt-2 border-t border-[var(--hairline)] font-mono-code text-[11.5px] space-y-1">
          <div className="flex items-center gap-2 text-[var(--accent)] font-medium">
            <Icon name="calculator" size={13} />
            <span>{stage.tool_call.name}</span>
          </div>
          <div className="text-[var(--text-2)]">
            in: <span className="text-[var(--text-1)]">{stage.tool_call.inputs}</span>
          </div>
          <div className="text-[var(--text-2)]">
            out: <span className="text-[var(--accent)] font-semibold">{stage.tool_call.output}</span>
          </div>
        </div>
      )}

      {/* Q1 Query Analysis key-value grid */}
      {stage.q1_grid && (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-2 border-t border-[var(--hairline)] text-[12px]">
          <div>
            <span className="text-[var(--text-3)]">{t('worklog.q1InScope')}: </span>
            <span className="font-medium text-[var(--text-1)]">
              {formatText(pick(stage.q1_grid.in_scope))}
            </span>
          </div>
          <div>
            <span className="text-[var(--text-3)]">{t('worklog.q1Difficulty')}: </span>
            <span className="font-medium text-[var(--text-1)]">
              {formatText(pick(stage.q1_grid.difficulty))}
            </span>
          </div>
          <div>
            <span className="text-[var(--text-3)]">{t('worklog.q1RetainedDate')}: </span>
            <EntityChip variant="date" label={stage.q1_grid.as_of_date} />
          </div>
          <div className="flex items-center gap-1 flex-wrap">
            <span className="text-[var(--text-3)]">{t('worklog.q1Concepts')}: </span>
            {(stage.q1_grid.concepts || []).map((c, idx) => (
              <EntityChip key={idx} variant="concept" label={c} />
            ))}
          </div>
        </div>
      )}

      {/* Q2 Ontology expansion arrows */}
      {stage.expansions && (
        <div className="pt-2 border-t border-[var(--hairline)] space-y-1.5">
          {stage.expansions.map((exp, idx) => (
            <div key={idx} className="flex items-center gap-2 flex-wrap">
              <EntityChip variant="concept" label={exp.from} />
              <span className="text-[var(--text-3)]">→</span>
              {exp.to.map((term, j) => (
                <EntityChip key={j} variant="concept" label={term} />
              ))}
            </div>
          ))}
        </div>
      )}

      {/* Q3 Hybrid Retrieval 3-column ranking */}
      {stage.q3_columns && (
        <div className="pt-2 border-t border-[var(--hairline)] space-y-2">
          <div className="flex items-center justify-between flex-wrap gap-2">
            <span className="small-caps-label">{t('worklog.q3ComparisonTitle')}</span>
            <EntityChip variant="date" label={stage.q3_columns.filter_label} />
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-2">
            {[
              { key: 'bm25', title: t('worklog.q3Bm25') },
              { key: 'dense', title: t('worklog.q3Dense') },
              { key: 'rrf', title: t('worklog.q3Rrf') },
            ].map((col) => (
              <div
                key={col.key}
                className="p-2 rounded-[7px] bg-[var(--raised)] border border-[var(--hairline)] space-y-1.5"
              >
                <div className="text-[10.5px] font-semibold uppercase tracking-wider text-[var(--text-3)]">
                  {col.title}
                </div>
                {(stage.q3_columns[col.key] || []).map((row) => (
                  <div key={row.art_id} className="space-y-0.5">
                    <div className="flex items-center justify-between text-[11.5px]">
                      <span className="font-medium text-[var(--text-1)] truncate">
                        #{row.rank} {row.label}
                      </span>
                      <span className="tabular-nums font-mono-code text-[11px] text-[var(--text-3)]">
                        {row.score}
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
