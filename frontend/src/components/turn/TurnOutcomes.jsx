import { useState } from 'react'
import { Icon } from '../primitives/Icons'
import { RankDot, EntityChip, JuriCard } from '../primitives/Primitives'
import { useLocale } from '../../i18n'

// @feature F5.4  ClarificationCard - structured input card for missing facts (E17, never guesses)
// @tests   frontend/tests/TurnOutcomes.test.jsx
// @demo    npm run dev
export function ClarificationCard({ clarification, onSubmitClarification }) {
  const { t, pick, formatText } = useLocale()
  const [freeTextMode, setFreeTextMode] = useState(false)
  const [freeTextValue, setFreeTextValue] = useState('')
  const [fieldValues, setFieldValues] = useState(() => {
    const init = {}
    ;(clarification?.fields || []).forEach((f) => {
      init[f.id] = f.default || ''
    })
    return init
  })

  if (!clarification) return null

  const handleContinue = (e) => {
    e.preventDefault()
    if (onSubmitClarification) {
      onSubmitClarification(freeTextMode ? { freeText: freeTextValue } : fieldValues)
    }
  }

  return (
    <JuriCard
      icon="clarifying"
      label={t('clarify.cardLabel')}
      className="border-[var(--ardoise-border)]"
      footer={<span>{t('clarify.footer')}</span>}
    >
      <form onSubmit={handleContinue} className="space-y-4">
        <p className="text-[15px] leading-[23px] text-[var(--text-1)] font-medium">
          {formatText(pick(clarification.missing_sentence))}
        </p>

        {!freeTextMode ? (
          <div className="space-y-3">
            {(clarification.fields || []).map((field) => (
              <div key={field.id} className="space-y-1">
                <label className="block text-[13px] font-medium text-[var(--text-2)]">
                  {formatText(pick(field.label))}
                </label>

                {field.type === 'segmented' && (
                  <div className="inline-flex rounded-[8px] p-0.5 bg-[var(--sunken)] border border-[var(--hairline)] flex-wrap">
                    {(field.options || []).map((opt) => {
                      const active = fieldValues[field.id] === opt
                      return (
                        <button
                          key={opt}
                          type="button"
                          onClick={() =>
                            setFieldValues((prev) => ({ ...prev, [field.id]: opt }))
                          }
                          className={`px-3 py-1 rounded-[6px] text-[12.5px] transition-colors cursor-pointer ${
                            active
                              ? 'bg-[var(--raised)] text-[var(--text-1)] font-medium border border-[var(--hairline)]'
                              : 'text-[var(--text-2)] hover:text-[var(--text-1)]'
                          }`}
                        >
                          {opt}
                        </button>
                      )
                    })}
                  </div>
                )}

                {field.type === 'number' && (
                  <div className="input-shell w-48 rounded-[8px] bg-[var(--sunken)] px-3 py-1.5">
                    <input
                      type="text"
                      value={fieldValues[field.id] || ''}
                      onChange={(e) =>
                        setFieldValues((prev) => ({ ...prev, [field.id]: e.target.value }))
                      }
                      placeholder={field.placeholder || '‹n›'}
                      className="w-full bg-transparent text-[13.5px] text-[var(--text-1)] tabular-nums"
                    />
                  </div>
                )}

                {field.type === 'date' && (
                  <div className="input-shell w-48 rounded-[8px] bg-[var(--sunken)] px-3 py-1.5">
                    <input
                      type="date"
                      value={fieldValues[field.id] || '2022-01-15'}
                      onChange={(e) =>
                        setFieldValues((prev) => ({ ...prev, [field.id]: e.target.value }))
                      }
                      className="w-full bg-transparent text-[13.5px] text-[var(--text-1)] tabular-nums"
                    />
                  </div>
                )}
              </div>
            ))}
          </div>
        ) : (
          <div>
            <label className="block text-[13px] font-medium text-[var(--text-2)] mb-1">
              {t('clarify.freeTextLabel')}
            </label>
            <div className="input-shell rounded-[8px] bg-[var(--sunken)] p-2.5">
              <textarea
                rows={2}
                value={freeTextValue}
                onChange={(e) => setFreeTextValue(e.target.value)}
                placeholder={t('clarify.freeTextPlaceholder')}
                className="w-full bg-transparent text-[13.5px] text-[var(--text-1)] resize-none"
              />
            </div>
          </div>
        )}

        <div className="flex items-center justify-between gap-3 pt-2">
          <button
            type="button"
            onClick={() => setFreeTextMode((v) => !v)}
            className="text-[12.5px] text-[var(--text-2)] hover:text-[var(--text-1)] underline cursor-pointer"
          >
            {freeTextMode ? t('clarify.switchToGuided') : t('clarify.switchToFree')}
          </button>

          <button
            type="submit"
            className="btn-primary h-9 px-4 rounded-[8px] text-[13px] font-medium cursor-pointer"
          >
            {t('clarify.continueBtn')}
          </button>
        </div>
      </form>
    </JuriCard>
  )
}

