import { useState, useRef, useEffect } from 'react'
import { Icon } from './Icons'
import { useLocale } from '../../i18n'

// @feature F6.1  RankDot - renders norm-rank shape and colour cue (1..5, circular dashed)
// @tests   frontend/tests/Primitives.test.jsx
// @demo    npm run dev
export function RankDot({ rank = 2, className = '' }) {
  const { t } = useLocale()
  const rankNum = Number(rank) || 2
  if (rankNum === 1) {
    /* Constitution: double-ring dot */
    return (
      <span
        className={`inline-flex items-center justify-center w-3 h-3 rounded-full border border-[var(--rank-1)] ${className}`}
        title={t('rank.1.title')}
      >
        <span className="w-1.5 h-1.5 rounded-full bg-[var(--rank-1)]" />
      </span>
    )
  }
  if (rankNum === 5) {
    /* Circular: dashed ring, never filled */
    return (
      <span
        className={`inline-block w-2.5 h-2.5 rounded-full border border-dashed border-[var(--rank-5)] ${className}`}
        title={t('rank.5.title')}
      />
    )
  }
  const colorVar =
    rankNum === 2
      ? 'var(--rank-2)'
      : rankNum === 3
        ? 'var(--rank-3)'
        : 'var(--rank-4)'
  const sizeClass = rankNum === 4 ? 'w-2 h-2' : 'w-2.5 h-2.5'
  const titleKey = `rank.${rankNum}.title`
  return (
    <span
      className={`inline-block rounded-full ${sizeClass} ${className}`}
      style={{ backgroundColor: colorVar }}
      title={t(titleKey)}
    />
  )
}

// @feature F6.1  EntityChip - semantic 22px pill for texte, article, date, page, concept, resultat
// @tests   frontend/tests/Primitives.test.jsx
// @demo    npm run dev
export function EntityChip({
  variant = 'article',
  label,
  rank = 2,
  onClick,
  previewText,
  className = '',
}) {
  const { t, pick, formatText } = useLocale()
  const [hovered, setHovered] = useState(false)
  const timerRef = useRef(null)

  const handleEnter = () => {
    timerRef.current = setTimeout(() => setHovered(true), 150)
  }
  const handleLeave = () => {
    if (timerRef.current) clearTimeout(timerRef.current)
    setHovered(false)
  }

  const isResultat = variant === 'resultat'
  const isCirculaire = Number(rank) === 5
  const resolvedLabel = formatText(pick(label))

  return (
    <span
      className="relative inline-flex items-center align-baseline"
      onMouseEnter={handleEnter}
      onMouseLeave={handleLeave}
    >
      <button
        type="button"
        onClick={onClick}
        className={`btn-chip inline-flex items-center gap-1.5 h-[22px] px-2 rounded-[6px] text-[13px] leading-none transition-colors duration-120 cursor-pointer ${
          isResultat
            ? 'bg-[var(--accent-wash)] text-[var(--accent)] border border-[var(--accent-border)] tabular-nums font-medium'
            : `bg-[var(--sunken)] text-[var(--text-1)] hover:bg-[var(--hover-wash)] ${
                isCirculaire
                  ? 'border border-dashed border-[var(--rank-5)]'
                  : 'border border-[var(--hairline)]'
              }`
        } ${className}`}
      >
        {variant === 'texte' && <RankDot rank={rank} />}
        {variant === 'article' && <Icon name="citation" size={12} />}
        {variant === 'date' && <Icon name="time-machine" size={12} />}
        {variant === 'page' && <Icon name="source-page" size={12} />}
        {variant === 'concept' && <Icon name="graph" size={12} />}
        {variant === 'resultat' && <Icon name="calculator" size={12} />}
        <span className="truncate max-w-[240px]">{resolvedLabel}</span>
        {isCirculaire && variant === 'texte' && (
          <span className="text-[11px] text-[var(--text-3)] italic">
            · {t('chip.interpretation')}
          </span>
        )}
      </button>

      {hovered && previewText && (
        <span
          role="tooltip"
          className="absolute bottom-full start-0 mb-1.5 z-40 w-64 p-2.5 rounded-[10px] bg-[var(--raised)] border border-[var(--hairline)] text-[12.5px] text-[var(--text-2)] leading-snug pointer-events-none"
          style={{ boxShadow: 'var(--float-shadow)' }}
        >
          <span className="block font-serif-law text-[var(--text-1)]">
            {formatText(pick(previewText))}
          </span>
        </span>
      )}
    </span>
  )
}

