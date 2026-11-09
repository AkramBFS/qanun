import { useState } from 'react'
import { Icon } from '../primitives/Icons'
import { RankDot, EntityChip, JuriCard } from '../primitives/Primitives'
import { formatFr, UI_STRINGS } from '../../i18n/fr'

// @feature F5.4  ClarificationCard - structured input card for missing facts (E17, never guesses)
// @tests   frontend/tests/TurnOutcomes.test.jsx
// @demo    npm run dev
export function ClarificationCard({ clarification, onSubmitClarification }) {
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
      label="PRÉCISION REQUISE POUR LE CALCUL (E17)"
      className="border-[var(--ardoise-border)]"
      footer={
        <span>
          Le moteur ne devine aucun fait non déclaré. Vos réponses complètent la fiche de règle.
        </span>
      }
    >
      <form onSubmit={handleContinue} className="space-y-4">
        <p className="text-[15.5px] leading-[24px] text-[var(--text-1)] font-medium">
          {formatFr(clarification.missing_sentence)}
        </p>

        {!freeTextMode ? (
          <div className="space-y-3">
            {(clarification.fields || []).map((field) => (
              <div key={field.id} className="space-y-1">
                <label className="block text-[13px] font-medium text-[var(--text-2)]">
                  {formatFr(field.label)}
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
                          className={`px-3 py-1 rounded-[6px] text-[13px] transition-colors cursor-pointer ${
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
                  <input
                    type="text"
                    value={fieldValues[field.id] || ''}
                    onChange={(e) =>
                      setFieldValues((prev) => ({ ...prev, [field.id]: e.target.value }))
                    }
                    placeholder={field.placeholder || '‹n›'}
                    className="w-48 h-9 px-3 rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)] text-[14px] text-[var(--text-1)] tabular-nums"
                  />
                )}

                {field.type === 'date' && (
                  <input
                    type="date"
                    value={fieldValues[field.id] || '2022-01-15'}
                    onChange={(e) =>
                      setFieldValues((prev) => ({ ...prev, [field.id]: e.target.value }))
                    }
                    className="w-48 h-9 px-3 rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)] text-[14px] text-[var(--text-1)] tabular-nums"
                  />
                )}
              </div>
            ))}
          </div>
        ) : (
          <div>
            <label className="block text-[13px] font-medium text-[var(--text-2)] mb-1">
              Précisez les faits en texte libre&nbsp;:
            </label>
            <textarea
              rows={2}
              value={freeTextValue}
              onChange={(e) => setFreeTextValue(e.target.value)}
              placeholder="Ex. : contrat ‹type›, ancienneté de ‹n› périodes…"
              className="w-full p-2.5 rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)] text-[14px] text-[var(--text-1)]"
            />
          </div>
        )}

        <div className="flex items-center justify-between gap-3 pt-2">
          <button
            type="button"
            onClick={() => setFreeTextMode((v) => !v)}
            className="text-[13px] text-[var(--text-2)] hover:text-[var(--text-1)] underline cursor-pointer"
          >
            {freeTextMode ? 'Revenir aux champs guidés' : 'Répondre en texte libre'}
          </button>

          <button
            type="submit"
            className="h-9 px-4 rounded-[8px] bg-[var(--text-1)] text-[var(--canvas)] text-[13.5px] font-medium hover:opacity-90 transition-opacity cursor-pointer"
          >
            Continuer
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
  const [selectedReason, setSelectedReason] = useState(
    refusal?.reason_chip || 'Hors périmètre'
  )
  if (!refusal) return null

  return (
    <div className="rounded-[16px] bg-[var(--raised)] border border-[var(--hairline)] p-6 space-y-5">
      {/* Header with [ ] glyph and serif headline (§10.2) */}
      <div className="space-y-2">
        <div className="flex items-center justify-between flex-wrap gap-2">
          <div className="inline-flex items-center gap-2 text-[var(--text-2)]">
            <Icon name="refusal" size={20} />
            <span className="small-caps-label">ABSTENTION VÉRIFIÉE (UC10)</span>
          </div>

          {/* Reason chip selector so reviewer can inspect all 3 refusal reasons */}
          <div className="flex items-center gap-1.5 flex-wrap">
            {(
              refusal.reason_options || [
                'Hors périmètre',
                'Aucun passage assez proche',
                'Vérification non concluante',
              ]
            ).map((r) => (
              <button
                key={r}
                type="button"
                onClick={() => setSelectedReason(r)}
                className={`px-2.5 py-0.5 rounded-full text-[12px] border cursor-pointer transition-colors ${
                  selectedReason === r
                    ? 'bg-[var(--sunken)] text-[var(--text-1)] border-[var(--text-3)] font-medium'
                    : 'bg-transparent text-[var(--text-3)] border-[var(--hairline)] hover:text-[var(--text-2)]'
                }`}
              >
                {r}
              </button>
            ))}
          </div>
        </div>

        <h3 className="font-serif-law text-[24px] leading-[32px] text-[var(--text-1)]">
          {formatFr(UI_STRINGS.refusalHeadline)}
        </h3>
      </div>

      {/* Closest articles with score bars vs refusal threshold */}
      <div className="space-y-2.5 pt-2 border-t border-[var(--hairline)]">
        <div className="flex items-center justify-between">
          <span className="small-caps-label">TEXTES LES PLUS PROCHES EXAMINÉS</span>
          <span className="text-[12px] text-[var(--text-3)] tabular-nums font-mono-code">
            Seuil minimal requis : 0,58
          </span>
        </div>

        <div className="space-y-2.5">
          {(refusal.closest_articles || []).map((art, i) => {
            const pct = Math.round((art.score || 0.25) * 100)
            const thresholdPct = Math.round((art.threshold || 0.58) * 100)
            return (
              <div
                key={i}
                className="p-3.5 rounded-[12px] bg-[var(--sunken)] border border-[var(--hairline)] space-y-2"
              >
                <div className="flex items-center justify-between gap-2 flex-wrap">
                  <div className="flex items-center gap-2">
                    <RankDot rank={art.rank} />
                    <span className="font-medium text-[13.5px] text-[var(--text-1)]">
                      {art.text_name}
                    </span>
                    <EntityChip
                      variant="article"
                      label={art.article_num}
                      onClick={() => onOpenCitation && onOpenCitation(art.art_id)}
                    />
                    <span className="text-[12px] text-[var(--text-3)]">
                      {formatFr(art.version_badge)}
                    </span>
                  </div>
                  <span className="text-[12px] font-mono-code tabular-nums text-[var(--text-2)]">
                    Score {String(art.score).replace('.', ',')} &lt; 0,58
                  </span>
                </div>

                {/* Score bar with threshold marker */}
                <div className="relative h-2 w-full rounded-full bg-[var(--raised)] border border-[var(--hairline)] overflow-hidden">
                  <div
                    className="h-full bg-[var(--text-3)] rounded-full"
                    style={{ width: `${pct}%` }}
                  />
                  <div
                    className="absolute inset-y-0 w-[1.5px] bg-[var(--ambre)]"
                    style={{ insetInlineStart: `${thresholdPct}%` }}
                    title="Seuil de refus : 0,58"
                  />
                </div>

                <p className="font-serif-law text-[14.5px] text-[var(--text-2)]">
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
            className="px-3 py-1.5 rounded-full bg-[var(--sunken)] hover:bg-[var(--hover-wash)] border border-[var(--hairline)] text-[13px] text-[var(--text-1)] cursor-pointer"
          >
            Reformuler la question
          </button>
          <button
            type="button"
            onClick={onSpecifyDate}
            className="px-3 py-1.5 rounded-full bg-[var(--sunken)] hover:bg-[var(--hover-wash)] border border-[var(--hairline)] text-[13px] text-[var(--text-1)] inline-flex items-center gap-1.5 cursor-pointer"
          >
            <Icon name="time-machine" size={14} />
            <span>Préciser une date</span>
          </button>
        </div>

        <span className="text-[13px] text-[var(--text-3)] italic">
          {formatFr(UI_STRINGS.refusalFooter)}
        </span>
      </div>
    </div>
  )
}

// @feature F4.3  RetrievalOnlyTurn - ambre fallback listing retrieved articles when LLM quota is exhausted (E12)
// @tests   frontend/tests/TurnOutcomes.test.jsx
// @demo    npm run dev
export function RetrievalOnlyTurn({ articles = [], onOpenCitation, onRetry }) {
  return (
    <div className="space-y-3">
      <div className="rounded-[12px] bg-[var(--ambre-wash)] border border-[var(--ambre-border)] p-4 flex items-center justify-between flex-wrap gap-3">
        <div className="flex items-center gap-2.5 text-[var(--ambre)]">
          <Icon name="warning" size={18} />
          <span className="font-medium text-[14.5px]">
            {formatFr(UI_STRINGS.retrievalOnlyBanner)}
          </span>
        </div>
        {onRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="px-3 py-1 rounded-[8px] bg-[var(--raised)] border border-[var(--ambre-border)] text-[13px] font-medium text-[var(--text-1)] hover:bg-[var(--hover-wash)] cursor-pointer"
          >
            Réessayer
          </button>
        )}
      </div>

      <div className="space-y-2.5">
        {articles.map((art) => {
          const ver = art.versions?.[art.versions.length - 1]
          return (
            <div
              key={art.id}
              className="rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-4 space-y-2"
            >
              <div className="flex items-center justify-between gap-2 flex-wrap">
                <div className="flex items-center gap-2">
                  <RankDot rank={art.rank} />
                  <span className="font-medium text-[14px] text-[var(--text-1)]">
                    {art.text_short}
                  </span>
                  <EntityChip
                    variant="article"
                    label={`art. ${art.number}`}
                    onClick={() => onOpenCitation && onOpenCitation(art.id)}
                  />
                  {ver && (
                    <span className="text-[12px] text-[var(--text-3)]">
                      version du {ver.valid_from_display} · {ver.valid_to_display}
                    </span>
                  )}
                </div>
                <button
                  type="button"
                  onClick={() => onOpenCitation && onOpenCitation(art.id)}
                  className="text-[13px] text-[var(--accent)] hover:underline cursor-pointer"
                >
                  Ouvrir l&apos;article →
                </button>
              </div>
              {ver && (
                <p className="font-serif-law text-[15.5px] leading-[25px] text-[var(--text-1)]">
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
