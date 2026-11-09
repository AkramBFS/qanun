import { useState, useRef } from 'react'
import { Icon } from '../primitives/Icons'
import { RankDot, EntityChip } from '../primitives/Primitives'
import {
  formatFr,
  UI_STRINGS,
  detectPersonalData,
  detectUnsupportedLanguage,
  detectYearInQuestion,
} from '../../i18n/fr'

const MAX_QUESTION_LENGTH = 500

// @feature F6.1  Composer - 24px hero composer with @ mention, / actions, date scrubber popover, and E18/E19/E22/E23 states
// @tests   frontend/tests/Composer.test.jsx
// @demo    npm run dev
export function Composer({
  value,
  onChange,
  onSubmit,
  isRunning = false,
  onStop,
  retainedDate,
  onDateChange,
  scopeText,
  onScopeChange,
  underTheHood,
  onToggleUnderTheHood,
  retrievalOnly = false,
  disabled = false,
  disabledReason = '',
  corpusTexts = [],
  onOpenPage,
}) {
  const [showPlusMenu, setShowPlusMenu] = useState(false)
  const [showDatePopover, setShowDatePopover] = useState(false)
  const [showAtMenu, setShowAtMenu] = useState(false)
  const [showSlashMenu, setShowSlashMenu] = useState(false)
  const [dismissedPii, setDismissedPii] = useState(false)
  const [customYearInput, setCustomYearInput] = useState('1993')
  const [dateError, setDateError] = useState('')
  const textareaRef = useRef(null)

  const hasPii = detectPersonalData(value) && !dismissedPii
  const isUnsupportedLang = detectUnsupportedLanguage(value)
  const charCount = (value || '').length
  const charRatio = charCount / MAX_QUESTION_LENGTH
  const isOverLimit = charCount > MAX_QUESTION_LENGTH

  const handleTextChange = (e) => {
    const val = e.target.value
    onChange(val)

    const yrInfo = detectYearInQuestion(val)
    if (yrInfo && !yrInfo.invalidFuture && !yrInfo.before1962) {
      onDateChange(`${yrInfo.year} · détectée`)
    }

    const lastChar = val.slice(-1)
    if (lastChar === '@') {
      setShowAtMenu(true)
      setShowSlashMenu(false)
    } else if (lastChar === '/') {
      setShowSlashMenu(true)
      setShowAtMenu(false)
    } else {
      if (!val.includes('@')) setShowAtMenu(false)
      if (!val.includes('/')) setShowSlashMenu(false)
    }
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      if (!disabled && value.trim() && !isOverLimit) {
        onSubmit()
      }
    }
  }

  const insertAtMention = (textObj) => {
    const cleaned = value.replace(/@$/, '')
    onChange(`${cleaned}« ${textObj.short_title} » `)
    onScopeChange(textObj.short_title)
    setShowAtMenu(false)
    textareaRef.current?.focus()
  }

  const triggerSlashAction = (action) => {
    const cleaned = value.replace(/\/$/, '')
    onChange(cleaned)
    setShowSlashMenu(false)
    if (action === '/date') setShowDatePopover(true)
    if (action === '/cas') {
      onChange(
        "Pour un contrat ‹type› avec une ancienneté de ‹n› périodes et une rupture à l'initiative de ‹partie›, quel est le résultat calculé ?"
      )
    }
    if (action === '/graphe' && onOpenPage) onOpenPage('graphe')
    if (action === '/comparer' && onOpenPage) onOpenPage('bibliotheque')
    if (action === '/capot' && onToggleUnderTheHood) onToggleUnderTheHood()
  }

  const applyCustomYear = () => {
    const yr = parseInt(customYearInput, 10)
    if (Number.isNaN(yr) || yr < 1962) {
      setDateError('Date invalide : antérieure aux textes du corpus (E18).')
      return
    }
    if (yr > 2026) {
      setDateError("Date future non prise en charge : choisissez une date jusqu'à aujourd'hui (E18).")
      return
    }
    setDateError('')
    onDateChange(`12 mars ${yr}`)
    setShowDatePopover(false)
  }

  return (
    <div className="w-full space-y-2 relative">
      {/* Gentle personal-data warning callout (E22, §7.2) */}
      {hasPii && (
        <div className="rounded-[12px] bg-[var(--ambre-wash)] border border-[var(--ambre-border)] px-3.5 py-2.5 flex items-center justify-between gap-3 text-[13px] text-[var(--ambre)]">
          <div className="flex items-center gap-2">
            <Icon name="warning" size={16} />
            <span>{formatFr(UI_STRINGS.personalDataWarning)}</span>
          </div>
          <button
            type="button"
            onClick={() => setDismissedPii(true)}
            className="text-[12px] underline cursor-pointer shrink-0"
          >
            Fermer
          </button>
        </div>
      )}

      {/* Calm non-French notice (E19, §7.2) */}
      {isUnsupportedLang && (
        <div className="rounded-[12px] bg-[var(--sunken)] border border-[var(--hairline)] px-3.5 py-2 text-[13px] text-[var(--text-2)] flex items-center gap-2">
          <Icon name="section" size={15} />
          <span>{formatFr(UI_STRINGS.languageNotice)}</span>
        </div>
      )}

      {/* Floating @ mention menu */}
      {showAtMenu && (
        <div
          className="absolute bottom-full start-4 mb-2 z-40 w-72 rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-1.5 space-y-0.5"
          style={{ boxShadow: 'var(--float-shadow)' }}
        >
          <div className="px-2 py-1 small-caps-label">CITER UN TEXTE OU ARTICLE (@)</div>
          {corpusTexts.map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => insertAtMention(t)}
              className="w-full flex items-center justify-between gap-2 px-2.5 py-1.5 rounded-[8px] text-[13px] text-[var(--text-1)] hover:bg-[var(--hover-wash)] text-start cursor-pointer"
            >
              <span className="flex items-center gap-2 truncate">
                <RankDot rank={t.rank} />
                <span className="truncate">{t.short_title}</span>
              </span>
              <span className="text-[11px] text-[var(--text-3)]">{t.rank_label}</span>
            </button>
          ))}
        </div>
      )}

      {/* Floating / slash actions menu */}
      {showSlashMenu && (
        <div
          className="absolute bottom-full start-4 mb-2 z-40 w-72 rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-1.5 space-y-0.5"
          style={{ boxShadow: 'var(--float-shadow)' }}
        >
          <div className="px-2 py-1 small-caps-label">ACTIONS RAPIDES (/)</div>
          {[
            { cmd: '/date', label: 'Fixer une date de référence (Time Machine)' },
            { cmd: '/cas', label: 'Décrire un cas pratique guidé' },
            { cmd: '/graphe', label: 'Ouvrir le Graphe des textes' },
            { cmd: '/comparer', label: 'Comparer des versions dans la Bibliothèque' },
            { cmd: '/capot', label: 'Basculer le mode Sous le capot' },
          ].map((act) => (
            <button
              key={act.cmd}
              type="button"
              onClick={() => triggerSlashAction(act.cmd)}
              className="w-full flex items-center justify-between gap-2 px-2.5 py-1.5 rounded-[8px] text-[13px] text-[var(--text-1)] hover:bg-[var(--hover-wash)] text-start cursor-pointer"
            >
              <span className="font-mono-code text-[12px] text-[var(--accent)]">{act.cmd}</span>
              <span className="truncate text-[var(--text-2)]">{act.label}</span>
            </button>
          ))}
        </div>
      )}

      {/* Main Composer Container (24px radius, raised, 20px padding, §7.2) */}
      <div
        className={`rounded-[24px] bg-[var(--raised)] border border-[var(--hairline)] p-5 transition-all composer-focus ${
          disabled ? 'opacity-60 pointer-events-none' : ''
        }`}
      >
        <textarea
          ref={textareaRef}
          rows={2}
          disabled={disabled}
          value={value}
          onChange={handleTextChange}
          onKeyDown={handleKeyDown}
          placeholder={disabled ? disabledReason : UI_STRINGS.composerPlaceholder}
          aria-label="Votre question sur le droit du travail"
          className="w-full resize-none bg-transparent border-0 outline-none focus:outline-none text-[15px] leading-[23px] text-[var(--text-1)] placeholder:text-[var(--text-3)] juri-scroll max-h-44"
        />

        {/* Bottom controls row (§7.2) */}
        <div className="mt-3 pt-2 flex items-center justify-between gap-2 flex-wrap">
          <div className="flex items-center gap-2 flex-wrap relative">
            {/* "+" button -> menu */}
            <div className="relative">
              <button
                type="button"
                onClick={() => {
                  setShowPlusMenu((v) => !v)
                  setShowDatePopover(false)
                }}
                aria-label="Ajouter un paramètre ou citer un texte"
                className="w-8 h-8 rounded-full bg-[var(--sunken)] hover:bg-[var(--hover-wash)] border border-[var(--hairline)] flex items-center justify-center text-[var(--text-2)] hover:text-[var(--text-1)] cursor-pointer"
              >
                <Icon name="plus" size={16} />
              </button>

              {showPlusMenu && (
                <div
                  className="absolute bottom-full start-0 mb-2 z-40 w-64 rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-1.5 space-y-0.5"
                  style={{ boxShadow: 'var(--float-shadow)' }}
                >
                  <button
                    type="button"
                    onClick={() => {
                      setShowPlusMenu(false)
                      setShowDatePopover(true)
                    }}
                    className="w-full flex items-center gap-2 px-2.5 py-1.5 rounded-[8px] text-[13px] text-[var(--text-1)] hover:bg-[var(--hover-wash)] text-start cursor-pointer"
                  >
                    <Icon name="time-machine" size={15} />
                    <span>Fixer une date de référence</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setShowPlusMenu(false)
                      triggerSlashAction('/cas')
                    }}
                    className="w-full flex items-center gap-2 px-2.5 py-1.5 rounded-[8px] text-[13px] text-[var(--text-1)] hover:bg-[var(--hover-wash)] text-start cursor-pointer"
                  >
                    <Icon name="calculator" size={15} />
                    <span>Décrire un cas pratique (guidé)</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setShowPlusMenu(false)
                      onScopeChange('Loi 90-11 (FAKE)')
                    }}
                    className="w-full flex items-center gap-2 px-2.5 py-1.5 rounded-[8px] text-[13px] text-[var(--text-1)] hover:bg-[var(--hover-wash)] text-start cursor-pointer"
                  >
                    <Icon name="library" size={15} />
                    <span>Limiter à un texte (Loi 90-11)</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setShowPlusMenu(false)
                      setShowAtMenu(true)
                    }}
                    className="w-full flex items-center gap-2 px-2.5 py-1.5 rounded-[8px] text-[13px] text-[var(--text-1)] hover:bg-[var(--hover-wash)] text-start cursor-pointer"
                  >
                    <Icon name="section" size={15} />
                    <span>Citer un article (@)</span>
                  </button>
                </div>
              )}
            </div>

            {/* Date chip (Time Machine front door, §7.2) */}
            <div className="relative">
              <div
                className={`inline-flex items-center gap-1.5 h-8 px-3 rounded-full text-[12.5px] border transition-colors ${
                  retainedDate && retainedDate !== "aujourd'hui"
                    ? 'bg-[var(--accent-wash)] text-[var(--accent)] border-[var(--accent-border)] font-medium'
                    : 'bg-[var(--sunken)] text-[var(--text-2)] border-[var(--hairline)] hover:text-[var(--text-1)]'
                }`}
              >
                <button
                  type="button"
                  onClick={() => {
                    setShowDatePopover((v) => !v)
                    setShowPlusMenu(false)
                  }}
                  className="inline-flex items-center gap-1.5 cursor-pointer"
                >
                  <Icon name="time-machine" size={14} />
                  <span>{formatFr(`Date : ${retainedDate || "aujourd'hui"}`)}</span>
                </button>
                {retainedDate && retainedDate !== "aujourd'hui" && (
                  <button
                    type="button"
                    onClick={() => onDateChange("aujourd'hui")}
                    aria-label="Réinitialiser la date à aujourd'hui"
                    className="ms-1 hover:opacity-75 cursor-pointer"
                  >
                    ×
                  </button>
                )}
              </div>

              {/* Date scrubber popover with E18 inline validation */}
              {showDatePopover && (
                <div
                  className="absolute bottom-full start-0 mb-2 z-40 w-80 rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-3.5 space-y-3"
                  style={{ boxShadow: 'var(--float-shadow)' }}
                >
                  <div className="flex items-center justify-between">
                    <span className="small-caps-label">DATE DE RÉFÉRENCE (AS_OF)</span>
                    <button
                      type="button"
                      onClick={() => {
                        onDateChange("aujourd'hui")
                        setDateError('')
                        setShowDatePopover(false)
                      }}
                      className="text-[12px] text-[var(--accent)] hover:underline cursor-pointer"
                    >
                      Aujourd&apos;hui
                    </button>
                  </div>

                  {/* Quick historical version boundaries */}
                  <div className="flex items-center gap-1.5 flex-wrap">
                    {[
                      { label: '1990 (v1)', val: '25 avril 1990' },
                      { label: '1993 (v2)', val: '12 mars 1993' },
                      { label: '2004 (v3)', val: '1er juillet 2004' },
                      { label: "Aujourd'hui", val: "aujourd'hui" },
                    ].map((preset) => (
                      <button
                        key={preset.label}
                        type="button"
                        onClick={() => {
                          onDateChange(preset.val)
                          setDateError('')
                          setShowDatePopover(false)
                        }}
                        className="px-2.5 py-1 rounded-[6px] bg-[var(--sunken)] hover:bg-[var(--hover-wash)] border border-[var(--hairline)] text-[12px] text-[var(--text-1)] tabular-nums cursor-pointer"
                      >
                        {preset.label}
                      </button>
                    ))}
                  </div>

                  {/* Year scrubber input + E18 test triggers */}
                  <div className="space-y-1.5 pt-2 border-t border-[var(--hairline)]">
                    <label className="block text-[12px] text-[var(--text-2)]">
                      Saisir une année (ex. 1993, ou 2035 pour tester E18)&nbsp;:
                    </label>
                    <div className="flex items-center gap-2">
                      <input
                        type="text"
                        value={customYearInput}
                        onChange={(e) => setCustomYearInput(e.target.value)}
                        className="w-28 h-8 px-2.5 rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)] text-[13px] text-[var(--text-1)] tabular-nums"
                      />
                      <button
                        type="button"
                        onClick={applyCustomYear}
                        className="h-8 px-3 rounded-[8px] bg-[var(--text-1)] text-[var(--canvas)] text-[12.5px] font-medium cursor-pointer"
                      >
                        Appliquer
                      </button>
                    </div>

                    {dateError && (
                      <div className="text-[12px] text-[var(--rouille)] flex items-center gap-1.5 pt-1">
                        <Icon name="warning" size={13} />
                        <span>{formatFr(dateError)}</span>
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>

            {/* Scope chip (only when set, §7.2) */}
            {scopeText && (
              <span className="inline-flex items-center gap-1.5 h-8 px-3 rounded-full bg-[var(--sunken)] border border-[var(--hairline)] text-[12.5px] text-[var(--text-1)]">
                <RankDot rank={2} />
                <span>{scopeText}</span>
                <button
                  type="button"
                  onClick={() => onScopeChange(null)}
                  className="ms-1 text-[var(--text-3)] hover:text-[var(--text-1)] cursor-pointer"
                  aria-label="Retirer la limitation de texte"
                >
                  ×
                </button>
              </span>
            )}
          </div>

          {/* Right side: Engine label, Sous le capot toggle, Character ring, Send/Stop button */}
          <div className="flex items-center gap-2.5 ms-auto">
            {/* Validation E23 character limit ring */}
            {charRatio >= 0.85 && (
              <span
                className={`text-[12px] tabular-nums ${
                  isOverLimit ? 'text-[var(--ambre)] font-medium' : 'text-[var(--text-3)]'
                }`}
              >
                {isOverLimit
                  ? `Question trop longue (${charCount}/${MAX_QUESTION_LENGTH})`
                  : `${charCount}/${MAX_QUESTION_LENGTH}`}
              </span>
            )}

            {/* Engine label (§7.2) */}
            <span
              className={`text-[12.5px] px-2 py-0.5 rounded-full ${
                retrievalOnly
                  ? 'bg-[var(--ambre-wash)] text-[var(--ambre)] border border-[var(--ambre-border)] font-medium'
                  : 'text-[var(--text-3)]'
              }`}
            >
              {retrievalOnly ? 'Recherche seule' : 'Gemini · cache actif'}
            </span>

            {/* Sous le capot icon toggle */}
            <button
              type="button"
              onClick={onToggleUnderTheHood}
              aria-label="Basculer le mode Sous le capot"
              title="Sous le capot (afficher le détail des étapes Modèle / Code)"
              className={`w-8 h-8 rounded-full flex items-center justify-center border transition-colors cursor-pointer ${
                underTheHood
                  ? 'bg-[var(--accent-wash)] text-[var(--accent)] border-[var(--accent-border)]'
                  : 'bg-transparent text-[var(--text-3)] border-transparent hover:bg-[var(--hover-wash)] hover:text-[var(--text-1)]'
              }`}
            >
              <Icon name="under-hood" size={17} filled={underTheHood} />
            </button>

            {/* Send or Stop button (round 36px, monochrome fill, §7.2) */}
            {isRunning ? (
              <button
                type="button"
                onClick={onStop}
                aria-label="Arrêter l'exécution"
                className="w-9 h-9 rounded-full bg-[var(--text-1)] text-[var(--canvas)] flex items-center justify-center hover:opacity-90 cursor-pointer"
              >
                <Icon name="stop" size={18} />
              </button>
            ) : (
              <button
                type="button"
                onClick={onSubmit}
                disabled={disabled || !value.trim() || isOverLimit}
                aria-label="Envoyer la question"
                className="w-9 h-9 rounded-full bg-[var(--text-1)] text-[var(--canvas)] flex items-center justify-center transition-opacity disabled:opacity-40 cursor-pointer disabled:cursor-not-allowed"
              >
                <Icon name="send" size={18} />
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}

// @feature F6.1  AskSurface - empty state with « Que disent les textes ? » and scaffold pills, plus active conversation thread
// @tests   frontend/tests/AskSurface.test.jsx
// @demo    npm run dev
export function AskSurface({
  activeTurns = [],
  composerValue,
  onComposerChange,
  onSubmitQuestion,
  isRunning,
  onStopRunning,
  retainedDate,
  onDateChange,
  scopeText,
  onScopeChange,
  underTheHood,
  onToggleUnderTheHood,
  soutenanceMode,
  retrievalOnly,
  maintenanceMode,
  corpusEmptyMode,
  corpusStats,
  corpusTexts = [],
  demoQuestions = [],
  onSelectDemoTurn,
  onOpenPage,
  renderTurn,
  onEditUserPrompt,
}) {
  /* System state: Maintenance (E24, §10.4) */
  if (maintenanceMode) {
    return (
      <div className="flex-1 flex flex-col items-center justify-center px-6 py-16 text-center max-w-[680px] mx-auto">
        <Icon name="section" size={36} className="text-[var(--rouille)] mb-4" />
        <h1 className="font-serif-law text-[28px] leading-[34px] text-[var(--text-1)] mb-2">
          {formatFr(UI_STRINGS.maintenanceMessage)}
        </h1>
        <p className="text-[14.5px] text-[var(--text-2)] mb-8">
          Le fichier SQLite ou l&apos;index FTS5 est temporairement verrouillé ou absent (E24).
        </p>
        <Composer
          value=""
          onChange={() => {}}
          onSubmit={() => {}}
          disabled
          disabledReason="Maintenance en cours — la base ou l'index n'est pas disponible."
        />
      </div>
    )
  }

  /* System state: Corpus empty / first run (§10.4) */
  if (corpusEmptyMode) {
    return (
      <div className="flex-1 flex flex-col items-center justify-center px-6 py-16 text-center max-w-[640px] mx-auto">
        <Icon name="library" size={36} className="text-[var(--text-3)] mb-4" />
        <h1 className="font-serif-law text-[32px] leading-[38px] text-[var(--text-1)] mb-2">
          {formatFr(UI_STRINGS.emptyCorpusMessage)}
        </h1>
        <p className="text-[14.5px] text-[var(--text-2)] mb-6">
          Aucun texte officiel n&apos;est encore indexé dans la base locale. Lancez une collecte JORADP pour initialiser le corpus.
        </p>
        <button
          type="button"
          onClick={() => onOpenPage && onOpenPage('collecte')}
          className="h-10 px-5 rounded-[10px] bg-[var(--text-1)] text-[var(--canvas)] text-[14px] font-medium inline-flex items-center gap-2 cursor-pointer"
        >
          <Icon name="collect" size={16} />
          <span>Ouvrir l&apos;atelier Collecte →</span>
        </button>
      </div>
    )
  }

  /* Empty state (§7.1) when no turn is active */
  if (activeTurns.length === 0) {
    const scaffolds = [
      {
        label: 'Question directe',
        icon: 'section',
        action: () =>
          onComposerChange('Que prévoit ‹le texte› au sujet de ‹notion› ?'),
      },
      {
        label: 'Cas pratique',
        icon: 'calculator',
        action: () =>
          onComposerChange(
            "Pour un contrat ‹type› avec une ancienneté de ‹n› périodes et une rupture à l'initiative de ‹partie›, quel est le résultat calculé ?"
          ),
      },
      {
        label: 'À une date donnée',
        icon: 'time-machine',
        action: () => {
          onDateChange('12 mars 1993')
          onComposerChange(
            'Quelle était la règle applicable à ‹notion› en 1993 selon ‹le texte› ?'
          )
        },
      },
      {
        label: 'Comparer des versions',
        icon: 'redline',
        action: () => onOpenPage && onOpenPage('bibliotheque'),
      },
    ]

    return (
      <div className="flex-1 flex flex-col items-center justify-center px-4 sm:px-6 py-10 max-w-[760px] w-full mx-auto">
        {/* Static § mark 36px */}
        <div className="mb-3">
          <Icon name="section" size={36} />
        </div>

        {/* Serif headline 40px: « Que disent les textes ? » */}
        <h1 className="font-serif-law text-[34px] sm:text-[40px] leading-[46px] text-[var(--text-1)] text-center mb-2">
          {UI_STRINGS.emptyHeadline}
        </h1>

        <p className="text-[15px] text-[var(--text-2)] text-center mb-7 max-w-[540px]">
          {formatFr(UI_STRINGS.emptySubtitle)}
        </p>

        {/* Hero Composer */}
        <Composer
          value={composerValue}
          onChange={onComposerChange}
          onSubmit={onSubmitQuestion}
          isRunning={isRunning}
          onStop={onStopRunning}
          retainedDate={retainedDate}
          onDateChange={onDateChange}
          scopeText={scopeText}
          onScopeChange={onScopeChange}
          underTheHood={underTheHood}
          onToggleUnderTheHood={onToggleUnderTheHood}
          retrievalOnly={retrievalOnly}
          corpusTexts={corpusTexts}
          onOpenPage={onOpenPage}
        />

        {/* Row of 4 soft scaffold pills (§7.1) */}
        <div className="mt-4 flex items-center justify-center gap-2 flex-wrap">
          {scaffolds.map((s) => (
            <button
              key={s.label}
              type="button"
              onClick={s.action}
              className="inline-flex items-center gap-2 h-9 px-3.5 rounded-full bg-[var(--raised)] hover:bg-[var(--hover-wash)] border border-[var(--hairline)] text-[13px] text-[var(--text-1)] transition-colors cursor-pointer"
            >
              <Icon name={s.icon} size={15} className="text-[var(--text-2)]" />
              <span>{s.label}</span>
            </button>
          ))}
        </div>

        {/* Demo questions row (always accessible in Soutenance mode or as quick showcase) */}
        <div className="mt-5 w-full pt-4 border-t border-[var(--hairline)]">
          <div className="text-center small-caps-label mb-2.5">
            {soutenanceMode
              ? 'MODE SOUTENANCE · QUESTIONS DE DÉMONSTRATION EN UN CLIC'
              : 'SCÉNARIOS DE DÉMONSTRATION (FIXTURES FAKE)'}
          </div>
          <div className="flex items-center justify-center gap-1.5 flex-wrap">
            {demoQuestions.map((dq) => (
              <button
                key={dq.id}
                type="button"
                onClick={() => onSelectDemoTurn(dq.turn_id)}
                className="px-3 py-1 rounded-full bg-[var(--sunken)] hover:bg-[var(--hover-wash)] border border-[var(--hairline)] text-[12.5px] text-[var(--text-2)] hover:text-[var(--text-1)] transition-colors cursor-pointer"
              >
                {formatFr(dq.label)}
              </button>
            ))}
          </div>
        </div>

        {/* Single quiet corpus line in text-3 with hollow seal glyph (§7.1) */}
        <div className="mt-7 inline-flex items-center gap-1.5 text-[12.5px] text-[var(--text-3)] text-center">
          <Icon name="seal-verified" size={14} filled={false} />
          <span>
            {formatFr(
              `Corpus · ${corpusStats?.texts_count || '‹n›'} textes · ${
                corpusStats?.articles_count || '‹n›'
              } articles · ${
                corpusStats?.versions_count || '‹n›'
              } versions suivies · mis à jour le ${corpusStats?.last_updated || '‹date›'}`
            )}
          </span>
        </div>
      </div>
    )
  }

  /* Active conversation thread (§7.3 & §8) */
  return (
    <div className="flex-1 flex flex-col max-w-[760px] w-full mx-auto px-4 sm:px-6 pt-6 pb-8">
      <div className="space-y-8 flex-1">
        {activeTurns.map((turn, idx) => (
          <div
            key={`${turn.id}-${idx}`}
            id={`prompt-turn-${idx}`}
            className="space-y-5 scroll-mt-6"
          >
            {/* User message block (§7.3) */}
            <div className="flex flex-col items-end group/user">
              <div className="max-w-[80%] rounded-[16px] rounded-ee-[6px] bg-[var(--sunken)] border border-[var(--hairline)] px-4 py-3 text-[15px] leading-[23px] text-[var(--text-1)]">
                {formatFr(turn.user_prompt)}
              </div>

              {/* Retained date chip + detected question type pill beneath user message */}
              <div className="mt-1.5 flex items-center gap-2 text-[12.5px] text-[var(--text-3)] flex-wrap justify-end">
                {turn.retained_date && (
                  <EntityChip
                    variant="date"
                    label={`Date retenue : ${turn.retained_date}`}
                    onClick={() => onDateChange(turn.retained_date)}
                  />
                )}
                {turn.question_type && (
                  <span className="px-2 py-0.5 rounded-full bg-[var(--sunken)] border border-[var(--hairline)] text-[11.5px] text-[var(--text-2)]">
                    {turn.question_type}
                  </span>
                )}
                <span className="opacity-0 group-hover/user:opacity-100 transition-opacity inline-flex items-center gap-2 ms-1">
                  <span>{turn.time_ago}</span>
                  <button
                    type="button"
                    onClick={() => {
                      if (navigator?.clipboard?.writeText) {
                        navigator.clipboard.writeText(turn.user_prompt)
                      }
                    }}
                    className="hover:text-[var(--text-1)] cursor-pointer"
                  >
                    copier
                  </button>
                  <button
                    type="button"
                    onClick={() => onEditUserPrompt && onEditUserPrompt(turn.user_prompt)}
                    className="hover:text-[var(--accent)] cursor-pointer"
                  >
                    modifier
                  </button>
                </span>
              </div>
            </div>

            {/* Agent Turn (§8) */}
            <div>{renderTurn(turn, idx)}</div>
          </div>
        ))}
      </div>

      {/* Bottom docked composer in active thread */}
      <div className="mt-8 pt-4 sticky bottom-0 bg-[var(--canvas)]">
        <Composer
          value={composerValue}
          onChange={onComposerChange}
          onSubmit={onSubmitQuestion}
          isRunning={isRunning}
          onStop={onStopRunning}
          retainedDate={retainedDate}
          onDateChange={onDateChange}
          scopeText={scopeText}
          onScopeChange={onScopeChange}
          underTheHood={underTheHood}
          onToggleUnderTheHood={onToggleUnderTheHood}
          retrievalOnly={retrievalOnly}
          corpusTexts={corpusTexts}
          onOpenPage={onOpenPage}
        />
      </div>
    </div>
  )
}