// @feature F6.1  JuriCard - shared one-card anatomy (hairline border only, no static shadow)
// @tests   frontend/tests/Primitives.test.jsx
// @demo    npm run dev
export function JuriCard({
  icon = 'citation',
  label,
  actions,
  footer,
  dashed = false,
  sheet = false,
  children,
  className = '',
}) {
  const { pick, formatText } = useLocale()
  const resolvedLabel = label ? formatText(pick(label)) : ''

  return (
    <div
      className={`bg-[var(--raised)] ${
        dashed
          ? 'border border-dashed border-[var(--rank-5)]'
          : 'border border-[var(--hairline)]'
      } ${sheet ? 'rounded-[14px] p-6' : 'rounded-[10px] p-4'} ${className}`}
    >
      {(resolvedLabel || actions) && (
        <div className="flex items-center justify-between gap-2 mb-3">
          <div className="flex items-center gap-2 min-w-0">
            {icon && <Icon name={icon} size={16} className="text-[var(--text-2)]" />}
            {resolvedLabel && <span className="small-caps-label truncate">{resolvedLabel}</span>}
          </div>
          {actions && <div className="flex items-center gap-1.5 shrink-0">{actions}</div>}
        </div>
      )}
      <div>{children}</div>
      {footer && (
        <div className="mt-3 pt-2.5 border-t border-[var(--hairline)] text-[13px] text-[var(--text-3)] flex items-center justify-between gap-2 flex-wrap">
          {footer}
        </div>
      )}
    </div>
  )
}

// @feature F6.1  Callout - inline tonal legal callouts with 3px left border and tinted background (Sec. 6.3)
// @tests   frontend/tests/Primitives.test.jsx
// @demo    npm run dev
export function Callout({
  type = 'note',
  label,
  body,
  actionLabel,
  onAction,
  children,
}) {
  const { t, pick, formatText } = useLocale()

  const configMap = {
    note: {
      icon: 'citation',
      defaultLabel: t('callout.note'),
      color: 'var(--ardoise)',
      bg: 'var(--ardoise-wash)',
      border: 'var(--ardoise)',
      dashed: false,
    },
    date_reference: {
      icon: 'time-machine',
      defaultLabel: t('callout.date_reference'),
      color: 'var(--accent)',
      bg: 'var(--accent-wash-subtle)',
      border: 'var(--accent)',
      dashed: false,
    },
    version_recente: {
      icon: 'version',
      defaultLabel: t('callout.version_recente'),
      color: 'var(--ambre)',
      bg: 'var(--ambre-wash)',
      border: 'var(--ambre)',
      dashed: false,
    },
    abroge: {
      icon: 'abroge',
      defaultLabel: t('callout.abroge'),
      color: 'var(--rouille)',
      bg: 'var(--rouille-wash)',
      border: 'var(--rouille)',
      dashed: false,
    },
    interpretation: {
      icon: 'circulaire',
      defaultLabel: t('callout.interpretation'),
      color: 'var(--text-2)',
      bg: 'var(--sunken)',
      border: 'var(--rank-5)',
      dashed: true,
    },
    conflit_normes: {
      icon: 'norm-rank',
      defaultLabel: t('callout.conflit_normes'),
      color: 'var(--ardoise)',
      bg: 'var(--ardoise-wash)',
      border: 'var(--ardoise)',
      dashed: false,
    },
  }

  const cfg = configMap[type] || configMap.note
  const resolvedLabel = formatText(pick(label) || cfg.defaultLabel)
  const resolvedBody = body ? formatText(pick(body)) : null
  const resolvedAction = actionLabel ? formatText(pick(actionLabel)) : null

  return (
    <div
      className={`rounded-e-[8px] py-2.5 ps-3.5 pe-3 border-s-[3px] ${
        cfg.dashed ? 'border border-dashed border-[var(--rank-5)]' : ''
      }`}
      style={{
        backgroundColor: cfg.bg,
        borderInlineStartColor: cfg.border,
      }}
    >
      <div className="flex items-start justify-between gap-3 flex-wrap">
        <div className="flex items-start gap-2 min-w-0 flex-1">
          <span className="mt-0.5 shrink-0" style={{ color: cfg.color }}>
            <Icon name={cfg.icon} size={16} />
          </span>
          <div className="min-w-0">
            <div
              className="text-[11px] font-semibold uppercase tracking-[0.05em] mb-0.5"
              style={{ color: cfg.color }}
            >
              {resolvedLabel}
            </div>
            <div className="text-[14px] leading-[21px] text-[var(--text-1)]">
              {resolvedBody ?? children}
            </div>
          </div>
        </div>
        {resolvedAction && onAction && (
          <button
            type="button"
            onClick={onAction}
            className="shrink-0 text-[12.5px] font-medium text-[var(--accent)] hover:underline cursor-pointer whitespace-nowrap mt-0.5"
          >
            {resolvedAction}
          </button>
        )}
      </div>
    </div>
  )
}