// @feature F5.6  RefusalCard - dignified neutral refusal card with reason chip, closest articles with score bars, and suggestions (UC10)
// @tests   frontend/tests/TurnOutcomes.test.jsx
// @demo    npm run dev
export function RefusalCard({
  refusal,
  onOpenCitation,
  onReformulate,
  onSpecifyDate,
}) {
  const { t, pick, formatText } = useLocale()
  const reasonOptions = (refusal?.reason_options || []).map((r) => formatText(pick(r)))
  const [selectedIdx, setSelectedIdx] = useState(0)

  if (!refusal) return null

  return (
    <div className="rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-5 space-y-4">
      <div className="space-y-2">
        <div className="flex items-center justify-between flex-wrap gap-2">
          <div className="inline-flex items-center gap-2 text-[var(--text-2)]">
            <Icon name="refusal" size={18} />
            <span className="small-caps-label">{t('refusal.label')}</span>
          </div>

          <div className="flex items-center gap-1.5 flex-wrap">
            {reasonOptions.map((r, idx) => (
              <button
                key={r}
                type="button"
                onClick={() => setSelectedIdx(idx)}
                className={`px-2.5 py-0.5 rounded-full text-[11.5px] border cursor-pointer transition-colors ${
                  selectedIdx === idx
                    ? 'bg-[var(--selected)] text-[var(--text-1)] border-[var(--text-3)] font-medium'
                    : 'bg-transparent text-[var(--text-3)] border-[var(--hairline)] hover:text-[var(--text-2)]'
                }`}
              >
                {r}
              </button>
            ))}
          </div>
        </div>

        <h3 className="font-serif-law text-[22px] leading-[30px] text-[var(--text-1)]">
          {t('refusal.headline')}
        </h3>
      </div>

      {/* Closest articles with score bars vs refusal threshold */}
      <div className="space-y-2.5 pt-2 border-t border-[var(--hairline)]">
        <div className="flex items-center justify-between flex-wrap gap-2">
          <span className="small-caps-label">{t('refusal.closestTitle')}</span>
          <span className="text-[11.5px] text-[var(--text-3)] tabular-nums font-mono-code">
            {t('refusal.thresholdLabel')}
          </span>
        </div>

        <div className="space-y-2">
          {(refusal.closest_articles || []).map((art, i) => {
            const pct = Math.round((art.score || 0.25) * 100)
            const thresholdPct = Math.round((art.threshold || 0.58) * 100)
            return (
              <div
                key={i}
                className="p-3 rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)] space-y-1.5"
              >
                <div className="flex items-center justify-between gap-2 flex-wrap">
                  <div className="flex items-center gap-2 flex-wrap">
                    <RankDot rank={art.rank} />
                    <span className="font-medium text-[13px] text-[var(--text-1)]">
                      {formatText(pick(art.text_name))}
                    </span>
                    <EntityChip
                      variant="article"
                      label={art.article_num}
                      onClick={() => onOpenCitation && onOpenCitation(art.art_id)}
                    />
                    <span className="text-[11.5px] text-[var(--text-3)]">
                      {formatText(pick(art.version_badge))}
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="px-1.5 py-0.5 rounded bg-[var(--raised)] border border-[var(--hairline)] text-[10.5px] text-[var(--text-3)]">
                      {t('common.sourceTextFr')}
                    </span>
                    <span className="text-[11.5px] font-mono-code tabular-nums text-[var(--text-2)]">
                      {art.score} &lt; 0.58
                    </span>
                  </div>
                </div>

                <div className="relative h-1.5 w-full rounded-full bg-[var(--raised)] border border-[var(--hairline)] overflow-hidden">
                  <div
                    className="h-full bg-[var(--text-3)] rounded-full"
                    style={{ width: `${pct}%` }}
                  />
                  <div
                    className="absolute inset-y-0 w-[1.5px] bg-[var(--ambre)]"
                    style={{ insetInlineStart: `${thresholdPct}%` }}
                  />
                </div>

                <p className="font-serif-law text-[14px] text-[var(--text-2)]">
                  «&nbsp;{art.supporting_sentence}&nbsp;»
                </p>
              </div>
            )
          })}
        </div>
      </div>

      {/* Suggestion pills and closing honesty rule */}
      <div className="pt-3 border-t border-[var(--hairline)] flex items-center justify-between flex-wrap gap-3">
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={onReformulate}
            className="btn-secondary px-3 py-1.5 rounded-full text-[12.5px] cursor-pointer"
          >
            {t('refusal.reformulateBtn')}
          </button>
          <button
            type="button"
            onClick={onSpecifyDate}
            className="btn-secondary px-3 py-1.5 rounded-full text-[12.5px] inline-flex items-center gap-1.5 cursor-pointer"
          >
            <Icon name="time-machine" size={13} />
            <span>{t('refusal.specifyDateBtn')}</span>
          </button>
        </div>

        <span className="text-[12.5px] text-[var(--text-3)] italic">
          {t('refusal.footer')}
        </span>
      </div>
    </div>
  )
}

