import { useState } from 'react'
import { Icon } from '../primitives/Icons'
import { EntityChip } from '../primitives/Primitives'
import { useLocale } from '../../i18n'

function getPlainStepLabel(stage, t) {
  if (stage.id === 'Q0' && stage.data?.follow_up) {
    return t('worklog.step.Q0FollowUp')
  }
  const key = `worklog.step.${stage.id}`
  const translated = t(key)
  return translated !== key ? translated : stage.name || stage.id
}

function getGroupStatus(group, visibleStages, isRunning) {
  const stages = visibleStages.length > 0 ? visibleStages : group.stages || []
  if (stages.some((s) => s.status === 'failed')) return 'failed'
  if (stages.some((s) => s.status === 'running')) return 'running'
  if (stages.some((s) => s.status === 'ok')) return 'done'
  if (isRunning && group.status === 'running') return 'running'
  return 'skipped'
}

// @feature F6.5  WorkLog - user-first execution trace with progressive disclosure and Developer details mode
// @tests   frontend/tests/WorkLog.test.jsx
// @demo    npm run dev
export function WorkLog({
  workLog,
  questionType,
  retainedDate,
  isRunning = false,
  developerMode = false,
  expanded,
  onToggleExpand,
  selectedStageId,
  onSelectStage,
  onOpenCitation,
}) {
  /**
   * Render the collapsible pipeline work log above an Answer or pending turn.
   * Default view shows citizen-friendly group titles and plain step labels;
   * Developer details mode reveals stage IDs, actor badges, durations, skipped stubs, and language telemetry.
   *
   * Example:
   *   <WorkLog workLog={turn.work_log} expanded={expanded} onToggleExpand={toggle} />
   */
  const { t, pick, formatText } = useLocale()
  const [openGroups, setOpenGroups] = useState({})

  if (!workLog) return null

  const allStages = (workLog.groups || []).flatMap((g) => g.stages || [])
  const stepsCount = workLog.steps_count ?? allStages.filter((s) => s.status === 'ok').length
  const durationLabel = formatText(pick(workLog.total_duration)) || '0 ms'
  const modeLabel = questionType ? formatText(pick(questionType)) : ''
  const dateLabel = retainedDate ? formatText(pick(retainedDate)) : ''

  const currentStageId = workLog.current_stage || null
  const runningStepKey = currentStageId ? `worklog.stepRunning.${currentStageId}` : null
  const runningStepLabel =
    runningStepKey && t(runningStepKey) !== runningStepKey
      ? t(runningStepKey)
      : t('worklog.working')

  const toggleGroup = (groupId) => {
    setOpenGroups((prev) => ({
      ...prev,
      [groupId]: !(prev[groupId] ?? developerMode),
    }))
  }

  return (
    <div
      className="mb-4"
      role="region"
      aria-live="polite"
      aria-label={t('worklog.regionAria')}
    >
      {/* Collapsed / Header line */}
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
              <span>{runningStepLabel}</span>
            </span>
          ) : (
            <span className="inline-flex items-center gap-1.5 flex-wrap">
              <span className="font-medium text-[var(--text-2)] tabular-nums">
                {t('worklog.workedFor', { duration: durationLabel, steps: stepsCount })}
              </span>
              {developerMode && workLog.cached_calls > 0 && (
                <span className="px-1.5 py-0.2 rounded bg-[var(--sunken)] border border-[var(--hairline)] text-[11px] font-mono-code text-[var(--text-3)]">
                  {t('worklog.cachedCount', { count: workLog.cached_calls })}
                </span>
              )}
              {workLog.regenerations > 0 && (
                <span className="text-[var(--ambre)] font-medium text-[12.5px]">
                  {t('worklog.regenerations', { count: workLog.regenerations })}
                </span>
              )}
            </span>
          )}
        </button>

        {developerMode && modeLabel && (
          <span className="text-[12px] text-[var(--text-3)]">
            {t('thread.detectedMode', {
              mode: modeLabel,
              date: dateLabel || t('composer.dateToday'),
            })}
          </span>
        )}
      </div>

      {/* Expanded inline pipeline groups */}
      {expanded && (
        <div className="mt-2 ps-3.5 border-s border-[var(--hairline)] space-y-2">
          {/* Developer-only: schema language, French search query, cache, and fallback trace */}
          {developerMode &&
            workLog.language_info &&
            (workLog.language_info.answer_language ||
              workLog.language_info.search_query ||
              workLog.language_info.translation_fallback) && (
              <div
                data-testid="worklog-language-info"
                className="p-2.5 rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)] text-[12px] space-y-1.5"
              >
                <div className="small-caps-label">{t('worklog.langSection')}</div>
                <div className="flex flex-wrap items-center gap-2 text-[11.5px] text-[var(--text-2)]">
                  {workLog.language_info.answer_language && (
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-[var(--raised)] border border-[var(--hairline)]">
                      <span>{t('worklog.schemaLanguage')}:</span>
                      <code className="font-mono-code text-[var(--text-1)]">
                        {workLog.language_info.answer_language}
                      </code>
                    </span>
                  )}
                  {workLog.language_info.question_language &&
                    workLog.language_info.question_language !==
                      workLog.language_info.answer_language && (
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-[var(--raised)] border border-[var(--hairline)]">
                        <span>{t('worklog.questionLanguage')}:</span>
                        <code className="font-mono-code text-[var(--text-1)]">
                          {workLog.language_info.question_language}
                        </code>
                      </span>
                    )}
                  <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-[var(--raised)] border border-[var(--hairline)]">
                    <span>{t('worklog.queryTranslated')}:</span>
                    <code className="font-mono-code text-[var(--text-1)]">
                      {workLog.language_info.translated
                        ? t('worklog.queryTranslatedYes')
                        : t('worklog.queryTranslatedNo')}
                    </code>
                  </span>
                  {workLog.language_info.translation_cached !== null &&
                    workLog.language_info.translation_cached !== undefined && (
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-[var(--raised)] border border-[var(--hairline)]">
                        <span>{t('worklog.queryCache')}:</span>
                        <code className="font-mono-code text-[var(--text-1)]">
                          {workLog.language_info.translation_cached
                            ? t('worklog.telemetryCacheHit')
                            : t('worklog.telemetryCacheMiss')}
                        </code>
                      </span>
                    )}
                  {workLog.language_info.translation_fallback && (
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-[var(--ambre-wash)] border border-[var(--ambre-border)] text-[var(--ambre)]">
                      <span>{t('worklog.queryFallback')}:</span>
                      <span className="font-mono-code font-medium">
                        {workLog.language_info.translation_fallback_reason ||
                          t('worklog.queryFallbackActive')}
                      </span>
                    </span>
                  )}
                </div>
                {workLog.language_info.search_query && (
                  <div className="text-[12px] text-[var(--text-2)] flex items-baseline gap-1.5 flex-wrap">
                    <span className="text-[var(--text-3)]">{t('worklog.searchQueryFr')}:</span>
                    <bdi dir="ltr" className="font-mono-code text-[var(--text-1)]">
                      {workLog.language_info.search_query}
                    </bdi>
                  </div>
                )}
              </div>
            )}

          {/* Grouped pipeline steps */}
          {(workLog.groups || []).map((group) => {
            const groupTitle = group.titleKey
              ? t(group.titleKey)
              : formatText(pick(group.title))
            const visibleStages = (group.stages || []).filter(
              (s) => developerMode || !s.is_unimplemented_skip
            )
            const groupStatus = getGroupStatus(group, visibleStages, isRunning)
            const hasSelectedStage = visibleStages.some((s) => s.id === selectedStageId)
            const isGroupOpen =
              openGroups[group.id] ?? (developerMode || hasSelectedStage)
            const canExpandGroup = visibleStages.length > 0
            const groupCount =
              developerMode && group.totalCount !== undefined
                ? `${group.executedCount ?? 0}/${group.totalCount}`
                : ''

            const groupIconName =
              groupStatus === 'running'
                ? 'section'
                : groupStatus === 'failed'
                  ? 'warning'
                  : groupStatus === 'skipped'
                    ? 'chevron-right'
                    : 'check'
            const groupIconColor =
              groupStatus === 'failed'
                ? 'text-[var(--rouille)]'
                : groupStatus === 'skipped'
                  ? 'text-[var(--text-3)]'
                  : 'text-[var(--accent)]'

            return (
              <div key={group.id} className="space-y-1">
                <button
                  type="button"
                  disabled={!canExpandGroup}
                  onClick={() => canExpandGroup && toggleGroup(group.id)}
                  aria-expanded={canExpandGroup ? isGroupOpen : undefined}
                  data-testid={`worklog-group-${group.id}`}
                  data-status={groupStatus}
                  className={`w-full flex items-center justify-between gap-2 px-2 py-1 rounded-[7px] text-[13px] text-start transition-colors ${
                    canExpandGroup
                      ? 'hover:bg-[var(--hover-wash)] cursor-pointer'
                      : 'opacity-70 cursor-default'
                  }`}
                >
                  <span className="inline-flex items-center gap-2 min-w-0">
                    <span className={`shrink-0 ${groupIconColor}`}>
                      <Icon
                        name={groupIconName}
                        size={13}
                        animated={groupStatus === 'running'}
                      />
                    </span>
                    <span className="font-medium text-[var(--text-1)] truncate">
                      {groupTitle}
                    </span>
                    {groupCount && (
                      <span className="text-[11.5px] font-mono-code text-[var(--text-3)]">
                        {groupCount}
                      </span>
                    )}
                  </span>
                  {canExpandGroup && (
                    <Icon
                      name="chevron-right"
                      size={11}
                      className={`shrink-0 text-[var(--text-3)] transition-transform duration-150 ${
                        isGroupOpen ? 'rotate-90' : ''
                      }`}
                    />
                  )}
                </button>

                {isGroupOpen && visibleStages.length > 0 && (
                  <div className="ps-3 border-s border-[var(--hairline)] space-y-1">
                    {visibleStages.map((stage) => {
                      const isSelected = selectedStageId === stage.id
                      const isModel = stage.actor === 'model'
                      const st = stage.status || 'ok'
                      const stageRunning = st === 'running'
                      const statusIcon = stageRunning
                        ? 'section'
                        : st === 'failed'
                          ? 'warning'
                          : st === 'skipped'
                            ? 'chevron-right'
                            : 'check'
                      const statusColor =
                        st === 'failed'
                          ? 'text-[var(--rouille)]'
                          : st === 'skipped'
                            ? 'text-[var(--text-3)]'
                            : 'text-[var(--accent)]'
                      const statusPillText = stageRunning
                        ? t('worklog.statusRunning')
                        : st === 'failed'
                          ? t('worklog.statusFailed')
                          : st === 'skipped'
                            ? t('worklog.statusSkipped')
                            : t('worklog.statusOk')

                      const devTitle = stage.text
                        ? formatText(pick(stage.text))
                        : `${stage.id} · ${stage.name}`
                      const rowTitle = developerMode ? devTitle : getPlainStepLabel(stage, t)

                      return (
                        <div key={stage.id} className="space-y-1.5">
                          <div
                            role="button"
                            tabIndex={0}
                            aria-expanded={isSelected}
                            onClick={() =>
                              onSelectStage && onSelectStage(isSelected ? null : stage.id)
                            }
                            onKeyDown={(e) => {
                              if (e.key === 'Enter' || e.key === ' ') {
                                e.preventDefault()
                                onSelectStage && onSelectStage(isSelected ? null : stage.id)
                              }
                            }}
                            className={`flex items-center justify-between gap-2 px-2 py-1 rounded-[7px] text-[13px] transition-colors cursor-pointer ${
                              isSelected
                                ? 'bg-[var(--selected)] text-[var(--text-1)]'
                                : 'text-[var(--text-2)] hover:bg-[var(--hover-wash)] hover:text-[var(--text-1)]'
                            }`}
                          >
                            <div className="flex items-center gap-2 min-w-0 flex-wrap">
                              <span className={`shrink-0 ${statusColor}`}>
                                <Icon name={statusIcon} size={13} animated={stageRunning} />
                              </span>

                              {developerMode && (
                                <span
                                  className={`inline-flex items-center gap-1 px-1.5 py-0.2 rounded-[5px] text-[11px] font-medium border ${
                                    isModel
                                      ? 'bg-[var(--ambre-wash)] text-[var(--ambre)] border-[var(--ambre-border)]'
                                      : 'bg-[var(--sunken)] text-[var(--accent)] border-[var(--hairline)]'
                                  }`}
                                  title={
                                    isModel
                                      ? t('worklog.actorModelTip')
                                      : t('worklog.actorCodeTip')
                                  }
                                >
                                  <Icon
                                    name={isModel ? 'actor-model' : 'actor-code'}
                                    size={11}
                                  />
                                  <span>
                                    {isModel ? t('worklog.actorModel') : t('worklog.actorCode')}
                                  </span>
                                </span>
                              )}

                              <span className="truncate font-medium">{rowTitle}</span>

                              {developerMode && (
                                <span
                                  className={`px-1.5 py-0.2 rounded text-[10.5px] font-mono-code border ${
                                    st === 'failed'
                                      ? 'bg-[var(--rouille-wash)] border-[var(--rouille-border)] text-[var(--rouille)]'
                                      : st === 'skipped'
                                        ? 'bg-[var(--sunken)] border-[var(--hairline)] text-[var(--text-3)]'
                                        : 'bg-[var(--accent-wash-subtle)] border-[var(--accent-border)] text-[var(--accent)]'
                                  }`}
                                >
                                  {statusPillText}
                                </span>
                              )}
                            </div>

                            {developerMode && (
                              <div className="flex items-center gap-2.5 shrink-0 text-[12px]">
                                <span className="text-[var(--text-3)] tabular-nums font-mono-code">
                                  {formatText(pick(stage.duration))}
                                </span>
                              </div>
                            )}
                          </div>

                          {isSelected && (
                            <StageDetailInline
                              stage={stage}
                              onOpenCitation={onOpenCitation}
                            />
                          )}
                        </div>
                      )
                    })}
                  </div>
                )}
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}

// @feature F6.5  StageDetailInline - renders expanded real stage telemetry (Q1 analysis, Q3 hybrid scores, B-002 telemetry, and copyable F-tag)
// @tests   frontend/tests/WorkLog.test.jsx
// @demo    npm run dev
export function StageDetailInline({ stage, onOpenCitation }) {
  /**
   * Display full stage summary, B-002 LLM telemetry, Q3 method scores/ranks, and raw stage payload.
   *
   * Example:
   *   <StageDetailInline stage={stage} onOpenCitation={openCitation} />
   */
  const { t, pick, formatText } = useLocale()
  const [copiedCmd, setCopiedCmd] = useState(false)

  if (!stage) return null

  const featId = stage.feature || (stage.code_tag || '').split('·')[0].trim()
  const whereCmd = `make where F=${featId}`
  const summaryText = stage.summary || formatText(pick(stage.detail_summary))
  const data = stage.data || {}
  const telemetry = stage.telemetry || null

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
        <span className="text-[var(--text-1)] break-words [overflow-wrap:anywhere]">{summaryText}</span>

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

      {/* B-002 Model & Cache Telemetry (Q1 / Q6) */}
      {telemetry && (
        <div className="pt-2 border-t border-[var(--hairline)] flex flex-wrap gap-2 text-[11.5px] text-[var(--text-2)]">
          {telemetry.model_name && (
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-[var(--raised)] border border-[var(--hairline)]">
              <Icon name="actor-model" size={12} className="text-[var(--ambre)]" />
              <span>{t('worklog.telemetryModel')}:</span>
              <code className="font-mono-code text-[var(--text-1)]">{telemetry.model_name}</code>
            </span>
          )}
          {telemetry.cache_hit !== undefined && telemetry.cache_hit !== null && (
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-[var(--raised)] border border-[var(--hairline)]">
              <span>{t('worklog.telemetryCache')}:</span>
              <code className="font-mono-code text-[var(--text-1)]">
                {telemetry.cache_hit
                  ? t('worklog.telemetryCacheHit')
                  : t('worklog.telemetryCacheMiss')}
              </code>
            </span>
          )}
          {telemetry.prompt_file && (
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-[var(--raised)] border border-[var(--hairline)]">
              <span>{t('worklog.telemetryPrompt')}:</span>
              <code className="font-mono-code text-[var(--text-1)]">{telemetry.prompt_file}</code>
            </span>
          )}
          {telemetry.schema_name && (
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-[var(--raised)] border border-[var(--hairline)]">
              <span>{t('worklog.telemetrySchema')}:</span>
              <code className="font-mono-code text-[var(--text-1)]">{telemetry.schema_name}</code>
            </span>
          )}
          {telemetry.repair_attempts > 0 && (
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-[var(--ambre-wash)] border border-[var(--ambre-border)] text-[var(--ambre)]">
              <span>{t('worklog.telemetryRepairs')}:</span>
              <span className="font-mono-code font-medium">{telemetry.repair_attempts}</span>
            </span>
          )}
        </div>
      )}

      {/* Q1 Query Analysis key-value grid from real stage data */}
      {stage.id === 'Q1' &&
        (data.question_type ||
          data.concepts ||
          data.keywords ||
          data.in_scope !== undefined ||
          data.question_language ||
          data.search_query_fr) && (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-2 border-t border-[var(--hairline)] text-[12px]">
          {data.question_language && (
            <div>
              <span className="text-[var(--text-3)]">{t('worklog.questionLanguage')}: </span>
              <code className="font-mono-code font-medium text-[var(--text-1)]">
                {String(data.question_language)}
              </code>
            </div>
          )}
          {data.search_query_fr && (
            <div>
              <span className="text-[var(--text-3)]">{t('worklog.searchQueryFr')}: </span>
              <bdi dir="ltr" className="font-mono-code font-medium text-[var(--text-1)]">
                {String(data.search_query_fr)}
              </bdi>
            </div>
          )}
          {data.in_scope !== undefined && (
            <div>
              <span className="text-[var(--text-3)]">{t('worklog.q1InScope')} </span>
              <span className="font-medium text-[var(--text-1)]">
                {String(data.in_scope)}
              </span>
            </div>
          )}
          {data.question_type && (
            <div>
              <span className="text-[var(--text-3)]">{t('worklog.q1Difficulty')} </span>
              <span className="font-medium text-[var(--text-1)]">
                {String(data.question_type)}
              </span>
            </div>
          )}
          {data.as_of_date && (
            <div>
              <span className="text-[var(--text-3)]">{t('worklog.q1RetainedDate')} </span>
              <EntityChip variant="date" label={String(data.as_of_date)} />
            </div>
          )}
          {Array.isArray(data.concepts || data.keywords) && (data.concepts || data.keywords).length > 0 && (
            <div className="flex items-center gap-1 flex-wrap">
              <span className="text-[var(--text-3)]">{t('worklog.q1Concepts')} </span>
              {(data.concepts || data.keywords).map((c, idx) => (
                <EntityChip key={idx} variant="concept" label={String(c)} />
              ))}
            </div>
          )}
        </div>
      )}

      {/* Q2 Ontology expansion */}
      {stage.id === 'Q2' && Array.isArray(data.expanded_terms) && data.expanded_terms.length > 0 && (
        <div className="pt-2 border-t border-[var(--hairline)] flex flex-wrap gap-1.5">
          {data.expanded_terms.map((term, idx) => (
            <EntityChip key={idx} variant="concept" label={String(term)} />
          ))}
        </div>
      )}

      {/* Q3 Hybrid Retrieval 3-column ranking */}
      {stage.id === 'Q3' && (
        <div className="pt-2 border-t border-[var(--hairline)] space-y-2">
          <div className="flex items-center justify-between flex-wrap gap-2">
            <span className="small-caps-label">{t('worklog.q3ComparisonTitle')}</span>
            {stage.q3_columns?.filter_label && (
              <EntityChip variant="date" label={stage.q3_columns.filter_label} />
            )}
          </div>
          {!stage.q3_columns ? (
            <p className="text-[12px] text-[var(--text-3)]">{t('worklog.q3Empty')}</p>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-3 gap-2">
              {[
                { key: 'bm25', title: t('worklog.q3Bm25') },
                { key: 'dense', title: t('worklog.q3Dense') },
                { key: 'rrf', title: t('worklog.q3Rrf') },
              ].map((col) => {
                const rows = stage.q3_columns[col.key] || []
                const maxScore = rows.reduce((m, r) => Math.max(m, r.score || 0), 0) || 1
                return (
                  <div
                    key={col.key}
                    className="p-2 rounded-[7px] bg-[var(--raised)] border border-[var(--hairline)] space-y-1.5"
                  >
                    <div className="text-[10.5px] font-semibold uppercase tracking-wider text-[var(--text-3)]">
                      {col.title}
                    </div>
                    {rows.map((row) => (
                      <div key={row.art_id} className="space-y-0.5">
                        <div className="flex items-center justify-between text-[11.5px] gap-1">
                          <button
                            type="button"
                            onClick={() => onOpenCitation && onOpenCitation(row.art_id)}
                            className="font-medium text-[var(--text-1)] hover:text-[var(--accent)] truncate text-start cursor-pointer"
                          >
                            #{row.rank} {row.label}
                          </button>
                          <span className="tabular-nums font-mono-code text-[11px] text-[var(--text-3)] shrink-0">
                            {row.score}
                          </span>
                        </div>
                        <div className="h-1 w-full rounded-full bg-[var(--sunken)] overflow-hidden">
                          <div
                            className="h-full bg-[var(--accent)] rounded-full"
                            style={{
                              width: `${Math.min(100, Math.max(8, Math.round((row.score / maxScore) * 100)))}%`,
                            }}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                )
              })}
            </div>
          )}
        </div>
      )}

      {/* Q4 Graph expansion & norm ranking */}
      {stage.id === 'Q4' && (
        <div className="pt-2 border-t border-[var(--hairline)] space-y-2.5 text-[12px]">
          <div className="space-y-1">
            <div className="small-caps-label">{t('worklog.q4GraphAdditions')}</div>
            {Array.isArray(data.graph_additions) && data.graph_additions.length > 0 ? (
              <div className="flex flex-wrap gap-1.5">
                {data.graph_additions.map((item, idx) => (
                  <button
                    key={`${item.ref || idx}-${idx}`}
                    type="button"
                    onClick={() => onOpenCitation && item.ref && onOpenCitation(item.ref)}
                    className="px-2 py-0.5 rounded bg-[var(--raised)] border border-[var(--hairline)] text-[11.5px] font-mono-code text-[var(--text-1)] hover:border-[var(--accent)] hover:text-[var(--accent)] cursor-pointer"
                  >
                    + {item.ref}
                  </button>
                ))}
              </div>
            ) : (
              <p className="text-[var(--text-3)]">{t('worklog.q4NoAdditions')}</p>
            )}
          </div>

          <div className="space-y-1">
            <div className="small-caps-label">{t('worklog.q4NormRanking')}</div>
            {Array.isArray(data.norm_ranking || data.conflicts) &&
            (data.norm_ranking || data.conflicts).length > 0 ? (
              <ul className="space-y-1">
                {(data.norm_ranking || data.conflicts).slice(0, 5).map((pair, idx) => (
                  <li
                    key={`${pair.higher_ref}-${pair.lower_ref}-${idx}`}
                    className="px-2 py-1 rounded bg-[var(--raised)] border border-[var(--hairline)] text-[11.5px] text-[var(--text-2)]"
                  >
                    <button
                      type="button"
                      onClick={() => onOpenCitation && onOpenCitation(pair.higher_ref)}
                      className="font-mono-code font-semibold text-[var(--text-1)] hover:text-[var(--accent)] cursor-pointer"
                    >
                      {pair.higher_ref}
                    </button>
                    <span className="mx-1.5 text-[var(--text-3)]">&gt;</span>
                    <button
                      type="button"
                      onClick={() => onOpenCitation && onOpenCitation(pair.lower_ref)}
                      className="font-mono-code text-[var(--text-2)] hover:text-[var(--accent)] cursor-pointer"
                    >
                      {pair.lower_ref}
                    </button>
                    {pair.reason && (
                      <span className="ms-1.5 text-[11px] text-[var(--text-3)]">
                        — {pair.reason}
                      </span>
                    )}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-[var(--text-3)]">{t('worklog.q4NoNormPairs')}</p>
            )}
          </div>
        </div>
      )}

      {/* Compact stage data fallback summary */}
      {Object.keys(data).length > 0 && stage.id !== 'Q3' && (
        <details className="pt-1 border-t border-[var(--hairline)] text-[11.5px] text-[var(--text-3)]">
          <summary className="cursor-pointer hover:text-[var(--text-1)]">
            {t('worklog.rawStageData')}
          </summary>
          <pre className="mt-1.5 p-2 rounded bg-[var(--raised)] border border-[var(--hairline)] font-mono-code text-[11px] overflow-x-auto text-[var(--text-2)]">
            {JSON.stringify(data, null, 2)}
          </pre>
        </details>
      )}
    </div>
  )
}
