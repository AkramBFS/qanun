import { useState } from 'react'
import { Icon } from '../primitives/Icons'
import {
  RankDot,
  EntityChip,
  Callout,
  StatusPill,
  JuriCard,
  SignatureScrollPane,
} from '../primitives/Primitives'
import { DerivationLadder } from '../turn/DerivationLadder'
import { StageDetailInline } from '../turn/WorkLog'
import { formatFr } from '../../i18n/fr'

// @feature F6.2  CitationTab - displays exact article version, version strip, alinéas, metadata, relations, and PDF box (UC4)
// @tests   frontend/tests/WorkbenchTabs.test.jsx
// @demo    npm run dev
export function CitationTab({
  article,
  selectedVersionId,
  onSelectVersion,
  onSwitchTab,
}) {
  if (!article) return null
  const versions = article.versions || []
  const currentVer =
    versions.find((v) => v.version_id === selectedVersionId) ||
    versions[versions.length - 1] ||
    versions[0]

  const isSuperseded = currentVer?.status === 'remplacee'
  const isAbrogated = currentVer?.status === 'abroge'

  return (
    <SignatureScrollPane
      ticks={[{ id: 'support-1', label: 'Passage cité', percent: 38 }]}
      activeTickId="support-1"
      className="p-5 space-y-5"
    >
      {/* Header: rank chip, text name, article number in serif 28px, structural breadcrumb (§11.1) */}
      <div className="space-y-1.5 pb-4 border-b border-[var(--hairline)]">
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <div className="flex items-center gap-2">
            <RankDot rank={article.rank} />
            <span className="text-[13.5px] font-medium text-[var(--text-2)]">
              {article.text_short}
            </span>
          </div>
          <span className="text-[12px] text-[var(--text-3)]">
            {formatFr(article.breadcrumb)}
          </span>
        </div>

        <div className="flex items-baseline justify-between gap-3 flex-wrap">
          <h2 className="font-serif-law text-[28px] leading-[34px] text-[var(--text-1)]">
            {formatFr(`art. ${article.number}`)}
          </h2>
          <span className="text-[13.5px] text-[var(--text-2)] font-serif-law italic">
            {article.title}
          </span>
        </div>
      </div>

      {/* Version strip with one tick per version + link to Time Machine (§11.1) */}
      <div className="rounded-[12px] bg-[var(--sunken)] border border-[var(--hairline)] p-3 space-y-2">
        <div className="flex items-center justify-between gap-2">
          <span className="small-caps-label">CHRONOLOGIE DES VERSIONS ({versions.length})</span>
          <button
            type="button"
            onClick={() => onSwitchTab && onSwitchTab('timemachine')}
            className="text-[12px] font-medium text-[var(--accent)] hover:underline inline-flex items-center gap-1 cursor-pointer"
          >
            <Icon name="time-machine" size={13} />
            <span>Ouvrir dans le Time Machine →</span>
          </button>
        </div>

        <div className="flex items-center gap-1.5 flex-wrap">
          {versions.map((v) => {
            const active = v.version_id === currentVer?.version_id
            return (
              <button
                key={v.version_id}
                type="button"
                onClick={() => onSelectVersion && onSelectVersion(v.version_id)}
                className={`px-3 py-1 rounded-[8px] text-[12.5px] border transition-colors cursor-pointer ${
                  active
                    ? 'bg-[var(--raised)] text-[var(--accent)] border-[var(--accent-border)] font-medium'
                    : 'bg-transparent text-[var(--text-2)] border-[var(--hairline)] hover:text-[var(--text-1)]'
                }`}
              >
                <span className="font-mono-code font-semibold me-1">{v.version_label}</span>
                <span>({v.valid_from_display})</span>
                {v.status === 'en_vigueur' && (
                  <span className="ms-1.5 text-[11px] text-[var(--accent)]">· en vigueur</span>
                )}
              </button>
            )
          })}
        </div>
      </div>

      {/* Banners: superseded (ambre) or abrogated (rouille) */}
      {isSuperseded && (
        <Callout
          type="version_recente"
          label="VERSION REMPLACÉE"
          body={`Cette version (${currentVer.version_label}) a pris fin le ${currentVer.valid_to_display}. Une version plus récente est en vigueur.`}
          actionLabel="Passer à la version en vigueur →"
          onAction={() => {
            const latest = versions[versions.length - 1]
            if (latest && onSelectVersion) onSelectVersion(latest.version_id)
          }}
        />
      )}

      {isAbrogated && (
        <Callout
          type="abroge"
          label="ARTICLE ABROGÉ (HISTORIQUE)"
          body={`Article abrogé le ${currentVer.abrogated_date || '1er janvier 2000'} par ${
            currentVer.abrogated_by || 'Décret ‹n-decret›'
          }. Le texte ci-dessous est affiché à titre strictement historique.`}
        />
      )}

      {/* Article text in serif 17/28 with supporting sentence highlighted and alinéa numbering */}
      <div className="rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-5 space-y-3">
        <div className="flex items-center justify-between">
          <span className="small-caps-label">TEXTE INTÉGRAL DE LA VERSION</span>
          {isAbrogated && (
            <span className="px-2 py-0.5 rounded bg-[var(--rouille-wash)] text-[var(--rouille)] text-[11px] font-semibold uppercase">
              Historique
            </span>
          )}
        </div>

        <div className="space-y-3 font-serif-law text-[17px] leading-[28px] text-[var(--text-1)]">
          {(currentVer?.paragraphs || []).map((para, idx) => {
            const hasHighlight =
              currentVer?.supporting_sentence &&
              para.includes(currentVer.supporting_sentence.slice(0, 24))
            return (
              <div key={idx} className="flex items-baseline gap-3">
                <span className="text-[12px] font-sans-ui text-[var(--text-3)] tabular-nums w-6 shrink-0 select-none">
                  §{idx + 1}
                </span>
                <p
                  className={`flex-1 rounded-[6px] px-2 py-0.5 ${
                    hasHighlight ? 'bg-[var(--accent-wash)]' : ''
                  }`}
                >
                  {para}
                </p>
              </div>
            )
          })}
        </div>
      </div>

      {/* Metadata definition list in a card (§11.1) */}
      <JuriCard icon="seal-verified" label="MÉTADONNÉES DE PROVENANCE">
        <dl className="grid grid-cols-1 sm:grid-cols-2 gap-y-2.5 gap-x-4 text-[13px]">
          <div>
            <dt className="text-[var(--text-3)]">Introduit par</dt>
            <dd className="mt-0.5">
              <EntityChip variant="texte" rank={article.rank} label={currentVer?.introduced_by} />
            </dd>
          </div>
          <div>
            <dt className="text-[var(--text-3)]">Période de validité</dt>
            <dd className="mt-0.5 font-medium text-[var(--text-1)] tabular-nums">
              Du {currentVer?.valid_from_display} au {currentVer?.valid_to_display}
            </dd>
          </div>
          <div>
            <dt className="text-[var(--text-3)]">Méthode d&apos;extraction</dt>
            <dd className="mt-0.5 font-mono-code text-[12px] text-[var(--text-1)]">
              {currentVer?.extraction_method || 'texte'}
            </dd>
          </div>
          <div>
            <dt className="text-[var(--text-3)]">Validation humaine</dt>
            <dd className="mt-0.5 inline-flex items-center gap-1.5 text-[var(--accent)]">
              <Icon name="seal-verified" size={14} filled={currentVer?.validated} />
              <span>
                {currentVer?.validated
                  ? `${currentVer.validated_by}, ${currentVer.validated_at}`
                  : 'non validé (sceau creux)'}
              </span>
            </dd>
          </div>
          <div>
            <dt className="text-[var(--text-3)]">Page source JORADP</dt>
            <dd className="mt-0.5">
              <EntityChip
                variant="page"
                label={`JO n° ${currentVer?.jo_number} · p. ${currentVer?.jo_page}`}
                onClick={() => onSwitchTab && onSwitchTab('source')}
              />
            </dd>
          </div>
        </dl>
      </JuriCard>

      {/* Relations linking to other texts (§11.1) */}
      {article.relations && article.relations.length > 0 && (
        <div className="space-y-2">
          <div className="small-caps-label">RELATIONS DANS LE GRAPHE DES TEXTES</div>
          {article.relations.map((rel) => (
            <div
              key={rel.id}
              className={`rounded-[10px] p-3 bg-[var(--raised)] ${
                rel.validated
                  ? 'border border-[var(--hairline)]'
                  : 'border border-dashed border-[var(--rank-5)]'
              } space-y-1`}
            >
              <div className="flex items-center justify-between text-[13px]">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="font-medium text-[var(--text-1)]">{rel.source_text}</span>
                  <span className="px-2 py-0.5 rounded bg-[var(--sunken)] font-mono-code text-[11.5px] text-[var(--ardoise)]">
                    {rel.type}
                  </span>
                  <span className="text-[var(--text-2)]">{rel.target_text}</span>
                </div>
                <span className="inline-flex items-center gap-1 text-[11.5px] text-[var(--text-3)]">
                  <Icon name="seal-verified" size={12} filled={rel.validated} />
                  <span>{rel.validated ? 'validée' : 'non validée'}</span>
                </span>
              </div>
              <p className="font-serif-law text-[13.5px] text-[var(--text-2)]">{rel.snippet}</p>
            </div>
          ))}
        </div>
      )}

      {/* Source thumbnail preview + button to open Page source tab (§11.1) */}
      <div className="rounded-[12px] bg-[var(--sunken)] border border-[var(--hairline)] p-4 flex items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="w-12 h-16 rounded-[6px] bg-[var(--raised)] border border-[var(--hairline)] p-1.5 flex flex-col justify-between">
            <div className="h-1.5 w-8 bg-[var(--hairline)] rounded" />
            <div className="h-3 w-full bg-[var(--accent-wash)] border border-[var(--accent)] rounded-[2px]" />
            <div className="h-1.5 w-6 bg-[var(--hairline)] rounded" />
          </div>
          <div>
            <div className="text-[13.5px] font-medium text-[var(--text-1)]">
              Journal officiel n° {currentVer?.jo_number} · Page {currentVer?.jo_page}
            </div>
            <div className="text-[12px] text-[var(--text-3)]">
              Extrait encadré sur le fac-similé PDF officiel
            </div>
          </div>
        </div>
        <button
          type="button"
          onClick={() => onSwitchTab && onSwitchTab('source')}
          className="h-8 px-3 rounded-[8px] bg-[var(--raised)] hover:bg-[var(--hover-wash)] border border-[var(--hairline)] text-[12.5px] font-medium text-[var(--text-1)] cursor-pointer shrink-0"
        >
          Ouvrir la page source
        </button>
      </div>
    </SignatureScrollPane>
  )
}

