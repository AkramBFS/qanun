import { useState, useRef, useEffect } from 'react'
import { Icon } from './Icons'
import { formatFr } from '../../i18n/fr'

// @feature F6.1  RankDot - renders norm-rank shape and colour cue (1..5, circulaire dashed)
// @tests   frontend/tests/Primitives.test.jsx
// @demo    npm run dev
export function RankDot({ rank = 2, className = '' }) {
  const rankNum = Number(rank) || 2
  if (rankNum === 1) {
    /* Constitution: double-ring dot */
    return (
      <span
        className={`inline-flex items-center justify-center w-3 h-3 rounded-full border border-[var(--rank-1)] ${className}`}
        title="Rang 1 · Constitution"
      >
        <span className="w-1.5 h-1.5 rounded-full bg-[var(--rank-1)]" />
      </span>
    )
  }
  if (rankNum === 5) {
    /* Circulaire: dashed ring, never filled */
    return (
      <span
        className={`inline-block w-2.5 h-2.5 rounded-full border border-dashed border-[var(--rank-5)] ${className}`}
        title="Rang 5 · Circulaire (Interprétation de l'administration)"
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
  return (
    <span
      className={`inline-block rounded-full ${sizeClass} ${className}`}
      style={{ backgroundColor: colorVar }}
      title={`Rang ${rankNum}`}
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

  return (
    <span
      className="relative inline-flex items-center align-baseline"
      onMouseEnter={handleEnter}
      onMouseLeave={handleLeave}
    >
      <button
        type="button"
        onClick={onClick}
        className={`inline-flex items-center gap-1.5 h-[22px] px-2 rounded-[6px] text-[13px] leading-none transition-colors duration-120 cursor-pointer ${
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
        {variant === 'article' && <Icon name="section" size={12} />}
        {variant === 'date' && <Icon name="time-machine" size={12} />}
        {variant === 'page' && <Icon name="source-page" size={12} />}
        {variant === 'concept' && <Icon name="graph" size={12} />}
        {variant === 'resultat' && <Icon name="calculator" size={12} />}
        <span className="truncate max-w-[240px]">{formatFr(label)}</span>
        {isCirculaire && variant === 'texte' && (
          <span className="text-[11px] text-[var(--text-3)] italic">· Interprétation</span>
        )}
      </button>

      {hovered && previewText && (
        <span
          role="tooltip"
          className="absolute bottom-full start-0 mb-1.5 z-40 w-64 p-2.5 rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] text-[12.5px] text-[var(--text-2)] leading-snug pointer-events-none"
          style={{ boxShadow: 'var(--float-shadow)' }}
        >
          <span className="block font-serif-law text-[var(--text-1)]">{previewText}</span>
        </span>
      )}
    </span>
  )
}

// @feature F6.1  JuriCard - shared one-card anatomy (header glyph + small-caps label + actions -> body -> footer)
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
  return (
    <div
      className={`bg-[var(--raised)] ${
        dashed
          ? 'border border-dashed border-[var(--rank-5)]'
          : 'border border-[var(--hairline)]'
      } ${sheet ? 'rounded-[16px] p-7' : 'rounded-[12px] p-4'} ${className}`}
    >
      {(label || actions) && (
        <div className="flex items-center justify-between gap-2 mb-3">
          <div className="flex items-center gap-2 min-w-0">
            {icon && <Icon name={icon} size={16} className="text-[var(--text-2)]" />}
            {label && <span className="small-caps-label truncate">{formatFr(label)}</span>}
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

// @feature F6.1  Callout - six tonal legal callouts (note, date_reference, version_recente, abroge, interpretation, conflit_normes)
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
  const configMap = {
    note: {
      icon: 'citation',
      defaultLabel: 'NOTE',
      color: 'var(--ardoise)',
      bg: 'var(--ardoise-wash)',
      border: 'var(--ardoise-border)',
      dashed: false,
    },
    date_reference: {
      icon: 'time-machine',
      defaultLabel: 'DATE DE RÉFÉRENCE',
      color: 'var(--accent)',
      bg: 'var(--accent-wash-subtle)',
      border: 'var(--accent-border)',
      dashed: false,
    },
    version_recente: {
      icon: 'version',
      defaultLabel: 'VERSION PLUS RÉCENTE',
      color: 'var(--ambre)',
      bg: 'var(--ambre-wash)',
      border: 'var(--ambre-border)',
      dashed: false,
    },
    abroge: {
      icon: 'abroge',
      defaultLabel: 'ARTICLE ABROGÉ',
      color: 'var(--rouille)',
      bg: 'var(--rouille-wash)',
      border: 'var(--rouille-border)',
      dashed: false,
    },
    interpretation: {
      icon: 'circulaire',
      defaultLabel: "INTERPRÉTATION DE L'ADMINISTRATION",
      color: 'var(--text-2)',
      bg: 'var(--hover-wash)',
      border: 'var(--rank-5)',
      dashed: true,
    },
    conflit_normes: {
      icon: 'norm-rank',
      defaultLabel: 'CONFLIT DE NORMES',
      color: 'var(--ardoise)',
      bg: 'var(--ardoise-wash)',
      border: 'var(--ardoise-border)',
      dashed: false,
    },
  }

  const cfg = configMap[type] || configMap.note

  return (
    <div
      className={`rounded-[12px] p-3.5 ${cfg.dashed ? 'border border-dashed' : 'border'}`}
      style={{
        backgroundColor: cfg.bg,
        borderColor: cfg.border,
      }}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-start gap-2.5 min-w-0">
          <span className="mt-0.5 shrink-0" style={{ color: cfg.color }}>
            <Icon name={cfg.icon} size={18} />
          </span>
          <div className="min-w-0">
            <div
              className="text-[11px] font-semibold uppercase tracking-[0.06em] mb-1"
              style={{ color: cfg.color }}
            >
              {formatFr(label || cfg.defaultLabel)}
            </div>
            <div className="text-[14.5px] leading-[22px] text-[var(--text-1)]">
              {body ? formatFr(body) : children}
            </div>
          </div>
        </div>
        {actionLabel && onAction && (
          <button
            type="button"
            onClick={onAction}
            className="shrink-0 text-[13px] font-medium text-[var(--accent)] hover:underline cursor-pointer whitespace-nowrap mt-0.5"
          >
            {formatFr(actionLabel)}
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
  const presets = {
    en_vigueur: {
      icon: 'seal-verified',
      text: label || 'En vigueur',
      color: 'var(--accent)',
      bg: 'var(--accent-wash)',
      border: 'var(--accent-border)',
      hatched: false,
    },
    conforme: {
      icon: 'check',
      text: label || 'Conforme',
      color: 'var(--accent)',
      bg: 'var(--accent-wash)',
      border: 'var(--accent-border)',
      hatched: false,
    },
    nouveau: {
      icon: 'new-question',
      text: label || 'Nouveau',
      color: 'var(--accent)',
      bg: 'var(--accent-wash)',
      border: 'var(--accent-border)',
      hatched: false,
    },
    conserve: {
      icon: 'check',
      text: label || 'Conservé',
      color: 'var(--accent)',
      bg: 'var(--accent-wash)',
      border: 'var(--accent-border)',
      hatched: false,
    },
    reussie: {
      icon: 'check',
      text: label || 'Réussie',
      color: 'var(--accent)',
      bg: 'var(--accent-wash)',
      border: 'var(--accent-border)',
      hatched: false,
    },
    refus_correct: {
      icon: 'refusal',
      text: label || 'Refus correct',
      color: 'var(--accent)',
      bg: 'var(--accent-wash)',
      border: 'var(--accent-border)',
      hatched: false,
    },
    partiellement_modifie: {
      icon: 'version',
      text: label || 'Partiellement modifié',
      color: 'var(--ambre)',
      bg: 'var(--ambre-wash)',
      border: 'var(--ambre-border)',
      hatched: false,
    },
    ocr_faible: {
      icon: 'warning',
      text: label || 'OCR de faible qualité · hors index',
      color: 'var(--ambre)',
      bg: 'var(--ambre-wash)',
      border: 'var(--ambre-border)',
      hatched: false,
    },
    a_relire: {
      icon: 'review',
      text: label || 'À relire',
      color: 'var(--ambre)',
      bg: 'var(--ambre-wash)',
      border: 'var(--ambre-border)',
      hatched: false,
    },
    abroge: {
      icon: 'abroge',
      text: label || 'Abrogé',
      color: 'var(--rouille)',
      bg: 'var(--rouille-wash)',
      border: 'var(--rouille-border)',
      hatched: false,
    },
    echec: {
      icon: 'warning',
      text: label || 'Échec',
      color: 'var(--rouille)',
      bg: 'var(--rouille-wash)',
      border: 'var(--rouille-border)',
      hatched: false,
    },
    divergent: {
      icon: 'warning',
      text: label || 'Divergent',
      color: 'var(--rouille)',
      bg: 'var(--rouille-wash)',
      border: 'var(--rouille-border)',
      hatched: false,
    },
    bloque: {
      icon: 'lock',
      text: label || 'Bloqué par robots.txt',
      color: 'var(--text-2)',
      bg: 'var(--sunken)',
      border: 'var(--hairline)',
      hatched: false,
    },
    doublon: {
      icon: 'version',
      text: label || 'Doublon ignoré',
      color: 'var(--text-3)',
      bg: 'var(--sunken)',
      border: 'var(--hairline)',
      hatched: false,
    },
    hors_sujet: {
      icon: 'refusal',
      text: label || 'Hors sujet',
      color: 'var(--text-3)',
      bg: 'var(--sunken)',
      border: 'var(--hairline)',
      hatched: false,
    },
    ignoree: {
      icon: 'circulaire',
      text: label || 'Ignorée',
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
      <span>{formatFr(p.text)}</span>
    </span>
  )
}

// @feature F6.1  ConfidenceMeter - four tapering segments in accent tone with level word and Pourquoi disclosure
// @tests   frontend/tests/Primitives.test.jsx
// @demo    npm run dev
export function ConfidenceMeter({
  level = 4,
  label = 'Élevée',
  capped = false,
  capReason = '',
  signals = [],
  limits = [],
}) {
  const [openWhy, setOpenWhy] = useState(false)
  const heights = ['h-2.5', 'h-3.5', 'h-4.5', 'h-5.5']

  return (
    <div className="space-y-3" aria-label={`Confiance ${label} (${level} sur 4)`}>
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div className="flex items-end gap-3">
          <div className="flex items-end gap-1" role="img" aria-label={`${level} segments sur 4`}>
            {[1, 2, 3, 4].map((segIdx) => {
              const filled = segIdx <= level
              const isCapPoint = capped && segIdx === 3
              return (
                <div key={segIdx} className="relative flex flex-col items-center">
                  {isCapPoint && (
                    <span
                      className="w-3 h-[2px] bg-[var(--ambre)] mb-0.5 rounded-full"
                      title="Plafond de confiance (circulaire)"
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
            <span className="font-serif-law text-[18px] text-[var(--text-1)] font-medium">
              {label}
            </span>
            <span className="text-[12.5px] text-[var(--text-3)] ms-2 tabular-nums">
              ({level}/4)
            </span>
            {capped && (
              <span className="ms-2 text-[12px] text-[var(--ambre)] font-medium">
                · {formatFr(capReason || 'Plafonnée par règle')}
              </span>
            )}
          </div>
        </div>

        <button
          type="button"
          onClick={() => setOpenWhy((v) => !v)}
          className="inline-flex items-center gap-1 text-[13px] text-[var(--text-2)] hover:text-[var(--text-1)] cursor-pointer"
        >
          <span>Pourquoi&nbsp;?</span>
          <Icon
            name="chevron-down"
            size={14}
            className={`transition-transform duration-150 ${openWhy ? 'rotate-180' : ''}`}
          />
        </button>
      </div>

      {openWhy && signals.length > 0 && (
        <div className="rounded-[10px] bg-[var(--sunken)] border border-[var(--hairline)] p-3 space-y-1.5">
          <div className="small-caps-label mb-1">
            SIGNAUX DÉTERMINISTES (JAMAIS AUTO-ÉVALUÉS PAR LE MODÈLE)
          </div>
          {signals.map((sig, i) => (
            <div key={i} className="flex items-center justify-between text-[13px] gap-4">
              <span className="text-[var(--text-2)]">{formatFr(sig.label)}</span>
              <span className="font-medium text-[var(--text-1)] tabular-nums">
                {formatFr(sig.value)}
              </span>
            </div>
          ))}
        </div>
      )}

      {limits.length > 0 && (
        <div className="space-y-1 pt-1">
          <div className="text-[12px] font-medium text-[var(--text-2)]">Limites et périmètre&nbsp;:</div>
          <ul className="space-y-1">
            {limits.map((lim, idx) => (
              <li key={idx} className="flex items-start gap-2 text-[13.5px] text-[var(--text-2)]">
                <span className="text-[var(--text-3)] select-none">—</span>
                <span>{formatFr(lim)}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}

// @feature F6.1  SignatureScrollPane - R1 scrollbar with chevron end-caps and interactive tick marks on track (§5.6)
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
      className="relative flex flex-col min-h-0 h-full group/scroll"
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

      {/* Chevron end-caps and tick rail on the end edge (§5.6) */}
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
              title="Défiler vers le haut"
            >
              <Icon name="chevron-down" size={10} className="rotate-180" />
            </button>
          ) : (
            <span />
          )}

          {/* Track tick marks */}
          {ticks.length > 0 && (
            <div className="relative flex-1 w-full my-2">
              {ticks.map((tick, idx) => {
                const topPct =
                  tick.percent ??
                  (ticks.length === 1 ? 30 : 12 + (idx / (ticks.length - 1)) * 76)
                const isCurrent = tick.id === activeTickId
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
                      aria-label={tick.label}
                    />
                    {hoveredTick && hoveredTick.id === tick.id && tick.label && (
                      <div
                        className="absolute end-3 top-1/2 -translate-y-1/2 px-2 py-0.5 rounded-[6px] bg-[var(--raised)] border border-[var(--hairline)] text-[11px] text-[var(--text-1)] whitespace-nowrap"
                        style={{ boxShadow: 'var(--float-shadow)' }}
                      >
                        {formatFr(tick.label)}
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
              title="Défiler vers le bas"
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