// @feature F4.3  RetrievalOnlyTurn - amber fallback listing retrieved articles when LLM quota is exhausted (E12)
// @tests   frontend/tests/TurnOutcomes.test.jsx
// @demo    npm run dev
export function RetrievalOnlyTurn({ articles = [], onOpenCitation, onRetry }) {
  const { t, pick, formatText } = useLocale()

  return (
    <div className="space-y-3">
      <div className="rounded-[10px] bg-[var(--ambre-wash)] border border-[var(--ambre-border)] p-3.5 flex items-center justify-between flex-wrap gap-3">
        <div className="flex items-center gap-2.5 text-[var(--ambre)]">
          <Icon name="warning" size={17} />
          <span className="font-medium text-[14px]">{t('state.retrievalOnlyBanner')}</span>
        </div>
        {onRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="btn-secondary px-3 py-1 rounded-[7px] text-[12.5px] font-medium cursor-pointer"
          >
            {t('retrievalOnly.retryBtn')}
          </button>
        )}
      </div>

      <div className="space-y-2">
        {articles.map((art) => {
          const ver = art.versions?.[art.versions.length - 1]
          return (
            <div
              key={art.id}
              className="rounded-[10px] bg-[var(--raised)] border border-[var(--hairline)] p-3.5 space-y-1.5"
            >
              <div className="flex items-center justify-between gap-2 flex-wrap">
                <div className="flex items-center gap-2 flex-wrap">
                  <RankDot rank={art.rank} />
                  <span className="font-medium text-[13.5px] text-[var(--text-1)]">
                    {formatText(pick(art.text_short))}
                  </span>
                  <EntityChip
                    variant="article"
                    label={`art. ${art.number}`}
                    onClick={() => onOpenCitation && onOpenCitation(art.id)}
                  />
                  {ver && (
                    <span className="text-[11.5px] text-[var(--text-3)]">
                      {formatText(pick(ver.valid_from_display))} ·{' '}
                      {formatText(pick(ver.valid_to_display))}
                    </span>
                  )}
                </div>
                <button
                  type="button"
                  onClick={() => onOpenCitation && onOpenCitation(art.id)}
                  className="text-[12.5px] text-[var(--accent)] hover:underline cursor-pointer"
                >
                  {t('retrievalOnly.openArticle')}
                </button>
              </div>
              {ver && (
                <p className="font-serif-law text-[15px] leading-[24px] text-[var(--text-1)]">
                  «&nbsp;{ver.supporting_sentence}&nbsp;»
                </p>
              )}
            </div>
          )
        })}
      </div>
    </div>
  )
}