// @feature F6.3  TimeMachineTab - interactive chronograph track with version bands, magnetic snap, E09/E10/E11/E18 states (W1, UC3)
// @tests   frontend/tests/WorkbenchTabs.test.jsx
// @demo    npm run dev
export function TimeMachineTab({ article, onSwitchTab }) {
  /* Year slider 1988..2028 to demonstrate E10 (before 1990), v1 (1990-1992), v2 (1993-2003), v3 (2004-2026), E11 (abrogated toggle), and E18 (future > 2026) */
  const [selectedYear, setSelectedYear] = useState(1993)
  const [comparatorMode, setComparatorMode] = useState('precedente')
  const [simulateAbrogated, setSimulateAbrogated] = useState(false)

  if (!article) return null

  const minYear = 1988
  const maxYear = 2028
  const boundaries = [1990, 1993, 2004, 2026]

  const handleSliderChange = (val) => {
    const num = Number(val)
    /* Magnetic snap within 1 year of a version boundary (§11.2) */
    const snapTarget = boundaries.find((b) => Math.abs(b - num) <= 0.6)
    setSelectedYear(snapTarget !== undefined ? snapTarget : num)
  }

  const jumpVersion = (dir) => {
    const stops = [1989, 1990, 1993, 2004, 2026]
    const idx = stops.findIndex((s) => s >= selectedYear)
    if (dir < 0) {
      const prevIdx = Math.max(0, (idx === -1 ? stops.length - 1 : idx) - 1)
      setSelectedYear(stops[prevIdx])
    } else {
      const nextIdx = Math.min(stops.length - 1, (idx === -1 ? 0 : idx) + 1)
      setSelectedYear(stops[nextIdx])
    }
  }

  const isBeforeFirst = selectedYear < 1990
  const isFutureInvalid = selectedYear > 2026
  const activeVersionLabel =
    selectedYear < 1990
      ? 'Aucune'
      : selectedYear < 1993
        ? 'v1'
        : selectedYear < 2004
          ? 'v2'
          : 'v3'

  const dateReadoutMap = {
    1988: '1er janvier 1988',
    1989: '15 juin 1989',
    1990: '25 avril 1990',
    1993: '12 mars 1993',
    2004: '1er juillet 2004',
    2026: "Aujourd'hui (en vigueur)",
  }
  const readoutText = dateReadoutMap[selectedYear] || `12 mars ${selectedYear}`
  const thumbPercent = ((selectedYear - minYear) / (maxYear - minYear)) * 100

  return (
    <SignatureScrollPane className="p-5 space-y-5">
      {/* Readout in serif 28px flanked by step buttons and Aujourd'hui (§11.2) */}
      <div className="flex items-center justify-between gap-3 flex-wrap pb-3 border-b border-[var(--hairline)]">
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => jumpVersion(-1)}
            aria-label="Version précédente"
            className="w-8 h-8 rounded-[8px] bg-[var(--sunken)] hover:bg-[var(--hover-wash)] border border-[var(--hairline)] flex items-center justify-center text-[var(--text-1)] cursor-pointer"
          >
            <Icon name="chevron-left" size={15} />
          </button>
          <div className="px-2">
            <div className="small-caps-label">DATE D&apos;OBSERVATION (AS_OF)</div>
            <div className="font-serif-law text-[26px] sm:text-[28px] leading-[34px] text-[var(--text-1)] tabular-nums">
              {readoutText}
            </div>
          </div>
          <button
            type="button"
            onClick={() => jumpVersion(1)}
            aria-label="Version suivante"
            className="w-8 h-8 rounded-[8px] bg-[var(--sunken)] hover:bg-[var(--hover-wash)] border border-[var(--hairline)] flex items-center justify-center text-[var(--text-1)] cursor-pointer"
          >
            <Icon name="chevron-right" size={15} />
          </button>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setSimulateAbrogated((v) => !v)}
            className={`h-8 px-2.5 rounded-[8px] border text-[12px] cursor-pointer ${
              simulateAbrogated
                ? 'bg-[var(--rouille-wash)] text-[var(--rouille)] border-[var(--rouille-border)] font-medium'
                : 'bg-[var(--sunken)] text-[var(--text-2)] border-[var(--hairline)]'
            }`}
            title="Simuler l'état E11 (article abrogé)"
          >
            {simulateAbrogated ? 'État Abrogé (E11) actif' : 'Simuler Abrogé (E11)'}
          </button>
          <button
            type="button"
            onClick={() => {
              setSimulateAbrogated(false)
              setSelectedYear(2026)
            }}
            className="h-8 px-3 rounded-[8px] bg-[var(--text-1)] text-[var(--canvas)] text-[12.5px] font-medium cursor-pointer"
          >
            Aujourd&apos;hui
          </button>
        </div>
      </div>

      {/* Chronograph Track with Version Bands (§11.2) */}
      <div className="rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-4 space-y-3">
        <div className="flex items-center justify-between text-[12px] text-[var(--text-3)]">
          <span>Chronographe de vie de l&apos;article · Loi ‹n› · art. ‹n›</span>
          <span className="font-mono-code">←/→ ±1 an · Shift+←/→ saut de version</span>
        </div>

        {/* Visual Band Bar */}
        <div className="relative h-12 w-full rounded-[10px] overflow-hidden border border-[var(--hairline)] flex select-none">
          {/* Before first version: faint hatch "n'existait pas encore" (E10) */}
          <button
            type="button"
            onClick={() => setSelectedYear(1989)}
            style={{ width: '12%' }}
            className="h-full hatch-neutral border-e border-[var(--hairline)] flex flex-col justify-center items-center text-[10px] text-[var(--text-3)] cursor-pointer"
            title="Avant le 25 avril 1990 : n'existait pas encore (E10)"
          >
            <span>E10</span>
          </button>

          {/* v1 band (1990 - 1993) */}
          <button
            type="button"
            onClick={() => setSelectedYear(1990)}
            style={{ width: '18%', backgroundColor: 'var(--accent-wash-subtle)' }}
            className="h-full border-e border-[var(--hairline)] flex flex-col justify-center items-center text-[11.5px] text-[var(--text-1)] cursor-pointer"
          >
            <span className="font-semibold">v1</span>
            <span className="text-[10px] text-[var(--text-3)]">1990–1993</span>
          </button>

          {/* v2 band (1993 - 2004) with E09 hollow seal notch */}
          <button
            type="button"
            onClick={() => setSelectedYear(1993)}
            style={{ width: '28%', backgroundColor: 'var(--accent-wash)' }}
            className="relative h-full border-e border-[var(--hairline)] flex flex-col justify-center items-center text-[11.5px] text-[var(--text-1)] cursor-pointer"
            title="12 mars 1993 · Ordonnance ‹n-mod› · Date de publication utilisée (E09)"
          >
            <span className="font-semibold flex items-center gap-1">
              v2 <Icon name="seal-verified" size={11} filled={false} />
            </span>
            <span className="text-[10px] text-[var(--text-2)]">1993–2004 (E09)</span>
          </button>

          {/* v3 band (2004 - 2026) or Abrogated hatch (E11) */}
          {simulateAbrogated ? (
            <button
              type="button"
              onClick={() => setSelectedYear(2004)}
              style={{ width: '42%' }}
              className="h-full hatch-rouille flex flex-col justify-center items-center text-[11.5px] text-[var(--rouille)] font-medium cursor-pointer"
            >
              <span>abrogé (E11)</span>
              <span className="text-[10px]">Historique seul</span>
            </button>
          ) : (
            <button
              type="button"
              onClick={() => setSelectedYear(2026)}
              style={{ width: '42%' }}
              className="h-full bg-[var(--accent)] text-[#FAF9F6] flex flex-col justify-center items-center text-[11.5px] font-medium cursor-pointer"
            >
              <span>v3 · en vigueur</span>
              <span className="text-[10px] opacity-85">2004 → aujourd&apos;hui</span>
            </button>
          )}

          {/* Scrub Thumb Ring */}
          <div
            style={{ insetInlineStart: `calc(${Math.min(97, Math.max(3, thumbPercent))}% - 10px)` }}
            className="pointer-events-none absolute top-1/2 -translate-y-1/2 w-5 h-5 rounded-full bg-[var(--raised)] border-2 border-[var(--text-1)] shadow flex items-center justify-center"
          >
            <span className="w-1.5 h-1.5 rounded-full bg-[var(--accent)]" />
          </div>
        </div>

        {/* Accessible range input */}
        <input
          type="range"
          min={minYear}
          max={maxYear}
          step={1}
          value={selectedYear}
          onChange={(e) => handleSliderChange(e.target.value)}
          aria-label="Curseur temporel Time Machine"
          className="w-full accent-[var(--accent)] cursor-pointer"
        />

        {/* Decade labels */}
        <div className="flex justify-between text-[11.5px] font-serif-law text-[var(--text-3)] tabular-nums px-1">
          <span>1988 (E10)</span>
          <span>1990 (v1)</span>
          <span>1993 (v2 · E09)</span>
          <span>2004 (v3)</span>
          <span>2026 (Aujourd&apos;hui)</span>
          <span>2028 (E18)</span>
        </div>
      </div>

      {/* Segmented Comparator selector (§11.2) */}
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <span className="text-[12.5px] text-[var(--text-2)]">Comparer la lecture avec&nbsp;:</span>
        <div className="inline-flex rounded-[8px] p-0.5 bg-[var(--sunken)] border border-[var(--hairline)]">
          {[
            { id: 'precedente', label: 'Version précédente' },
            { id: 'aujourdhui', label: "Aujourd'hui" },
            { id: 'date', label: 'Choisir une date' },
          ].map((opt) => (
            <button
              key={opt.id}
              type="button"
              onClick={() => setComparatorMode(opt.id)}
              className={`px-2.5 py-1 rounded-[6px] text-[12px] cursor-pointer ${
                comparatorMode === opt.id
                  ? 'bg-[var(--raised)] text-[var(--text-1)] font-medium border border-[var(--hairline)]'
                  : 'text-[var(--text-2)]'
              }`}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      {/* State E18: Future / invalid date */}
      {isFutureInvalid && (
        <Callout
          type="abroge"
          label="DATE FUTURE OU INVALIDE (E18)"
          body="La date sélectionnée est postérieure à aujourd'hui. Le moteur ne projette aucun état futur du droit."
          actionLabel="Revenir à aujourd'hui"
          onAction={() => setSelectedYear(2026)}
        />
      )}

      {/* State E10: Before first version */}
      {isBeforeFirst && (
        <div className="rounded-[12px] bg-[var(--sunken)] border border-dashed border-[var(--hairline)] p-5 space-y-2">
          <div className="text-[13px] font-semibold text-[var(--text-2)]">
            Aucune version n&apos;existait à cette date (E10)
          </div>
          <p className="text-[14px] text-[var(--text-2)]">
            Première version disponible&nbsp;: <strong>25 avril 1990</strong> (adoption initiale de la Loi ‹n›).
          </p>
          <p className="font-serif-law text-[16px] text-[var(--text-3)] opacity-45 select-none">
            «&nbsp;[Aperçu fantôme] Tout travailleur soumis au présent dispositif bénéficie des garanties prévues au titre de ‹notion›…&nbsp;»
          </p>
        </div>
      )}

      {/* State E11: Abrogated */}
      {simulateAbrogated && !isBeforeFirst && (
        <div className="space-y-3">
          <Callout
            type="abroge"
            label="ARTICLE ABROGÉ À LA DATE CONSULTÉE (E11)"
            body="Cet article a été abrogé le 1er janvier 2000 par le Décret ‹n-decret›. L'ancien texte ci-dessous est présenté uniquement à titre d'archive historique."
          />
          <div className="rounded-[12px] bg-[var(--sunken)] border border-[var(--rouille-border)] p-5 relative overflow-hidden">
            <span className="px-2 py-0.5 rounded bg-[var(--rouille-wash)] text-[var(--rouille)] text-[11px] font-semibold uppercase">
              Historique — Abrogé
            </span>
            <p className="mt-3 font-serif-law text-[17px] leading-[28px] text-[var(--text-2)]">
              Alinéa unique. — [HISTORIQUE] Les taux transitoires applicables durant la période initiale étaient fixés à ‹taux-ancien›.
            </p>
          </div>
        </div>
      )}

      {/* Normal Historical / Current Body with crossfaded changed words */}
      {!isBeforeFirst && !isFutureInvalid && !simulateAbrogated && (
        <div className="space-y-3">
          {activeVersionLabel !== 'v3' && (
            <Callout
              type="version_recente"
              label={`VERSION HISTORIQUE (${activeVersionLabel.toUpperCase()})`}
              body={
                activeVersionLabel === 'v1'
                  ? "Remplacé le 12 mars 1993 par l'Ordonnance ‹n-mod›."
                  : 'Remplacé le 1er juillet 2004 par la Loi ‹n-mod-2› (Date de publication utilisée en 1993 · E09).'
              }
              actionLabel="Voir le comparatif →"
              onAction={() => onSwitchTab && onSwitchTab('comparatif')}
            />
          )}

          <div className="rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-5 space-y-3 font-serif-law text-[17px] leading-[28px] text-[var(--text-1)]">
            <p>
              Alinéa 1er. — Tout travailleur soumis au présent dispositif bénéficie des garanties prévues au titre de ‹notion› dès la conclusion de l&apos;acte.
            </p>

            {activeVersionLabel === 'v1' && (
              <p>
                Alinéa 2. — La durée applicable à ‹notion› est{' '}
                <span className="redline-insert">
                  fixée selon la règle initiale de ‹valeur-v1› pour toute catégorie de ‹catégorie›
                </span>
                .
              </p>
            )}

            {activeVersionLabel === 'v2' && (
              <p>
                Alinéa 2. — La durée applicable à ‹notion› est{' '}
                <span className="redline-delete">
                  fixée selon la règle initiale de ‹valeur-v1›
                </span>{' '}
                <span className="redline-insert">
                  portée à ‹valeur-v2› lorsque la condition ‹condition-A› est réunie, sous réserve d&apos;une notification écrite
                </span>
                .
              </p>
            )}

            {activeVersionLabel === 'v3' && (
              <>
                <p>
                  Alinéa 2. — La durée applicable à ‹notion› est{' '}
                  <span className="redline-delete">portée à ‹valeur-v2›</span>{' '}
                  <span className="redline-insert">
                    déterminée par la formule ‹formule-v3› et ne peut être inférieure au seuil de ‹seuil-v3›
                  </span>{' '}
                  lorsque ‹condition-A› est établie.
                </p>
                <p>
                  Alinéa 3. — Les modalités particulières sont précisées par voie réglementaire sans préjudice des stipulations conventionnelles plus favorables.
                </p>
                <p className="p-2.5 rounded-[8px] bg-[var(--accent-wash-subtle)] border-s-2 border-[var(--accent)]">
                  <span className="block font-sans-ui text-[11px] font-semibold uppercase tracking-wider text-[var(--accent)] mb-1">
                    Nouvel alinéa (ajouté en v3)
                  </span>
                  Alinéa 4. — Toute clause contraire aux dispositions du présent article est nulle et de nul effet.
                </p>
              </>
            )}
          </div>
        </div>
      )}
    </SignatureScrollPane>
  )
}

// @feature F3.4  ComparatifTab - legal redline with Lecture continue, Côte à côte, Texte final, and multi-version changelog (§11.3)
// @tests   frontend/tests/WorkbenchTabs.test.jsx
// @demo    npm run dev
export function ComparatifTab({ article }) {
  const [viewMode, setViewMode] = useState('continue')
  const [expandedUnchanged, setExpandedUnchanged] = useState(false)
  const [expandedDeletedAlinea, setExpandedDeletedAlinea] = useState(false)
  const [showChangelog, setShowChangelog] = useState(false)

  if (!article) return null

  return (
    <SignatureScrollPane
      ticks={[
        { id: 'chg-1', label: 'Modification alinéa 2', percent: 35 },
        { id: 'chg-2', label: 'Nouvel alinéa 4', percent: 68 },
      ]}
      activeTickId="chg-1"
      className="p-5 space-y-5"
    >
      {/* Header per comparison (§11.3) */}
      <div className="rounded-[12px] bg-[var(--sunken)] border border-[var(--hairline)] p-3.5 space-y-2.5">
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <div className="text-[13.5px] font-medium text-[var(--text-1)] tabular-nums">
            Version du 12 mars 1993 (v2) → Version du 1er juillet 2004 (v3)
          </div>
          <EntityChip variant="texte" rank={2} label="Loi ‹n-mod-2›" />
        </div>

        <div className="flex items-center justify-between gap-2 flex-wrap text-[12.5px]">
          <div className="flex items-center gap-2 text-[var(--text-2)]">
            <a href="#redline-mod" className="text-[var(--accent)] hover:underline">
              2 passages modifiés
            </a>
            <span>·</span>
            <a href="#redline-add" className="text-[var(--accent)] hover:underline">
              1 alinéa ajouté
            </a>
            <span>·</span>
            <a href="#redline-del" className="text-[var(--rouille)] hover:underline">
              1 disposition transitoire supprimée
            </a>
          </div>

          <button
            type="button"
            onClick={() => setShowChangelog((v) => !v)}
            className="text-[12px] font-medium text-[var(--text-2)] hover:text-[var(--text-1)] underline cursor-pointer"
          >
            {showChangelog ? 'Masquer la chronologie' : 'Qu’est-ce qui a changé depuis 1990 ?'}
          </button>
        </div>
      </div>

      {/* View switcher (segmented): Lecture continue · Côte à côte · Texte final (§11.3) */}
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <span className="small-caps-label">MODE DE LECTURE JURIDIQUE</span>
        <div className="inline-flex rounded-[8px] p-0.5 bg-[var(--sunken)] border border-[var(--hairline)]">
          {[
            { id: 'continue', label: 'Lecture continue' },
            { id: 'cote_a_cote', label: 'Côte à côte' },
            { id: 'final', label: 'Texte final' },
          ].map((m) => (
            <button
              key={m.id}
              type="button"
              onClick={() => setViewMode(m.id)}
              className={`px-3 py-1 rounded-[6px] text-[12.5px] cursor-pointer ${
                viewMode === m.id
                  ? 'bg-[var(--raised)] text-[var(--text-1)] font-medium border border-[var(--hairline)]'
                  : 'text-[var(--text-2)] hover:text-[var(--text-1)]'
              }`}
            >
              {m.label}
            </button>
          ))}
        </div>
      </div>

      {/* Optional Multi-version vertical changelog (§11.3) */}
      {showChangelog && (
        <div className="ps-4 border-s border-[var(--hairline)] space-y-3">
          {[
            {
              ver: 'v3 · 1er juillet 2004 (actuelle)',
              amending: 'Loi ‹n-mod-2›',
              flag: false,
              summary: '2 passages modifiés · 1 nouvel alinéa',
              preview: 'Substitution de la formule ‹formule-v3› et du seuil ‹seuil-v3›.',
            },
            {
              ver: 'v2 · 12 mars 1993',
              amending: 'Ordonnance ‹n-mod›',
              flag: true,
              summary: '1 passage modifié',
              preview: 'Passage de ‹valeur-v1› à ‹valeur-v2› sous condition ‹condition-A›.',
            },
            {
              ver: 'v1 · 25 avril 1990',
              amending: 'Loi ‹n› (texte initial)',
              flag: false,
              summary: 'Adoption initiale (3 alinéas)',
              preview: 'Règle initiale fixée à ‹valeur-v1›.',
            },
          ].map((node, i) => (
            <div
              key={i}
              className="p-3 rounded-[10px] bg-[var(--raised)] border border-[var(--hairline)] space-y-1"
            >
              <div className="flex items-center justify-between gap-2 flex-wrap">
                <span className="font-medium text-[13px] text-[var(--text-1)]">{node.ver}</span>
                <div className="flex items-center gap-1.5">
                  <EntityChip variant="texte" rank={2} label={node.amending} />
                  {node.flag && (
                    <span
                      className="text-[11px] text-[var(--ambre)] inline-flex items-center gap-1"
                      title="Date de publication utilisée (E09)"
                    >
                      <Icon name="seal-verified" size={11} filled={false} />
                      <span>Date JO (E09)</span>
                    </span>
                  )}
                </div>
              </div>
              <div className="text-[12px] text-[var(--accent)]">{node.summary}</div>
              <div className="text-[12.5px] font-serif-law text-[var(--text-2)]">
                {node.preview}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Default View 1: Lecture continue (printed legal blackline, no +/- gutters, no monospace) */}
      {viewMode === 'continue' && (
        <div className="rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-6 space-y-4 font-serif-law text-[17px] leading-[29px] text-[var(--text-1)]">
          {/* First unchanged alinéa visible for orientation */}
          <p className="text-[var(--text-2)]">
            Alinéa 1er. — Tout travailleur soumis au présent dispositif bénéficie des garanties prévues au titre de ‹notion› dès la conclusion de l&apos;acte.
          </p>

          {/* Changed paragraph with 3px accent change bar in start margin (§11.3) */}
          <div
            id="redline-mod"
            className="ps-4 border-s-[3px] border-[var(--accent)] py-1"
          >
            <p>
              Alinéa 2. — La durée applicable à ‹notion› est{' '}
              <span className="redline-delete">
                <span className="sr-only">supprimé : </span>
                portée à ‹valeur-v2›
              </span>{' '}
              <span className="redline-insert">
                <span className="sr-only">inséré : </span>
                déterminée par la formule ‹formule-v3› et ne peut être inférieure au seuil de ‹seuil-v3›
              </span>{' '}
              lorsque ‹condition-A› est établie
              <span className="redline-delete">
                <span className="sr-only">supprimé : </span>, sous réserve d&apos;une notification écrite
              </span>
              .
            </p>
          </div>

          {/* Unchanged context collapsed into pill expander in R2 manner (§11.3) */}
          {!expandedUnchanged ? (
            <div className="py-1 flex justify-center font-sans-ui">
              <button
                type="button"
                onClick={() => setExpandedUnchanged(true)}
                className="px-3 py-1 rounded-full bg-[var(--sunken)] hover:bg-[var(--hover-wash)] border border-[var(--hairline)] text-[12px] text-[var(--text-2)] cursor-pointer"
              >
                ⋯ 1 alinéa inchangé (cliquer pour déployer)
              </button>
            </div>
          ) : (
            <p className="text-[var(--text-2)]">
              Alinéa 3. — Les modalités particulières sont précisées par voie réglementaire sans préjudice des stipulations conventionnelles plus favorables.
            </p>
          )}

          {/* Inserted whole alinéa on wash block with « Nouvel alinéa » label */}
          <div
            id="redline-add"
            className="ps-4 border-s-[3px] border-[var(--accent)] p-3 rounded-[8px] bg-[var(--accent-wash-subtle)]"
          >
            <div className="font-sans-ui text-[11px] font-semibold uppercase tracking-wider text-[var(--accent)] mb-1">
              Nouvel alinéa
            </div>
            <p className="redline-insert">
              <span className="sr-only">inséré : </span>
              Alinéa 4. — Toute clause contraire aux dispositions du présent article est nulle et de nul effet.
            </p>
          </div>

          {/* Deleted whole alinéa collapsed to « Alinéa supprimé » */}
          <div id="redline-del" className="font-sans-ui pt-1">
            <button
              type="button"
              onClick={() => setExpandedDeletedAlinea((v) => !v)}
              className="px-3 py-1 rounded-[8px] bg-[var(--rouille-wash)] border border-[var(--rouille-border)] text-[12px] text-[var(--rouille)] font-medium cursor-pointer"
            >
              {expandedDeletedAlinea
                ? 'Masquer l’alinéa supprimé'
                : 'Alinéa transitoire supprimé (cliquer pour lire)'}
            </button>
            {expandedDeletedAlinea && (
              <p className="mt-2 p-3 rounded-[8px] bg-[var(--rouille-wash)] font-serif-law text-[16px] redline-delete">
                <span className="sr-only">supprimé : </span>
                Ancien alinéa transitoire. — À titre transitoire, la notification écrite est adressée dans le délai de ‹délai-ancien›.
              </p>
            )}
          </div>
        </div>
      )}

      {/* View 2: Côte à côte (two aligned columns) */}
      {viewMode === 'cote_a_cote' && (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 font-serif-law text-[15.5px] leading-[25px]">
          <div className="rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-4 space-y-2.5">
            <div className="font-sans-ui small-caps-label pb-2 border-b border-[var(--hairline)]">
              VERSION DU 12 MARS 1993 (V2)
            </div>
            <p className="text-[var(--text-2)]">
              Alinéa 1er. — Tout travailleur soumis au présent dispositif bénéficie des garanties prévues…
            </p>
            <p>
              Alinéa 2. — La durée applicable à ‹notion› est{' '}
              <span className="redline-delete">portée à ‹valeur-v2›</span> lorsque la condition ‹condition-A› est réunie,{' '}
              <span className="redline-delete">sous réserve d&apos;une notification écrite</span>.
            </p>
          </div>

          <div className="rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-4 space-y-2.5">
            <div className="font-sans-ui small-caps-label pb-2 border-b border-[var(--hairline)] text-[var(--accent)]">
              VERSION DU 1ER JUILLET 2004 (V3 · EN VIGUEUR)
            </div>
            <p className="text-[var(--text-2)]">
              Alinéa 1er. — Tout travailleur soumis au présent dispositif bénéficie des garanties prévues…
            </p>
            <p>
              Alinéa 2. — La durée applicable à ‹notion› est{' '}
              <span className="redline-insert">
                déterminée par la formule ‹formule-v3› et ne peut être inférieure au seuil de ‹seuil-v3›
              </span>{' '}
              lorsque ‹condition-A› est établie.
            </p>
            <p className="redline-insert">
              Alinéa 4. — Toute clause contraire aux dispositions du présent article est nulle et de nul effet.
            </p>
          </div>
        </div>
      )}

      {/* View 3: Texte final (clean text of later version with changed passages faintly washed) */}
      {viewMode === 'final' && (
        <div className="rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-6 space-y-3 font-serif-law text-[17px] leading-[28px] text-[var(--text-1)]">
          <div className="font-sans-ui small-caps-label mb-1">
            TEXTE CONSOLIDÉ EN VIGUEUR (PASSAGES MODIFIÉS SUR FOND TEINTÉ)
          </div>
          <p>
            Alinéa 1er. — Tout travailleur soumis au présent dispositif bénéficie des garanties prévues au titre de ‹notion› dès la conclusion de l&apos;acte.
          </p>
          <p>
            Alinéa 2. — La durée applicable à ‹notion› est{' '}
            <span className="bg-[var(--accent-wash)] px-1 rounded-[4px]">
              déterminée par la formule ‹formule-v3› et ne peut être inférieure au seuil de ‹seuil-v3›
            </span>{' '}
            lorsque ‹condition-A› est établie.
          </p>
          <p>
            Alinéa 3. — Les modalités particulières sont précisées par voie réglementaire sans préjudice des stipulations conventionnelles plus favorables.
          </p>
          <p className="bg-[var(--accent-wash)] px-2 py-1 rounded-[6px]">
            Alinéa 4. — Toute clause contraire aux dispositions du présent article est nulle et de nul effet.
          </p>
        </div>
      )}
    </SignatureScrollPane>
  )
}

// @feature F5.3  PreuveTab - Proof Trace with Affirmations table, 6 verifier checks per claim, and full derivation ladder (W2)
// @tests   frontend/tests/WorkbenchTabs.test.jsx
// @demo    npm run dev
export function PreuveTab({
  turn,
  activeClaimMarker,
  onSelectClaimMarker,
  onOpenCitation,
}) {
  const answer = turn?.answer
  if (!answer) {
    return (
      <div className="p-6 text-[14px] text-[var(--text-3)]">
        Sélectionnez une réponse vérifiée pour inspecter sa trace de preuve.
      </div>
    )
  }

  const checks = answer.verifier_checks || []

  return (
    <SignatureScrollPane className="p-5 space-y-6">
      {/* Header summary (§11.4) */}
      <div className="rounded-[12px] bg-[var(--sunken)] border border-[var(--hairline)] p-3.5 flex items-center justify-between flex-wrap gap-2">
        <div className="flex items-center gap-2">
          <Icon name="seal-verified" size={18} filled className="text-[var(--accent)]" />
          <span className="font-medium text-[14px] text-[var(--text-1)] tabular-nums">
            6/6 contrôles · {(answer.short_answer || []).length} affirmation(s) ·{' '}
            {(answer.citations || []).length} article(s)
          </span>
        </div>
        <span className="font-mono-code text-[11.5px] text-[var(--accent)]">
          F5.3 · AnswerVerifier
        </span>
      </div>

      {/* Part 1: Affirmations (each sentence, its marker, verbatim quote, and 6-check mini row) */}
      <div className="space-y-3">
        <div className="small-caps-label">1 · AFFIRMATIONS ET EXTRAITS VERBATIM</div>
        {(answer.short_answer || []).map((sent, idx) => {
          const markerNum = sent.claims?.[0]?.marker || idx + 1
          const cit = (answer.citations || []).find((c) => c.marker === markerNum)
          const isSelected = activeClaimMarker === markerNum
          return (
            <div
              key={idx}
              onClick={() => onSelectClaimMarker && onSelectClaimMarker(markerNum)}
              className={`rounded-[12px] p-4 border transition-colors cursor-pointer space-y-2.5 ${
                isSelected
                  ? 'bg-[var(--accent-wash-subtle)] border-[var(--accent-border)]'
                  : 'bg-[var(--raised)] border-[var(--hairline)] hover:bg-[var(--hover-wash)]'
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-[12px] font-semibold text-[var(--accent)]">
                  Affirmation #{idx + 1} · Marqueur [{markerNum}]
                </span>
                {/* Six-check mini row of ticks */}
                <div className="flex items-center gap-1" title="6/6 contrôles réussis pour cette affirmation">
                  {[1, 2, 3, 4, 5, 6].map((chk) => (
                    <span
                      key={chk}
                      className="w-4 h-4 rounded-full bg-[var(--accent-wash)] text-[var(--accent)] text-[10px] font-bold flex items-center justify-center"
                    >
                      ✓
                    </span>
                  ))}
                </div>
              </div>

              <p className="font-serif-law text-[15.5px] leading-[24px] text-[var(--text-1)]">
                «&nbsp;{formatFr(sent.text)}.&nbsp;»
              </p>

              {cit && (
                <div className="p-2.5 rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)] text-[13px] space-y-1">
                  <div className="text-[11.5px] text-[var(--text-3)]">
                    Extrait source verbatim ({cit.text_name} · {cit.article_num} · {cit.version_badge})&nbsp;:
                  </div>
                  <div className="font-serif-law text-[var(--text-1)] bg-[var(--accent-wash)] px-1.5 py-0.5 rounded">
                    «&nbsp;{cit.supporting_sentence}&nbsp;»
                  </div>
                </div>
              )}
            </div>
          )
        })}
      </div>

      {/* The 6 deterministic checks detail list */}
      <div className="space-y-2">
        <div className="small-caps-label">2 · JOURNAL DES 6 CONTRÔLES DÉTERMINISTES (Q7)</div>
        <div className="rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] divide-y divide-[var(--hairline)]">
          {checks.map((chk) => (
            <div key={chk.id} className="p-3 flex items-start justify-between gap-3 text-[13px]">
              <div className="flex items-start gap-2.5">
                <span className="mt-0.5 w-4 h-4 rounded-full bg-[var(--accent-wash)] text-[var(--accent)] flex items-center justify-center text-[11px] font-bold shrink-0">
                  ✓
                </span>
                <div>
                  <div className="font-medium text-[var(--text-1)]">
                    Contrôle {chk.id} · {formatFr(chk.name)}
                  </div>
                  <div className="text-[12px] text-[var(--text-3)] mt-0.5">
                    {formatFr(chk.evidence)}
                  </div>
                </div>
              </div>
              <StatusPill status="conforme" label="Conforme" />
            </div>
          ))}
        </div>
      </div>

      {/* Part 3: Full Derivation Ladder when practical case */}
      {answer.derivation && (
        <div className="space-y-2.5">
          <div className="small-caps-label">3 · ARBRE DE DÉRIVATION ET RUBAN DE CALCUL (Q5)</div>
          <DerivationLadder
            derivation={answer.derivation}
            resultTile={answer.result_tile}
            onOpenCitation={onOpenCitation}
          />
        </div>
      )}
    </SignatureScrollPane>
  )
}

// @feature F6.5  SousLeCapotTab - full-size Under the hood inspector with stage list and Modèle/Code breakdown (§11.5)
// @tests   frontend/tests/WorkbenchTabs.test.jsx
// @demo    npm run dev
export function SousLeCapotTab({ turn }) {
  const stages = (turn?.work_log?.groups || []).flatMap((g) => g.stages || [])
  const [selectedId, setSelectedId] = useState(stages[0]?.id || 'Q0')
  const selectedStage = stages.find((s) => s.id === selectedId) || stages[0]

  return (
    <SignatureScrollPane className="p-5 space-y-5">
      <div className="rounded-[12px] bg-[var(--sunken)] border border-[var(--hairline)] p-3.5 flex items-center justify-between flex-wrap gap-2">
        <div>
          <div className="small-caps-label">TRANSPARENCE DU PIPELINE (Q0 → Q8)</div>
          <div className="text-[13px] text-[var(--text-2)]">
            Le modèle lit et rédige (Q1, Q6) ; le code décide, calcule et vérifie.
          </div>
        </div>
        <span className="font-mono-code text-[12px] text-[var(--accent)]">
          LLM_MODE=fake (cache)
        </span>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-12 gap-4 items-start">
        {/* Stage list on start side */}
        <div className="md:col-span-5 space-y-1">
          {stages.map((st) => {
            const active = st.id === selectedStage?.id
            const isModel = st.actor === 'model'
            return (
              <button
                key={st.id}
                type="button"
                onClick={() => setSelectedId(st.id)}
                className={`w-full flex items-center justify-between gap-2 p-2.5 rounded-[10px] text-start border transition-colors cursor-pointer ${
                  active
                    ? 'bg-[var(--raised)] border-[var(--accent-border)] text-[var(--text-1)]'
                    : 'bg-transparent border-transparent text-[var(--text-2)] hover:bg-[var(--hover-wash)]'
                }`}
              >
                <div className="flex items-center gap-2 min-w-0">
                  <span className="font-mono-code text-[12px] font-semibold text-[var(--accent)]">
                    {st.id}
                  </span>
                  <span className="truncate text-[13px]">{st.code_tag?.split('·')[1] || st.text}</span>
                </div>
                <span
                  className={`px-1.5 py-0.5 rounded text-[10.5px] font-medium ${
                    isModel
                      ? 'bg-[var(--ambre-wash)] text-[var(--ambre)]'
                      : 'bg-[var(--sunken)] text-[var(--accent)]'
                  }`}
                >
                  {isModel ? 'Modèle' : 'Code'}
                </span>
              </button>
            )
          })}
        </div>

        {/* Selected stage rich detail on end side */}
        <div className="md:col-span-7">
          {selectedStage && (
            <JuriCard
              icon={selectedStage.actor === 'model' ? 'actor-model' : 'actor-code'}
              label={`${selectedStage.id} · ${selectedStage.code_tag}`}
              actions={
                <span className="font-mono-code text-[12px] text-[var(--text-3)]">
                  {selectedStage.duration}
                </span>
              }
            >
              <StageDetailInline stage={selectedStage} underTheHood />
            </JuriCard>
          )}
        </div>
      </div>
    </SignatureScrollPane>
  )
}

// @feature F6.2  PageSourceTab - PDF page facsimile viewer with cited passage bounding box, zoom, and E03 OCR quality chip (§11.6)
// @tests   frontend/tests/WorkbenchTabs.test.jsx
// @demo    npm run dev
export function PageSourceTab({ article }) {
  const [zoom, setZoom] = useState(100)
  const [simulateLowOcr, setSimulateLowOcr] = useState(false)
  const [simulateMissingPdf, setSimulateMissingPdf] = useState(false)

  const ver = article?.versions?.[article.versions.length - 1]

  return (
    <SignatureScrollPane className="p-5 space-y-4">
      {/* Toolbar: JO issue metadata, extraction method chip, zoom controls */}
      <div className="rounded-[12px] bg-[var(--sunken)] border border-[var(--hairline)] p-3 flex items-center justify-between flex-wrap gap-2">
        <div className="flex items-center gap-2 flex-wrap">
          <span className="font-medium text-[13px] text-[var(--text-1)] tabular-nums">
            JO n° {ver?.jo_number || '‹n›'} · p. {ver?.jo_page || '‹n›'} / 24
          </span>
          {simulateLowOcr ? (
            <StatusPill status="ocr_faible" label="OCR de faible qualité (E03)" />
          ) : (
            <span className="px-2 py-0.5 rounded-full bg-[var(--raised)] border border-[var(--hairline)] text-[11.5px] font-mono-code text-[var(--text-2)]">
              Extraction : {ver?.extraction_method || 'texte'}
            </span>
          )}
        </div>

        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => setSimulateLowOcr((v) => !v)}
            className="px-2 py-1 rounded-[6px] bg-[var(--raised)] border border-[var(--hairline)] text-[11.5px] text-[var(--text-2)] cursor-pointer"
          >
            {simulateLowOcr ? 'OCR normal' : 'Tester E03 (OCR)'}
          </button>
          <button
            type="button"
            onClick={() => setSimulateMissingPdf((v) => !v)}
            className="px-2 py-1 rounded-[6px] bg-[var(--raised)] border border-[var(--hairline)] text-[11.5px] text-[var(--text-2)] cursor-pointer"
          >
            {simulateMissingPdf ? 'Afficher PDF' : 'Tester PDF absent'}
          </button>
          <button
            type="button"
            onClick={() => setZoom((z) => Math.max(80, z - 10))}
            className="w-7 h-7 rounded bg-[var(--raised)] border border-[var(--hairline)] text-[13px] cursor-pointer"
          >
            −
          </button>
          <span className="text-[12px] tabular-nums w-11 text-center">{zoom}&nbsp;%</span>
          <button
            type="button"
            onClick={() => setZoom((z) => Math.min(130, z + 10))}
            className="w-7 h-7 rounded bg-[var(--raised)] border border-[var(--hairline)] text-[13px] cursor-pointer"
          >
            +
          </button>
        </div>
      </div>

      {simulateMissingPdf ? (
        <div className="rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-8 text-center space-y-3">
          <Icon name="source-page" size={28} className="text-[var(--text-3)] mx-auto" />
          <div className="font-serif-law text-[20px] text-[var(--text-1)]">
            Copie PDF locale non présente dans le cache
          </div>
          <p className="text-[13.5px] text-[var(--text-2)] max-w-md mx-auto">
            Conformément aux règles du dépôt (aucun PDF brut commité sous Git), vous pouvez consulter le numéro directement sur le portail officiel du Secrétariat général du Gouvernement.
          </p>
          <a
            href="https://www.joradp.dz"
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 text-[13.5px] font-medium text-[var(--accent)] hover:underline"
          >
            <span>Ouvrir sur joradp.dz (lien externe) →</span>
          </a>
        </div>
      ) : (
        /* Faithful JORADP page facsimile with soft accent bounding box */
        <div
          style={{ transform: `scale(${zoom / 100})`, transformOrigin: 'top center' }}
          className="rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-6 sm:p-8 shadow-sm space-y-4 font-serif-law transition-transform"
        >
          <div className="text-center border-b-2 border-[var(--text-1)] pb-3 space-y-0.5">
            <div className="text-[11px] font-sans-ui uppercase tracking-widest text-[var(--text-3)]">
              FAC-SIMILÉ DE DÉMONSTRATION [FAKE FIXTURE]
            </div>
            <div className="text-[18px] font-semibold tracking-wide text-[var(--text-1)]">
              JOURNAL OFFICIEL DE LA RÉPUBLIQUE ALGÉRIENNE
            </div>
            <div className="text-[12px] text-[var(--text-2)] flex justify-between pt-1">
              <span>N° {ver?.jo_number || '‹n›'}</span>
              <span>{ver?.valid_from_display || '‹date›'}</span>
              <span>Page {ver?.jo_page || '‹n›'}</span>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-5 text-[13.5px] leading-[21px] text-[var(--text-2)]">
            <div className="space-y-3">
              <div className="font-semibold text-[var(--text-1)]">
                {article?.text_short} — {article?.title}
              </div>
              <p>
                Art. ‹n−1›. — [Texte de contexte environnant sur la page source permettant de vérifier l&apos;ancrage physique de l&apos;article extrait.]
              </p>

              {/* Highlighted Bounding Box around cited article */}
              <div className="relative p-3 rounded-[8px] bg-[var(--accent-wash)] border-2 border-[var(--accent)] text-[var(--text-1)] space-y-1.5">
                <span className="absolute -top-2.5 end-2 px-1.5 py-0.5 rounded bg-[var(--accent)] text-[#FAF9F6] font-sans-ui text-[10px] font-semibold">
                  Passage cité · Art. {article?.number}
                </span>
                {(ver?.paragraphs || []).map((p, i) => (
                  <p key={i}>{p}</p>
                ))}
              </div>
            </div>

            <div className="space-y-3 opacity-75">
              <p>
                Art. ‹n+1›. — [Colonne adjacente du Journal officiel reproduite à titre de mise en situation pour l&apos;inspection visuelle par le relecteur.]
              </p>
              <p>
                Art. ‹n+2›. — Les modalités d&apos;application du présent chapitre sont précisées en tant que de besoin par décret exécutif.
              </p>
            </div>
          </div>
        </div>
      )}
    </SignatureScrollPane>
  )
}
