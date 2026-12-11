import { useState, useRef } from 'react'
import { Icon } from '../primitives/Icons'
import { RankDot, EntityChip, LoadingState } from '../primitives/Primitives'
import { useLocale, detectPersonalData, detectYearInQuestion } from '../../i18n'
import { useDismissableLayer } from '../../common/useDismissableLayer'

const MAX_QUESTION_LENGTH = 2000

// @feature F6.1  Composer - rounded composer with :focus-within halo, + attach/cite menu, Date chip, and Send/Stop button (Sec. 1.1, Sec. 1.6, Sec. 4.5)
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
  replyLanguage = null,
  onReplyLanguageChange = null,
  retrievalOnly = false,
  disabled = false,
  disabledReason = '',
  validationError = null,
  onClearValidationError,
  corpusTexts = [],
  onOpenPage,
  routeKey,
}) {
  const { t, pick, formatText } = useLocale()
  const [showPlusMenu, setShowPlusMenu] = useState(false)
  const [showDatePopover, setShowDatePopover] = useState(false)
  const [showAtMenu, setShowAtMenu] = useState(false)
  const [showSlashMenu, setShowSlashMenu] = useState(false)
  const [dismissedPii, setDismissedPii] = useState(false)
  const [customYearInput, setCustomYearInput] = useState('1993')
  const [dateError, setDateError] = useState('')

  const textareaRef = useRef(null)
  const plusBtnRef = useRef(null)
  const plusMenuRef = useRef(null)
  const dateBtnRef = useRef(null)
  const datePopRef = useRef(null)
  const atMenuRef = useRef(null)
  const slashMenuRef = useRef(null)

  useDismissableLayer({
    open: showPlusMenu,
    onDismiss: () => setShowPlusMenu(false),
    layerRef: plusMenuRef,
    triggerRef: plusBtnRef,
    routeKey,
  })

  useDismissableLayer({
    open: showDatePopover,
    onDismiss: () => setShowDatePopover(false),
    layerRef: datePopRef,
    triggerRef: dateBtnRef,
    routeKey,
  })

  useDismissableLayer({
    open: showAtMenu,
    onDismiss: () => setShowAtMenu(false),
    layerRef: atMenuRef,
    triggerRef: textareaRef,
    routeKey,
  })

  useDismissableLayer({
    open: showSlashMenu,
    onDismiss: () => setShowSlashMenu(false),
    layerRef: slashMenuRef,
    triggerRef: textareaRef,
    routeKey,
  })

  const hasPii = detectPersonalData(value) && !dismissedPii
  const charCount = (value || '').length
  const charRatio = charCount / MAX_QUESTION_LENGTH
  const isOverLimit = charCount > MAX_QUESTION_LENGTH

  const isDefaultToday =
    !retainedDate ||
    retainedDate === 'today' ||
    retainedDate === "aujourd'hui"

  const displayDateValue = isDefaultToday
    ? t('composer.dateToday')
    : formatText(pick(retainedDate))

  const handleTextChange = (e) => {
    const val = e.target.value
    onChange(val)
    if (validationError && onClearValidationError) {
      onClearValidationError()
    }

    const yrInfo = detectYearInQuestion(val)
    if (yrInfo && !yrInfo.invalidFuture && !yrInfo.before1962) {
      onDateChange(`${yrInfo.year}`)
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
    const shortTitle = formatText(pick(textObj.title || textObj.short_title || textObj.ref_key))
    const cleaned = value.replace(/@$/, '')
    onChange(cleaned)
    onScopeChange(shortTitle)
    setShowAtMenu(false)
    textareaRef.current?.focus()
  }

  const triggerSlashAction = (action) => {
    const cleaned = value.replace(/\/$/, '')
    onChange(cleaned)
    setShowSlashMenu(false)
    if (action === '/date') setShowDatePopover(true)
    if (action === '/graph' && onOpenPage) onOpenPage('graphe')
    if (action === '/compare' && onOpenPage) onOpenPage('bibliotheque')
  }

  const applyCustomYear = () => {
    const raw = (customYearInput || '').trim()
    const currentYear = new Date().getFullYear()
    if (/^\d{4}-\d{2}-\d{2}$/.test(raw)) {
      const yr = parseInt(raw.slice(0, 4), 10)
      const parsed = Date.parse(raw)
      if (Number.isNaN(parsed) || yr < 1962) {
        setDateError(t('composer.dateErrBefore'))
        return
      }
      if (yr > currentYear) {
        setDateError(t('composer.dateErrFuture'))
        return
      }
      setDateError('')
      onDateChange(raw)
      setShowDatePopover(false)
      return
    }
    if (/^\d{4}$/.test(raw)) {
      const yr = parseInt(raw, 10)
      if (yr < 1962) {
        setDateError(t('composer.dateErrBefore'))
        return
      }
      if (yr > currentYear) {
        setDateError(t('composer.dateErrFuture'))
        return
      }
      setDateError('')
      onDateChange(`${yr}-01-01`)
      setShowDatePopover(false)
      return
    }
    setDateError(t('composer.dateErrFormat'))
  }

  return (
    <div className="w-full space-y-2 relative">
      {/* Inline E23 validation error banner */}
      {validationError && (
        <div
          role="alert"
          className="rounded-[10px] bg-[var(--rouille-wash)] border border-[var(--rouille-border)] px-3.5 py-2 flex items-center justify-between gap-3 text-[13px] text-[var(--rouille)]"
        >
          <div className="flex items-center gap-2 min-w-0">
            <Icon name="warning" size={16} />
            <span className="font-medium shrink-0">{t('composer.validationErrorTitle')}:</span>
            <span className="truncate">{validationError}</span>
          </div>
          {onClearValidationError && (
            <button
              type="button"
              onClick={onClearValidationError}
              className="text-[12px] underline cursor-pointer shrink-0"
            >
              {t('composer.closeWarning')}
            </button>
          )}
        </div>
      )}

      {/* Gentle personal-data warning callout (E22) */}
      {hasPii && (
        <div className="rounded-[10px] bg-[var(--ambre-wash)] border border-[var(--ambre-border)] px-3.5 py-2 flex items-center justify-between gap-3 text-[13px] text-[var(--ambre)]">
          <div className="flex items-center gap-2 min-w-0">
            <Icon name="warning" size={16} />
            <span>{t('warning.personalData')}</span>
          </div>
          <button
            type="button"
            onClick={() => setDismissedPii(true)}
            className="text-[12px] underline cursor-pointer shrink-0"
          >
            {t('composer.closeWarning')}
          </button>
        </div>
      )}

      {/* Floating @ mention menu */}
      {showAtMenu && (
        <div
          ref={atMenuRef}
          className="absolute bottom-full start-4 mb-2 z-40 w-72 rounded-[10px] bg-[var(--raised)] border border-[var(--hairline)] p-1.5 space-y-0.5 max-h-64 overflow-y-auto juri-scroll"
          style={{ boxShadow: 'var(--float-shadow)' }}
        >
          <div className="px-2 py-1 small-caps-label">{t('composer.citeMenuTitle')}</div>
          {corpusTexts.length === 0 ? (
            <div className="px-2.5 py-2 text-[12.5px] text-[var(--text-3)]">
              {t('composer.emptyScopeTexts')}
            </div>
          ) : (
            corpusTexts.map((txt) => (
              <button
                key={txt.ref_key || txt.id}
                type="button"
                onClick={() => insertAtMention(txt)}
                className="w-full flex items-center justify-between gap-2 px-2.5 py-1.5 rounded-[7px] text-[13px] text-[var(--text-1)] hover:bg-[var(--hover-wash)] text-start cursor-pointer"
              >
                <span className="flex items-center gap-2 truncate min-w-0">
                  <RankDot rank={txt.norm_rank ?? txt.rank ?? 2} />
                  <span className="truncate">
                    {formatText(pick(txt.title || txt.short_title || txt.ref_key))}
                  </span>
                </span>
                <span className="text-[11px] text-[var(--text-3)] shrink-0">
                  {formatText(pick(txt.kind))}
                </span>
              </button>
            ))
          )}
        </div>
      )}

      {/* Floating / slash actions menu */}
      {showSlashMenu && (
        <div
          ref={slashMenuRef}
          className="absolute bottom-full start-4 mb-2 z-40 w-72 rounded-[10px] bg-[var(--raised)] border border-[var(--hairline)] p-1.5 space-y-0.5"
          style={{ boxShadow: 'var(--float-shadow)' }}
        >
          <div className="px-2 py-1 small-caps-label">{t('composer.slashMenuTitle')}</div>
          {[
            { cmd: '/date', label: t('composer.slashDate') },
            { cmd: '/graph', label: t('composer.slashGraph') },
            { cmd: '/compare', label: t('composer.slashCompare') },
          ].map((act) => (
            <button
              key={act.cmd}
              type="button"
              onClick={() => triggerSlashAction(act.cmd)}
              className="w-full flex items-center justify-between gap-2 px-2.5 py-1.5 rounded-[7px] text-[13px] text-[var(--text-1)] hover:bg-[var(--hover-wash)] text-start cursor-pointer"
            >
              <span className="font-mono-code text-[12px] text-[var(--accent)]">{act.cmd}</span>
              <span className="truncate text-[var(--text-2)]">{act.label}</span>
            </button>
          ))}
        </div>
      )}

      {/* Main Composer Container (Sec. 1.1, Sec. 2, Sec. 4.5): white rounded container with hairline border, soft shadow, and :focus-within halo */}
      <div
        className={`rounded-[20px] bg-[var(--raised)] px-4 pt-3.5 pb-3 composer-focus ${
          disabled ? 'opacity-60 pointer-events-none' : ''
        }`}
      >
        <textarea
          ref={textareaRef}
          rows={2}
          dir="auto"
          disabled={disabled}
          value={value}
          onChange={handleTextChange}
          onKeyDown={handleKeyDown}
          placeholder={disabled ? disabledReason : t('composer.placeholder')}
          aria-label={t('composer.aria')}
          className="w-full resize-none bg-transparent border-0 text-[15px] leading-[23px] text-[var(--text-1)] placeholder:text-[var(--text-3)] juri-scroll max-h-44"
        />

        {/* Bottom controls row: ONLY "+" menu, Date chip, optional scope chip, and Send/Stop (Sec. 1.6, Sec. 4.5) */}
        <div className="mt-2.5 pt-1.5 flex items-center justify-between gap-2 flex-wrap">
          <div className="flex items-center gap-2 flex-wrap relative">
            {/* "+" button -> menu */}
            <div className="relative">
              <button
                ref={plusBtnRef}
                type="button"
                onClick={() => {
                  setShowPlusMenu((v) => !v)
                  setShowDatePopover(false)
                }}
                aria-label={t('composer.addParamAria')}
                aria-expanded={showPlusMenu}
                className="btn-secondary w-8 h-8 rounded-full flex items-center justify-center cursor-pointer"
              >
                <Icon name="plus" size={15} />
              </button>

              {showPlusMenu && (
                <div
                  ref={plusMenuRef}
                  className="absolute bottom-full start-0 mb-2 z-40 w-60 rounded-[10px] bg-[var(--raised)] border border-[var(--hairline)] p-1.5 space-y-0.5"
                  style={{ boxShadow: 'var(--float-shadow)' }}
                >
                  <button
                    type="button"
                    onClick={() => {
                      setShowPlusMenu(false)
                      setShowDatePopover(true)
                    }}
                    className="w-full flex items-center gap-2 px-2.5 py-1.5 rounded-[7px] text-[13px] text-[var(--text-1)] hover:bg-[var(--hover-wash)] text-start cursor-pointer"
                  >
                    <Icon name="time-machine" size={15} />
                    <span>{t('composer.setDate')}</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setShowPlusMenu(false)
                      if (corpusTexts.length === 1) {
                        const only = corpusTexts[0]
                        onScopeChange(
                          formatText(pick(only.title || only.short_title || only.ref_key))
                        )
                      } else {
                        setShowAtMenu(true)
                      }
                    }}
                    className="w-full flex items-center gap-2 px-2.5 py-1.5 rounded-[7px] text-[13px] text-[var(--text-1)] hover:bg-[var(--hover-wash)] text-start cursor-pointer"
                  >
                    <Icon name="library" size={15} />
                    <span>{t('composer.limitText')}</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setShowPlusMenu(false)
                      setShowAtMenu(true)
                    }}
                    className="w-full flex items-center gap-2 px-2.5 py-1.5 rounded-[7px] text-[13px] text-[var(--text-1)] hover:bg-[var(--hover-wash)] text-start cursor-pointer"
                  >
                    <Icon name="citation" size={15} />
                    <span>{t('composer.citeArticle')}</span>
                  </button>
                </div>
              )}
            </div>

            {/* Date chip */}
            <div className="relative">
              <div
                className={`inline-flex items-center gap-1.5 h-8 px-3 rounded-full text-[12.5px] border transition-colors ${
                  !isDefaultToday
                    ? 'bg-[var(--accent-wash)] text-[var(--accent)] border-[var(--accent-border)] font-medium'
                    : 'bg-[var(--sunken)] text-[var(--text-2)] border-[var(--hairline)] hover:text-[var(--text-1)]'
                }`}
              >
                <button
                  ref={dateBtnRef}
                  type="button"
                  onClick={() => {
                    setShowDatePopover((v) => !v)
                    setShowPlusMenu(false)
                  }}
                  aria-expanded={showDatePopover}
                  className="inline-flex items-center gap-1.5 cursor-pointer"
                >
                  <Icon name="time-machine" size={14} />
                  <span>{t('composer.dateChip', { date: displayDateValue })}</span>
                </button>
                {!isDefaultToday && (
                  <button
                    type="button"
                    onClick={() => onDateChange('today')}
                    aria-label={t('composer.resetDateAria')}
                    className="ms-1 hover:opacity-75 cursor-pointer"
                  >
                    ×
                  </button>
                )}
              </div>

              {/* Date scrubber popover with E18 inline validation */}
              {showDatePopover && (
                <div
                  ref={datePopRef}
                  className="absolute bottom-full start-0 mb-2 z-40 w-76 rounded-[10px] bg-[var(--raised)] border border-[var(--hairline)] p-3.5 space-y-3"
                  style={{ boxShadow: 'var(--float-shadow)' }}
                >
                  <div className="flex items-center justify-between">
                    <span className="small-caps-label">{t('composer.datePopoverTitle')}</span>
                    <button
                      type="button"
                      onClick={() => {
                        onDateChange('today')
                        setDateError('')
                        setShowDatePopover(false)
                      }}
                      className="text-[12px] text-[var(--accent)] hover:underline cursor-pointer"
                    >
                      {t('composer.todayBtn')}
                    </button>
                  </div>

                  {/* Quick historical reference boundaries */}
                  <div className="flex items-center gap-1.5 flex-wrap">
                    {[
                      { label: '1990-04-25', val: '1990-04-25' },
                      { label: '1993-03-12', val: '1993-03-12' },
                      { label: '2004-07-01', val: '2004-07-01' },
                      { label: t('composer.todayBtn'), val: 'today' },
                    ].map((preset) => (
                      <button
                        key={preset.label}
                        type="button"
                        onClick={() => {
                          onDateChange(preset.val)
                          setDateError('')
                          setShowDatePopover(false)
                        }}
                        className="btn-secondary px-2.5 py-1 rounded-[6px] text-[12px] tabular-nums cursor-pointer"
                      >
                        {preset.label}
                      </button>
                    ))}
                  </div>

                  {/* Year / date scrubber input + E18 validation */}
                  <div className="space-y-1.5 pt-2 border-t border-[var(--hairline)]">
                    <label className="block text-[12px] text-[var(--text-2)]">
                      {t('composer.enterYearOrDateLabel')}
                    </label>
                    <div className="flex items-center gap-2">
                      <div className="input-shell rounded-[7px] bg-[var(--sunken)] px-2.5 py-1 w-32">
                        <input
                          type="text"
                          value={customYearInput}
                          onChange={(e) => setCustomYearInput(e.target.value)}
                          placeholder="1993-03-12"
                          className="w-full bg-transparent text-[13px] text-[var(--text-1)] tabular-nums"
                        />
                      </div>
                      <button
                        type="button"
                        onClick={applyCustomYear}
                        className="btn-primary h-8 px-3 rounded-[7px] text-[12.5px] font-medium cursor-pointer"
                      >
                        {t('composer.applyBtn')}
                      </button>
                    </div>

                    {dateError && (
                      <div className="text-[12px] text-[var(--rouille)] flex items-center gap-1.5 pt-1">
                        <Icon name="warning" size={13} />
                        <span>{dateError}</span>
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>

            {/* Scope chip (only when set) */}
            {scopeText && (
              <span className="inline-flex items-center gap-1.5 h-8 px-3 rounded-full bg-[var(--sunken)] border border-[var(--hairline)] text-[12.5px] text-[var(--text-1)]">
                <RankDot rank={2} />
                <span>{scopeText}</span>
                <button
                  type="button"
                  onClick={() => onScopeChange(null)}
                  className="ms-1 text-[var(--text-3)] hover:text-[var(--text-1)] cursor-pointer"
                  aria-label={t('composer.removeScopeAria')}
                >
                  ×
                </button>
              </span>
            )}

            {/* Reply language selector (B-001: maps to AskRequest.language) */}
            {onReplyLanguageChange && (
              <select
                aria-label={t('composer.replyLangAria')}
                value={replyLanguage || ''}
                onChange={(e) => onReplyLanguageChange(e.target.value || null)}
                className="h-8 px-2.5 rounded-full bg-[var(--sunken)] border border-[var(--hairline)] text-[12px] text-[var(--text-2)] hover:text-[var(--text-1)] cursor-pointer"
              >
                <option value="">{t('composer.replyLangAuto')}</option>
                <option value="fr">FR</option>
                <option value="ar">AR</option>
                <option value="en">EN</option>
              </select>
            )}
          </div>

          {/* Right side: optional E12 notice, character limit warning, Send/Stop button */}
          <div className="flex items-center gap-2.5 ms-auto">
            {retrievalOnly && (
              <span className="text-[12px] px-2.5 py-0.5 rounded-full bg-[var(--ambre-wash)] text-[var(--ambre)] border border-[var(--ambre-border)] font-medium">
                {t('composer.retrievalOnly')}
              </span>
            )}

            {charRatio >= 0.85 && (
              <span
                className={`text-[12px] tabular-nums ${
                  isOverLimit ? 'text-[var(--ambre)] font-medium' : 'text-[var(--text-3)]'
                }`}
              >
                {isOverLimit
                  ? t('composer.tooLong', { count: charCount, max: MAX_QUESTION_LENGTH })
                  : `${charCount}/${MAX_QUESTION_LENGTH}`}
              </span>
            )}

            {isRunning ? (
              <button
                type="button"
                onClick={onStop}
                aria-label={t('composer.stopAria')}
                className="btn-primary w-9 h-9 rounded-full flex items-center justify-center cursor-pointer"
              >
                <Icon name="stop" size={17} />
              </button>
            ) : (
              <button
                type="button"
                onClick={onSubmit}
                disabled={disabled || !value.trim() || isOverLimit}
                aria-label={t('composer.sendAria')}
                className="btn-primary send-btn w-9 h-9 rounded-full flex items-center justify-center cursor-pointer disabled:cursor-not-allowed"
              >
                <Icon name="send" size={17} />
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}

// @feature F6.1  AskSurface - clean empty state (heading, subtitle, composer, single 2x2 Try an example block) and unboxed agentic thread (Sec. 1.4, Sec. 4.5, Sec. 6.1)
// @tests   frontend/tests/AskSurface.test.jsx
// @demo    npm run dev
export function AskSurface({
  activeTurns = [],
  composerValue,
  onComposerChange,
  onSubmitQuestion,
  isRunning,
  pendingQuestion = null,
  onStopRunning,
  retainedDate,
  onDateChange,
  scopeText,
  onScopeChange,
  replyLanguage = null,
  onReplyLanguageChange = null,
  retrievalOnly,
  maintenanceMode,
  corpusEmptyMode,
  validationError = null,
  onClearValidationError,
  corpusTexts = [],
  demoQuestions = [],
  onSelectDemoTurn,
  onSelectDemoQuestion,
  onOpenPage,
  renderTurn,
  renderPending = null,
  transientErrorTurn = null,
  renderTransientError = null,
  onEditUserPrompt,
  routeKey,
}) {
  const { t, pick, formatText } = useLocale()
  const [showMoreExamples, setShowMoreExamples] = useState(false)

  /* System state: Maintenance (E24) */
  if (maintenanceMode) {
    return (
      <div className="flex-1 flex flex-col items-center justify-center px-6 py-16 text-center max-w-[680px] mx-auto">
        <Icon name="warning" size={32} className="text-[var(--rouille)] mb-4" />
        <h1 className="font-serif-law text-[28px] leading-[34px] text-[var(--text-1)] mb-2">
          {t('state.maintenanceTitle')}
        </h1>
        <p className="text-[14.5px] text-[var(--text-2)] mb-8">
          {t('state.maintenanceBody')}
        </p>
        <Composer
          value=""
          onChange={() => {}}
          onSubmit={() => {}}
          disabled
          disabledReason={t('state.maintenanceDisabled')}
          routeKey={routeKey}
        />
      </div>
    )
  }

  /* System state: Corpus empty / first run */
  if (corpusEmptyMode) {
    return (
      <div className="flex-1 flex flex-col items-center justify-center px-6 py-16 text-center max-w-[640px] mx-auto">
        <Icon name="library" size={32} className="text-[var(--text-3)] mb-4" />
        <h1 className="font-serif-law text-[30px] leading-[36px] text-[var(--text-1)] mb-2">
          {t('state.emptyCorpusTitle')}
        </h1>
        <p className="text-[14.5px] text-[var(--text-2)] mb-6">
          {t('state.emptyCorpusBody')}
        </p>
        <button
          type="button"
          onClick={() => onOpenPage && onOpenPage('collecte')}
          className="btn-primary h-10 px-5 rounded-[8px] text-[14px] font-medium inline-flex items-center gap-2 cursor-pointer"
        >
          <Icon name="collect" size={16} />
          <span>{t('state.openCollectCta')}</span>
        </button>
      </div>
    )
  }

  /* Empty state (Sec. 1.4, Sec. 4.5): Heading -> Subtitle -> Composer -> ONE quiet "Try an example" block (2x2 grid + More examples) */
  if (activeTurns.length === 0 && !(isRunning && pendingQuestion) && !transientErrorTurn) {
    const primaryExamples = demoQuestions.filter((dq) => dq.primary !== false).slice(0, 4)
    const extraExamples = demoQuestions.filter((dq) => dq.primary === false)
    const handlePickExample = (dq) => {
      if (onSelectDemoQuestion) {
        onSelectDemoQuestion(dq)
      } else if (onSelectDemoTurn) {
        onSelectDemoTurn(dq.turn_id)
      }
    }

    return (
      <div className="flex-1 flex flex-col items-center justify-center px-4 sm:px-6 py-10 max-w-[720px] w-full mx-auto">
        {/* 1. Heading (no section glyph above it per Sec. 1.4) */}
        <h1 className="font-serif-law text-[34px] sm:text-[40px] leading-[46px] text-[var(--text-1)] text-center mb-2">
          {t('empty.headline')}
        </h1>

        {/* 2. One-line subtitle */}
        <p className="text-[15px] text-[var(--text-2)] text-center mb-7 max-w-[560px]">
          {t('empty.subtitle')}
        </p>

        {/* 3. Composer */}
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
          replyLanguage={replyLanguage}
          onReplyLanguageChange={onReplyLanguageChange}
          retrievalOnly={retrievalOnly}
          validationError={validationError}
          onClearValidationError={onClearValidationError}
          corpusTexts={corpusTexts}
          onOpenPage={onOpenPage}
          routeKey={routeKey}
        />

        {/* 4. ONE quiet "Try an example" block (2x2 grid of 4 main shapes + More examples disclosure, Sec. 4.5) */}
        <div className="mt-6 w-full">
          <div className="flex items-center justify-between mb-2.5 px-1">
            <span className="small-caps-label">{t('empty.tryExample')}</span>
            {extraExamples.length > 0 && (
              <button
                type="button"
                onClick={() => setShowMoreExamples((v) => !v)}
                className="text-[12px] text-[var(--text-3)] hover:text-[var(--text-1)] inline-flex items-center gap-1 cursor-pointer"
              >
                <span>
                  {showMoreExamples ? t('empty.lessExamples') : t('empty.moreExamples')}
                </span>
                <Icon
                  name="chevron-down"
                  size={12}
                  className={`transition-transform ${showMoreExamples ? 'rotate-180' : ''}`}
                />
              </button>
            )}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
            {primaryExamples.map((dq) => (
              <button
                key={dq.id}
                type="button"
                onClick={() => handlePickExample(dq)}
                className="group text-start p-3 rounded-[10px] bg-transparent hover:bg-[var(--hover-wash)] border border-[var(--hairline)] transition-colors cursor-pointer flex flex-col justify-between gap-1"
              >
                <span className="text-[12px] font-medium text-[var(--text-2)] group-hover:text-[var(--text-1)] flex items-center justify-between gap-2">
                  <span>{formatText(pick(dq.label))}</span>
                  <span className="text-[var(--text-3)] group-hover:text-[var(--accent)]">→</span>
                </span>
                <span className="text-[13px] text-[var(--text-1)] line-clamp-1">
                  {formatText(pick(dq.prompt))}
                </span>
              </button>
            ))}
          </div>

          {showMoreExamples && extraExamples.length > 0 && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 mt-2">
              {extraExamples.map((dq) => (
                <button
                  key={dq.id}
                  type="button"
                  onClick={() => handlePickExample(dq)}
                  className="group text-start p-3 rounded-[10px] bg-transparent hover:bg-[var(--hover-wash)] border border-[var(--hairline)] transition-colors cursor-pointer flex flex-col justify-between gap-1"
                >
                  <span className="text-[12px] font-medium text-[var(--text-2)] group-hover:text-[var(--text-1)] flex items-center justify-between gap-2">
                    <span>{formatText(pick(dq.label))}</span>
                    <span className="text-[var(--text-3)] group-hover:text-[var(--accent)]">
                      →
                    </span>
                  </span>
                  <span className="text-[13px] text-[var(--text-1)] line-clamp-1">
                    {formatText(pick(dq.prompt))}
                  </span>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>
    )
  }

  /* Active thread (Sec. 6.1): User's question as a plain heading-weight block at top of run (NOT a right-aligned bubble), followed by work log and unboxed answer document */
  return (
    <div className="flex-1 flex flex-col max-w-[720px] w-full mx-auto px-4 sm:px-6 pt-6 pb-8">
      <div className="space-y-10 flex-1">
        {activeTurns.map((turn, idx) => {
          const promptText = formatText(pick(turn.user_prompt))
          const retainedStr = formatText(pick(turn.retained_date))
          const timeAgoStr = formatText(pick(turn.time_ago))

          return (
            <article
              key={`${turn.id}-${idx}`}
              id={`prompt-turn-${idx}`}
              className="space-y-4 scroll-mt-6"
            >
              {/* Plain heading-weight question block at top of run (Sec. 6.1) */}
              <header className="group/user pb-3 border-b border-[var(--hairline)] space-y-2">
                <h2
                  dir="auto"
                  className="font-serif-law text-[22px] sm:text-[24px] leading-[31px] font-medium text-[var(--text-1)]"
                >
                  {promptText}
                </h2>

                <div className="flex items-center justify-between gap-2 text-[12.5px] text-[var(--text-3)] flex-wrap">
                  <div className="flex items-center gap-2 flex-wrap">
                    {retainedStr && (
                      <EntityChip
                        variant="date"
                        label={t('thread.asOfChip', { date: retainedStr })}
                        onClick={() => onDateChange(retainedStr)}
                      />
                    )}
                    {timeAgoStr && <span>· {timeAgoStr}</span>}
                  </div>

                  <div className="opacity-0 group-hover/user:opacity-100 transition-opacity inline-flex items-center gap-2.5">
                    <button
                      type="button"
                      onClick={() => {
                        if (navigator?.clipboard?.writeText) {
                          navigator.clipboard.writeText(promptText)
                        }
                      }}
                      className="hover:text-[var(--text-1)] cursor-pointer"
                    >
                      {t('thread.copyPrompt')}
                    </button>
                    <button
                      type="button"
                      onClick={() => onEditUserPrompt && onEditUserPrompt(promptText)}
                      className="hover:text-[var(--accent)] cursor-pointer"
                    >
                      {t('thread.editPrompt')}
                    </button>
                  </div>
                </div>
              </header>

              {/* Agent Turn: inline work log + unboxed answer document */}
              <div>{renderTurn(turn, idx)}</div>
            </article>
          )
        })}

        {transientErrorTurn && renderTransientError && (
          <article className="space-y-4 scroll-mt-6" data-testid="transient-error-turn">
            <header className="pb-3 border-b border-[var(--hairline)] space-y-2">
              <h2
                dir="auto"
                className="font-serif-law text-[22px] sm:text-[24px] leading-[31px] font-medium text-[var(--text-1)]"
              >
                {transientErrorTurn.user_prompt}
              </h2>
            </header>
            <div>{renderTransientError(transientErrorTurn)}</div>
          </article>
        )}

        {isRunning && pendingQuestion && (
          <article className="space-y-4 scroll-mt-6" aria-busy="true" data-testid="pending-turn">
            <header className="pb-3 border-b border-[var(--hairline)] space-y-2">
              <h2
                dir="auto"
                className="font-serif-law text-[22px] sm:text-[24px] leading-[31px] font-medium text-[var(--text-1)]"
              >
                {pendingQuestion}
              </h2>
            </header>
            {renderPending ? renderPending() : <LoadingState label={t('state.answeringLoading')} />}
          </article>
        )}
      </div>

      {/* Sticky composer at bottom of thread with a soft gradient fade above it (Sec. 6.1) */}
      <div className="mt-10 sticky bottom-0 pt-5 bg-gradient-to-b from-transparent via-[var(--canvas)] to-[var(--canvas)]">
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
          replyLanguage={replyLanguage}
          onReplyLanguageChange={onReplyLanguageChange}
          retrievalOnly={retrievalOnly}
          validationError={validationError}
          onClearValidationError={onClearValidationError}
          corpusTexts={corpusTexts}
          onOpenPage={onOpenPage}
          routeKey={routeKey}
        />
      </div>
    </div>
  )
}