// @feature F6.1  StatusPill - semantic status pill with glyph + word (works in greyscale)
// @tests   frontend/tests/Primitives.test.jsx
// @demo    npm run dev
export function StatusPill({ status = 'en_vigueur', label, className = '' }) {
  const { t, pick, formatText } = useLocale()

  const presets = {
    en_vigueur: {
      icon: 'seal-verified',
      text: pick(label) || t('status.en_vigueur'),
      color: 'var(--accent)',
      bg: 'var(--accent-wash)',
      border: 'var(--accent-border)',
      hatched: false,
    },
    conforme: {
      icon: 'check',
      text: pick(label) || t('status.conforme'),
      color: 'var(--accent)',
      bg: 'var(--accent-wash)',
      border: 'var(--accent-border)',
      hatched: false,
    },
    nouveau: {
      icon: 'new-question',
      text: pick(label) || t('status.nouveau'),
      color: 'var(--accent)',
      bg: 'var(--accent-wash)',
      border: 'var(--accent-border)',
      hatched: false,
    },
    conserve: {
      icon: 'check',
      text: pick(label) || t('status.conserve'),
      color: 'var(--accent)',
      bg: 'var(--accent-wash)',
      border: 'var(--accent-border)',
      hatched: false,
    },
    reussie: {
      icon: 'check',
      text: pick(label) || t('status.reussie'),
      color: 'var(--accent)',
      bg: 'var(--accent-wash)',
      border: 'var(--accent-border)',
      hatched: false,
    },
    refus_correct: {
      icon: 'refusal',
      text: pick(label) || t('status.refus_correct'),
      color: 'var(--accent)',
      bg: 'var(--accent-wash)',
      border: 'var(--accent-border)',
      hatched: false,
    },
    partiellement_modifie: {
      icon: 'version',
      text: pick(label) || t('status.partiellement_modifie'),
      color: 'var(--ambre)',
      bg: 'var(--ambre-wash)',
      border: 'var(--ambre-border)',
      hatched: false,
    },
    ocr_faible: {
      icon: 'warning',
      text: pick(label) || t('status.ocr_faible'),
      color: 'var(--ambre)',
      bg: 'var(--ambre-wash)',
      border: 'var(--ambre-border)',
      hatched: false,
    },
    a_relire: {
      icon: 'review',
      text: pick(label) || t('status.a_relire'),
      color: 'var(--ambre)',
      bg: 'var(--ambre-wash)',
      border: 'var(--ambre-border)',
      hatched: false,
    },
    abroge: {
      icon: 'abroge',
      text: pick(label) || t('status.abroge'),
      color: 'var(--rouille)',
      bg: 'var(--rouille-wash)',
      border: 'var(--rouille-border)',
      hatched: false,
    },
    echec: {
      icon: 'warning',
      text: pick(label) || t('status.echec'),
      color: 'var(--rouille)',
      bg: 'var(--rouille-wash)',
      border: 'var(--rouille-border)',
      hatched: false,
    },
    divergent: {
      icon: 'warning',
      text: pick(label) || t('status.divergent'),
      color: 'var(--rouille)',
      bg: 'var(--rouille-wash)',
      border: 'var(--rouille-border)',
      hatched: false,
    },
    bloque: {
      icon: 'lock',
      text: pick(label) || t('status.bloque'),
      color: 'var(--text-2)',
      bg: 'var(--sunken)',
      border: 'var(--hairline)',
      hatched: false,
    },
    doublon: {
      icon: 'version',
      text: pick(label) || t('status.doublon'),
      color: 'var(--text-3)',
      bg: 'var(--sunken)',
      border: 'var(--hairline)',
      hatched: false,
    },
    hors_sujet: {
      icon: 'refusal',
      text: pick(label) || t('status.hors_sujet'),
      color: 'var(--text-3)',
      bg: 'var(--sunken)',
      border: 'var(--hairline)',
      hatched: false,
    },
    ignoree: {
      icon: 'circulaire',
      text: pick(label) || t('status.ignoree'),
      color: 'var(--text-2)',
      bg: 'var(--sunken)',
      border: 'var(--hairline)',
      hatched: true,
    },
  }

  const p = presets[status] || presets.en_vigueur

  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[12px] font-medium border ${
        p.hatched ? 'hatch-neutral border-dashed' : ''
      } ${className}`}
      style={{
        color: p.color,
        backgroundColor: p.hatched ? undefined : p.bg,
        borderColor: p.border,
      }}
    >
      <Icon name={p.icon} size={13} />
      <span>{formatText(p.text)}</span>
    </span>
  )
}

// @feature F6.1  ConfidenceMeter - four tapering segments in accent tone with level word and Why disclosure
// @tests   frontend/tests/Primitives.test.jsx
// @demo    npm run dev
export function ConfidenceMeter({
  level = 4,
  label,
  capped = false,
  capReason = '',
  signals = [],
  limits = [],
  limitsDir = 'ltr',
  limitsLang,
}) {
  const { t, pick, formatText } = useLocale()
  const [openWhy, setOpenWhy] = useState(false)
  const heights = ['h-2.5', 'h-3.5', 'h-4.5', 'h-5.5']
  const resolvedLabel = formatText(pick(label) || t('confidence.high'))
  const resolvedCap = formatText(pick(capReason) || t('confidence.cappedDefault'))

  return (
    <div
      className="space-y-2.5"
      aria-label={t('confidence.aria', { label: resolvedLabel, level })}
    >
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div className="flex items-end gap-3">
          <div
            className="flex items-end gap-1"
            role="img"
            aria-label={t('confidence.segmentsAria', { level })}
          >
            {[1, 2, 3, 4].map((segIdx) => {
              const filled = segIdx <= level
              const isCapPoint = capped && segIdx === 3
              return (
                <div key={segIdx} className="relative flex flex-col items-center">
                  {isCapPoint && (
                    <span
                      className="w-3 h-[2px] bg-[var(--ambre)] mb-0.5 rounded-full"
                      title={resolvedCap}
                    />
                  )}
                  <span
                    className={`w-2 rounded-[2px] transition-colors ${heights[segIdx - 1]} ${
                      filled
                        ? 'bg-[var(--accent)]'
                        : 'bg-[var(--sunken)] border border-[var(--hairline)]'
                    }`}
                  />
                </div>
              )
            })}
          </div>
          <div>
            <span className="font-serif-law text-[17px] text-[var(--text-1)] font-medium">
              {resolvedLabel}
            </span>
            <span className="text-[12.5px] text-[var(--text-3)] ms-2 tabular-nums">
              ({level}/4)
            </span>
            {capped && (
              <span className="ms-2 text-[12px] text-[var(--ambre)] font-medium">
                · {resolvedCap}
              </span>
            )}
          </div>
        </div>

        <button
          type="button"
          onClick={() => setOpenWhy((v) => !v)}
          className="btn-ghost inline-flex items-center gap-1 px-2 py-1 rounded-[6px] text-[13px] cursor-pointer"
        >
          <span>{t('confidence.why')}</span>
          <Icon
            name="chevron-down"
            size={14}
            className={`transition-transform duration-150 ${openWhy ? 'rotate-180' : ''}`}
          />
        </button>
      </div>

      {openWhy && signals.length > 0 && (
        <div className="rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)] p-3 space-y-1.5">
          <div className="small-caps-label mb-1">{t('confidence.signalsHeading')}</div>
          {signals.map((sig, i) => (
            <div key={i} className="flex items-center justify-between text-[13px] gap-4">
              <span className="text-[var(--text-2)]">{formatText(pick(sig.label))}</span>
              <span className="font-medium text-[var(--text-1)] tabular-nums">
                {formatText(pick(sig.value))}
              </span>
            </div>
          ))}
        </div>
      )}

      {limits.length > 0 && (
        <div className="space-y-1 pt-0.5">
          <div className="text-[12px] font-medium text-[var(--text-2)]">
            {t('confidence.limitsHeading')}
          </div>
          <ul dir={limitsDir} lang={limitsLang} className="space-y-1">
            {limits.map((lim, idx) => (
              <li key={idx} className="flex items-start gap-2 text-[13.5px] text-[var(--text-2)]">
                <span className="text-[var(--text-3)] select-none">—</span>
                <span>{limitsLang === 'fr' ? formatText(pick(lim)) : pick(lim)}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}

// @feature F6.1  SignatureScrollPane - custom scrollbar with chevron end-caps and interactive tick marks on track
// @tests   frontend/tests/Primitives.test.jsx
// @demo    npm run dev
export function SignatureScrollPane({
  ticks = [],
  activeTickId,
  onTickClick,
  showChevrons = true,
  className = '',
  children,
}) {
  const { t, pick, formatText } = useLocale()
  const containerRef = useRef(null)
  const [scrollingOrHovered, setScrollingOrHovered] = useState(false)
  const [hoveredTick, setHoveredTick] = useState(null)
  const idleTimer = useRef(null)

  const triggerActive = () => {
    setScrollingOrHovered(true)
    if (idleTimer.current) clearTimeout(idleTimer.current)
    idleTimer.current = setTimeout(() => {
      setScrollingOrHovered(false)
    }, 1200)
  }

  useEffect(() => {
    return () => {
      if (idleTimer.current) clearTimeout(idleTimer.current)
    }
  }, [])

  const scrollByStep = (delta) => {
    if (containerRef.current) {
      containerRef.current.scrollBy({ top: delta, behavior: 'smooth' })
    }
  }

  return (
    <div
      className="relative flex flex-col flex-1 min-h-0 overflow-clip group/scroll"
      onMouseEnter={triggerActive}
      onMouseMove={triggerActive}
    >
      <div
        ref={containerRef}
        onScroll={triggerActive}
        className={`juri-scroll overflow-y-auto flex-1 min-h-0 ${className}`}
      >
        {children}
      </div>

      {(showChevrons || ticks.length > 0) && (
        <div
          className="pointer-events-none absolute inset-y-1 end-0.5 w-3 flex flex-col items-center justify-between z-20"
          aria-hidden="true"
        >
          {showChevrons ? (
            <button
              type="button"
              tabIndex={-1}
              onClick={() => scrollByStep(-140)}
              className={`pointer-events-auto w-3 h-3 flex items-center justify-center text-[var(--text-3)] hover:text-[var(--text-1)] transition-opacity duration-200 cursor-pointer ${
                scrollingOrHovered ? 'opacity-80' : 'opacity-0'
              }`}
              title={t('scroll.up')}
            >
              <Icon name="chevron-down" size={10} className="rotate-180" />
            </button>
          ) : (
            <span />
          )}

          {ticks.length > 0 && (
            <div className="relative flex-1 w-full my-2">
              {ticks.map((tick, idx) => {
                const topPct =
                  tick.percent ??
                  (ticks.length === 1 ? 30 : 12 + (idx / (ticks.length - 1)) * 76)
                const isCurrent = tick.id === activeTickId
                const tickLabel = formatText(pick(tick.label))
                return (
                  <div
                    key={tick.id || idx}
                    style={{ top: `${topPct}%` }}
                    className="absolute end-0.5 -translate-y-1/2 pointer-events-auto"
                    onMouseEnter={() => setHoveredTick(tick)}
                    onMouseLeave={() => setHoveredTick(null)}
                  >
                    <button
                      type="button"
                      onClick={() => onTickClick && onTickClick(tick)}
                      className={`block w-[4px] h-[6px] rounded-full transition-colors cursor-pointer ${
                        isCurrent
                          ? 'bg-[var(--accent)] h-[8px]'
                          : 'bg-[var(--text-3)] opacity-55 hover:opacity-100'
                      }`}
                      aria-label={tickLabel}
                    />
                    {hoveredTick && hoveredTick.id === tick.id && tickLabel && (
                      <div
                        className="absolute end-3 top-1/2 -translate-y-1/2 px-2 py-0.5 rounded-[6px] bg-[var(--raised)] border border-[var(--hairline)] text-[11px] text-[var(--text-1)] whitespace-nowrap"
                        style={{ boxShadow: 'var(--float-shadow)' }}
                      >
                        {tickLabel}
                      </div>
                    )}
                  </div>
                )
              })}
            </div>
          )}

          {showChevrons ? (
            <button
              type="button"
              tabIndex={-1}
              onClick={() => scrollByStep(140)}
              className={`pointer-events-auto w-3 h-3 flex items-center justify-center text-[var(--text-3)] hover:text-[var(--text-1)] transition-opacity duration-200 cursor-pointer ${
                scrollingOrHovered ? 'opacity-80' : 'opacity-0'
              }`}
              title={t('scroll.down')}
            >
              <Icon name="chevron-down" size={10} />
            </button>
          ) : (
            <span />
          )}
        </div>
      )}
    </div>
  )
}

// @feature F6.1  LoadingState - calm skeleton/pulse loading card matching Jurideazor surfaces
// @tests   frontend/tests/Primitives.test.jsx
// @demo    npm run dev
export function LoadingState({ label, lines = 3, compact = false }) {
  /**
   * Display a calm loading indicator with soft placeholder bars.
   *
   * @param {object} props - Component props ({ label, lines, compact }).
   * @returns {JSX.Element} Accessible status container.
   *
   * Example:
   *   <LoadingState label="Loading article..." lines={3} />
   */
  const { t, pick, formatText } = useLocale()
  const resolvedLabel = label ? formatText(pick(label)) : t('state.loading')
  const widths = ['w-full', 'w-5/6', 'w-2/3', 'w-4/5']

  return (
    <div
      role="status"
      aria-live="polite"
      className={`rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] ${
        compact ? 'p-4 space-y-2.5' : 'p-6 space-y-3.5'
      }`}
    >
      <div className="flex items-center gap-2.5 text-[13px] text-[var(--text-2)] font-medium">
        <Icon name="section" size={16} animated className="text-[var(--accent)]" />
        <span>{resolvedLabel}</span>
      </div>
      <div className="space-y-2 animate-pulse">
        {Array.from({ length: Math.max(1, lines) }).map((_, idx) => (
          <div
            key={idx}
            className={`h-3 rounded-full bg-[var(--sunken)] ${widths[idx % widths.length]}`}
          />
        ))}
      </div>
    </div>
  )
}

// @feature F6.1  EmptyState - calm empty-data card with optional action button
// @tests   frontend/tests/Primitives.test.jsx
// @demo    npm run dev
export function EmptyState({
  icon = 'empty-brackets',
  title,
  body,
  actionLabel,
  onAction,
}) {
  /**
   * Render a calm, designed empty state when a resource has zero matching items.
   *
   * @param {object} props - Component props ({ icon, title, body, actionLabel, onAction }).
   * @returns {JSX.Element} Empty state card.
   *
   * Example:
   *   <EmptyState title="No runs yet" body="Start an evaluation run." />
   */
  const { pick, formatText } = useLocale()

  return (
    <div className="rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-6 text-center space-y-2.5">
      <div className="flex justify-center text-[var(--text-3)]">
        <Icon name={icon} size={24} />
      </div>
      {title && (
        <h3 className="font-serif-law text-[19px] leading-[25px] text-[var(--text-1)]">
          {formatText(pick(title))}
        </h3>
      )}
      {body && (
        <p className="text-[13.5px] leading-[21px] text-[var(--text-2)] max-w-md mx-auto">
          {formatText(pick(body))}
        </p>
      )}
      {actionLabel && onAction && (
        <div className="pt-1">
          <button
            type="button"
            onClick={onAction}
            className="btn-secondary h-8 px-3.5 text-[12.5px]"
          >
            {formatText(pick(actionLabel))}
          </button>
        </div>
      )}
    </div>
  )
}

// @feature F6.1  ErrorState - designed error card with retry action
// @tests   frontend/tests/Primitives.test.jsx
// @demo    npm run dev
export function ErrorState({ title, body, retryLabel, onRetry }) {
  /**
   * Render a calm error state card with optional Retry button.
   *
   * @param {object} props - Component props ({ title, body, retryLabel, onRetry }).
   * @returns {JSX.Element} Alert card.
   *
   * Example:
   *   <ErrorState title="Could not load" body="API unreachable." onRetry={reload} />
   */
  const { t, pick, formatText } = useLocale()

  return (
    <div
      role="alert"
      className="rounded-[12px] bg-[var(--rouille-wash)] border border-[var(--rouille-border)] p-5 space-y-3"
    >
      <div className="flex items-start gap-2.5">
        <Icon name="warning" size={18} className="text-[var(--rouille)] mt-0.5 shrink-0" />
        <div className="space-y-1 min-w-0">
          <h3 className="text-[14.5px] font-semibold text-[var(--rouille)]">
            {title ? formatText(pick(title)) : t('state.errorTitle')}
          </h3>
          {body && (
            <p className="text-[13px] leading-[20px] text-[var(--text-1)] break-words">
              {formatText(pick(body))}
            </p>
          )}
        </div>
      </div>
      {onRetry && (
        <div>
          <button
            type="button"
            onClick={onRetry}
            className="btn-secondary h-8 px-3 text-[12.5px]"
          >
            {retryLabel ? formatText(pick(retryLabel)) : t('state.retry')}
          </button>
        </div>
      )}
    </div>
  )
}

// @feature F6.1  NotAvailableState - honest designed state for HTTP 501 endpoints
// @tests   frontend/tests/Primitives.test.jsx
// @demo    npm run dev
export function NotAvailableState({ feature, owner, title, body, onRetry }) {
  /**
   * Display an honest "not available yet" state when an endpoint returns HTTP 501.
   *
   * @param {object} props - Component props ({ feature, owner, title, body, onRetry }).
   * @returns {JSX.Element} Calm pending-feature card naming feature ID and owner.
   *
   * Example:
   *   <NotAvailableState feature="F4.5" owner="Moundji" />
   */
  const { t, pick, formatText } = useLocale()
  const featLabel = feature || '—'
  const ownerLabel = owner || '—'

  return (
    <div className="rounded-[12px] bg-[var(--raised)] border border-dashed border-[var(--hairline)] p-6 space-y-3 text-center">
      <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-[var(--ambre-wash)] border border-[var(--ambre-border)] text-[11.5px] font-mono-code text-[var(--ambre)]">
        <Icon name="under-hood" size={13} />
        <span>
          {t('state.waitingForFeature', { feature: featLabel, owner: ownerLabel })}
        </span>
      </div>
      <h3 className="font-serif-law text-[20px] leading-[26px] text-[var(--text-1)]">
        {title ? formatText(pick(title)) : t('state.notAvailableTitle')}
      </h3>
      <p className="text-[13.5px] leading-[21px] text-[var(--text-2)] max-w-lg mx-auto">
        {body
          ? formatText(pick(body))
          : t('state.notAvailableBody', { feature: featLabel, owner: ownerLabel })}
      </p>
      {onRetry && (
        <div className="pt-1">
          <button
            type="button"
            onClick={onRetry}
            className="btn-secondary h-8 px-3.5 text-[12.5px]"
          >
            {t('state.refreshCheck')}
          </button>
        </div>
      )}
    </div>
  )
}
