import { useState } from 'react'
import { Icon } from '../primitives/Icons'
import { RankDot, EntityChip, JuriCard } from '../primitives/Primitives'
import { useLocale, textDirection } from '../../i18n'
import { formatRefKeyLabel, parseArticleRef } from '../../api/client'

function formatArticleHeading(ref) {
  const parsed = parseArticleRef(ref)
  if (!parsed) {
    return { textLabel: ref || '', articleLabel: '' }
  }
  return {
    textLabel: formatRefKeyLabel(parsed.refKey),
    articleLabel: `art. ${parsed.number}`,
  }
}

// @feature F5.4  ClarificationCard - structured input card for missing facts (E17, never guesses)
// @tests   frontend/tests/TurnOutcomes.test.jsx
// @demo    npm run dev
export function ClarificationCard({
  language,
  clarification,
  clarificationQuestion,
  onSubmitClarification,
}) {
  /**
   * Render a clarification request (E17) from the backend when required calculation facts are missing.
   *
   * Example:
   *   <ClarificationCard clarificationQuestion="Quelle est votre ancienneté ?" onSubmitClarification={fn} />
   */
  const { t, pick, formatText } = useLocale()
  const [freeTextMode, setFreeTextMode] = useState(!clarification?.fields?.length)
  const [freeTextValue, setFreeTextValue] = useState('')
  const [fieldValues, setFieldValues] = useState(() => {
    const init = {}
    ;(clarification?.fields || []).forEach((f) => {
      init[f.id] = f.default || ''
    })
    return init
  })

  const questionText =
    clarificationQuestion || formatText(pick(clarification?.missing_sentence))
  if (!questionText && !clarification) return null

  const hasFields = Array.isArray(clarification?.fields) && clarification.fields.length > 0

  const handleContinue = (e) => {
    e.preventDefault()
    if (!onSubmitClarification) return
    if (freeTextMode || !hasFields) {
      if (!freeTextValue.trim()) return
      onSubmitClarification({ freeText: freeTextValue.trim() })
    } else {
      onSubmitClarification(fieldValues)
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
        <p
          dir={language ? textDirection(language) : 'auto'}
          lang={language || undefined}
          className="text-[15px] leading-[23px] text-[var(--text-1)] font-medium"
        >
          {questionText}
        </p>

        {!freeTextMode && hasFields ? (
          <div className="space-y-3">
            {clarification.fields.map((field) => (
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
                      placeholder={field.placeholder || ''}
                      className="w-full bg-transparent text-[13.5px] text-[var(--text-1)] tabular-nums"
                    />
                  </div>
                )}

                {field.type === 'date' && (
                  <div className="input-shell w-48 rounded-[8px] bg-[var(--sunken)] px-3 py-1.5">
                    <input
                      type="date"
                      value={fieldValues[field.id] || ''}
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
                dir="auto"
                value={freeTextValue}
                onChange={(e) => setFreeTextValue(e.target.value)}
                placeholder={t('clarify.replyPlaceholder')}
                className="w-full bg-transparent text-[13.5px] text-[var(--text-1)] resize-none"
              />
            </div>
          </div>
        )}

        <div className="flex items-center justify-between gap-3 pt-2">
          {hasFields ? (
            <button
              type="button"
              onClick={() => setFreeTextMode((v) => !v)}
              className="text-[12.5px] text-[var(--text-2)] hover:text-[var(--text-1)] underline cursor-pointer"
            >
              {freeTextMode ? t('clarify.switchToGuided') : t('clarify.switchToFree')}
            </button>
          ) : (
            <span />
          )}

          <button
            type="submit"
            disabled={(freeTextMode || !hasFields) && !freeTextValue.trim()}
            className="btn-primary h-9 px-4 rounded-[8px] text-[13px] font-medium cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {t('clarify.continueBtn')}
          </button>
        </div>
      </form>
    </JuriCard>
  )
}

// @feature F5.6  RefusalCard - dignified neutral refusal card with backend reason, closest articles, and suggestions (UC10)
// @tests   frontend/tests/TurnOutcomes.test.jsx
// @demo    npm run dev
export function RefusalCard({
  answer,
  refusal,
  onOpenCitation,
  onReformulate,
  onSpecifyDate,
}) {
  /**
   * Render a verified abstention (UC10) with backend refusal reason and closest candidate articles.
   *
   * Example:
   *   <RefusalCard answer={turn.rawAnswer} onOpenCitation={openCitation} />
   */
  const { t, pick, formatText } = useLocale()

  const isUnverified = answer?.refusal_reason === 'unverified'
  const reasonText =
    answer?.refusal_reason ||
    formatText(pick(refusal?.reason_options?.[0])) ||
    null
  const explanationText =
    answer?.explanation ||
    answer?.short_answer ||
    ''
  const closest = answer?.closest_articles || refusal?.closest_articles || []
  const headlineText =
    answer?.short_answer ||
    (isUnverified ? t('refusal.unverifiedHeadline') : t('refusal.headline'))
  const footerText = isUnverified ? t('refusal.unverifiedFooter') : t('refusal.footer')
  const answerLang = answer?.language || null
  const answerDir = answerLang ? textDirection(answerLang) : 'ltr'

  if (!answer && !refusal) return null

  return (
    <div className="rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-5 space-y-4">
      <div className="space-y-2">
        <div className="flex items-center justify-between flex-wrap gap-2">
          <div className="inline-flex items-center gap-2 text-[var(--text-2)]">
            <Icon name="refusal" size={18} />
            <span className="small-caps-label">{t('refusal.label')}</span>
          </div>

          {reasonText && (
            <span className="px-2.5 py-0.5 rounded-full text-[11.5px] border bg-[var(--selected)] text-[var(--text-1)] border-[var(--hairline)] font-medium">
              {t('refusal.reasonBadge', { reason: reasonText })}
            </span>
          )}
        </div>

        <h3
          dir={answer?.short_answer ? answerDir : undefined}
          lang={answer?.short_answer && answerLang ? answerLang : undefined}
          className="font-serif-law text-[22px] leading-[30px] text-[var(--text-1)]"
        >
          {headlineText}
        </h3>

        {explanationText && explanationText !== headlineText && (
          <p
            dir={answerDir}
            lang={answerLang || undefined}
            data-testid="refusal-explanation"
            className="text-[14px] leading-[22px] text-[var(--text-2)]"
          >
            {explanationText}
          </p>
        )}
      </div>

      {/* Closest examined articles returned by retrieval */}
      <div className="space-y-2.5 pt-2 border-t border-[var(--hairline)]">
        <div className="flex items-center justify-between flex-wrap gap-2">
          <span className="small-caps-label">{t('refusal.closestTitle')}</span>
        </div>

        {closest.length === 0 ? (
          <p className="text-[13px] text-[var(--text-3)] italic">
            {t('refusal.noClosest')}
          </p>
        ) : (
          <div className="space-y-2">
            {closest.map((art, i) => {
              const parsed = formatArticleHeading(art.ref)
              const textLabel = art.text_name
                ? formatText(pick(art.text_name))
                : parsed.textLabel
              const articleNum = art.article_num || parsed.articleLabel || art.ref
              const snippet = art.snippet || art.supporting_sentence || ''
              const scoreVal = typeof art.score === 'number' ? art.score.toFixed(3) : art.score
              const langBadge =
                art.language === 'ar'
                  ? 'AR'
                  : t('common.sourceTextFr')
              const artDir = textDirection(art.language || 'fr')

              return (
                <div
                  key={`${art.ref || art.art_id || i}-${art.version_id || i}`}
                  className="p-3 rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)] space-y-1.5"
                >
                  <div className="flex items-center justify-between gap-2 flex-wrap">
                    <div className="flex items-center gap-2 flex-wrap">
                      <RankDot rank={art.norm_rank ?? art.rank ?? 2} />
                      <bdi dir="ltr" className="font-medium text-[13px] text-[var(--text-1)]">
                        {textLabel}
                      </bdi>
                      <EntityChip
                        variant="article"
                        label={articleNum}
                        onClick={() =>
                          onOpenCitation && onOpenCitation(art.ref || art.art_id, art.version_id)
                        }
                      />
                      {art.heading_path && (
                        <span className="text-[11.5px] text-[var(--text-3)] truncate max-w-[260px]">
                          {art.heading_path}
                        </span>
                      )}
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="px-1.5 py-0.5 rounded bg-[var(--raised)] border border-[var(--hairline)] text-[10.5px] text-[var(--text-3)]">
                        {langBadge}
                      </span>
                      {scoreVal !== undefined && scoreVal !== null && (
                        <span className="text-[11.5px] font-mono-code tabular-nums text-[var(--text-2)]">
                          {t('refusal.scoreValue', { score: scoreVal })}
                        </span>
                      )}
                    </div>
                  </div>

                  {snippet && (
                    <p
                      dir={artDir}
                      lang={art.language || 'fr'}
                      className="font-serif-law text-[14px] text-[var(--text-2)]"
                    >
                      «&nbsp;{snippet}&nbsp;»
                    </p>
                  )}
                </div>
              )
            })}
          </div>
        )}
      </div>

      {/* Suggestion pills and closing honesty rule */}
      <div className="pt-3 border-t border-[var(--hairline)] flex items-center justify-between flex-wrap gap-3">
        <div className="flex items-center gap-2">
          {onReformulate && (
            <button
              type="button"
              onClick={onReformulate}
              className="btn-secondary px-3 py-1.5 rounded-full text-[12.5px] cursor-pointer"
            >
              {t('refusal.reformulateBtn')}
            </button>
          )}
          {onSpecifyDate && (
            <button
              type="button"
              onClick={onSpecifyDate}
              className="btn-secondary px-3 py-1.5 rounded-full text-[12.5px] inline-flex items-center gap-1.5 cursor-pointer"
            >
              <Icon name="time-machine" size={13} />
              <span>{t('refusal.specifyDateBtn')}</span>
            </button>
          )}
        </div>

        <span className="text-[12.5px] text-[var(--text-3)] italic">
          {footerText}
        </span>
      </div>
    </div>
  )
}

// @feature F4.3  RetrievalOnlyTurn - amber fallback listing retrieved articles when LLM quota is exhausted (E12)
// @tests   frontend/tests/TurnOutcomes.test.jsx
// @demo    npm run dev
export function RetrievalOnlyTurn({
  articles = [],
  language,
  explanation,
  onOpenCitation,
  onRetry,
}) {
  /**
   * Display raw retrieved articles without generative drafting when the backend enters E12 retrieval-only mode.
   *
   * Example:
   *   <RetrievalOnlyTurn articles={answer.retrieved} onOpenCitation={openCitation} onRetry={retryAsk} />
   */
  const { t, pick, formatText } = useLocale()
  const noticeDir = language ? textDirection(language) : 'ltr'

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

      {explanation && (
        <p
          dir={noticeDir}
          lang={language || undefined}
          data-testid="retrieval-only-explanation"
          className="text-[14px] leading-[22px] text-[var(--text-2)]"
        >
          {explanation}
        </p>
      )}

      {articles.length === 0 ? (
        <div className="rounded-[10px] bg-[var(--raised)] border border-[var(--hairline)] p-4 text-[13.5px] text-[var(--text-3)]">
          {t('retrievalOnly.empty')}
        </div>
      ) : (
        <div className="space-y-2">
          {articles.map((art, idx) => {
            const parsed = formatArticleHeading(art.ref)
            const textLabel = art.text_short
              ? formatText(pick(art.text_short))
              : parsed.textLabel
            const chipLabel = parsed.articleLabel || `art. ${art.number || ''}`
            const targetRef = art.ref || art.id
            const snippet = art.snippet || art.versions?.[art.versions.length - 1]?.supporting_sentence || ''
            const artDir = textDirection(art.language || 'fr')

            return (
              <div
                key={`${targetRef || idx}-${art.version_id || idx}`}
                className="rounded-[10px] bg-[var(--raised)] border border-[var(--hairline)] p-3.5 space-y-1.5"
              >
                <div className="flex items-center justify-between gap-2 flex-wrap">
                  <div className="flex items-center gap-2 flex-wrap">
                    <RankDot rank={art.norm_rank ?? art.rank ?? 2} />
                    <bdi dir="ltr" className="font-medium text-[13.5px] text-[var(--text-1)]">
                      {textLabel}
                    </bdi>
                    <EntityChip
                      variant="article"
                      label={chipLabel}
                      onClick={() => onOpenCitation && onOpenCitation(targetRef, art.version_id)}
                    />
                    {art.heading_path && (
                      <span className="text-[11.5px] text-[var(--text-3)]">
                        {art.heading_path}
                      </span>
                    )}
                    {Array.isArray(art.found_by) && art.found_by.length > 0 && (
                      <span className="text-[11px] font-mono-code text-[var(--text-3)]">
                        {art.found_by.join(' + ')}
                      </span>
                    )}
                  </div>
                  <button
                    type="button"
                    onClick={() => onOpenCitation && onOpenCitation(targetRef, art.version_id)}
                    className="text-[12.5px] text-[var(--accent)] hover:underline cursor-pointer"
                  >
                    {t('retrievalOnly.openArticle')}
                  </button>
                </div>
                {snippet && (
                  <p
                    dir={artDir}
                    lang={art.language || 'fr'}
                    className="font-serif-law text-[15px] leading-[24px] text-[var(--text-1)]"
                  >
                    «&nbsp;{snippet}&nbsp;»
                  </p>
                )}
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}

// @feature F6.1  UnsupportedLanguageCard - honest backend-driven E19 state card
// @tests   frontend/tests/TurnOutcomes.test.jsx
// @demo    npm run dev
export function UnsupportedLanguageCard({ detail, onReformulate }) {
  /**
   * Render E19 unsupported-language notice only when explicitly reported by the backend.
   *
   * Example:
   *   <UnsupportedLanguageCard detail={turn.errorMessage} onReformulate={focusComposer} />
   */
  const { t } = useLocale()
  return (
    <JuriCard
      icon="warning"
      label={t('state.unsupportedLangTitle')}
      className="border-[var(--ambre-border)]"
    >
      <div className="space-y-3">
        <p className="text-[14.5px] leading-[22px] text-[var(--text-1)]">
          {t('state.unsupportedLangBody')}
        </p>
        {detail && (
          <p className="text-[12.5px] text-[var(--text-2)] font-mono-code">{detail}</p>
        )}
        {onReformulate && (
          <button
            type="button"
            onClick={onReformulate}
            className="btn-secondary px-3 py-1.5 rounded-full text-[12.5px] cursor-pointer"
          >
            {t('refusal.reformulateBtn')}
          </button>
        )}
      </div>
    </JuriCard>
  )
}

// @feature F6.1  TurnErrorCard - recoverable API or network failure card for an Ask turn
// @tests   frontend/tests/TurnOutcomes.test.jsx
// @demo    npm run dev
export function TurnErrorCard({ message, onRetry }) {
  /**
   * Render a calm error state card with retry when POST /api/ask fails with 503 or network error.
   *
   * Example:
   *   <TurnErrorCard message="Database locked" onRetry={retryTurn} />
   */
  const { t } = useLocale()
  return (
    <JuriCard
      icon="warning"
      label={t('state.turnErrorTitle')}
      className="border-[var(--rouille-border)]"
    >
      <div className="space-y-3">
        <p className="text-[14px] text-[var(--text-2)]">{t('state.turnErrorBody')}</p>
        {message && (
          <p className="text-[12.5px] font-mono-code text-[var(--rouille)]">{message}</p>
        )}
        {onRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="btn-secondary px-3.5 py-1.5 rounded-[8px] text-[12.5px] font-medium cursor-pointer"
          >
            {t('state.retry')}
          </button>
        )}
      </div>
    </JuriCard>
  )
}
