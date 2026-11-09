import { useState } from 'react'
import { Icon } from '../primitives/Icons'
import {
  RankDot,
  EntityChip,
  StatusPill,
  SignatureScrollPane,
} from '../primitives/Primitives'
import { TimeMachineTab } from '../pane/WorkbenchTabs'

// @feature F3.3  BibliothequePage - corpus browser with Index of texts and 3-column Reader (ToC + sticky Time Machine + Context)
// @tests   frontend/tests/BibliothequePage.test.jsx
// @demo    npm run dev
export function BibliothequePage({
  corpusTexts = [],
  articles = [],
  onOpenPaneTab,
}) {
  const [mode, setMode] = useState('index') // 'index' | 'reader'
  const [selectedTextId, setSelectedTextId] = useState(corpusTexts[1]?.id || 'fake-txt-90-11')
  const [selectedArtId, setSelectedArtId] = useState(articles[0]?.id || 'fake-art-1')
  const [rankFilter, setRankFilter] = useState('all')
  const [statusFilter, setStatusFilter] = useState('all')
  const [searchQuery, setSearchQuery] = useState('')

  const filteredTexts = corpusTexts.filter((t) => {
    if (rankFilter !== 'all' && String(t.rank) !== String(rankFilter)) return false
    if (statusFilter !== 'all' && t.status !== statusFilter) return false
    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase()
      return (
        t.title.toLowerCase().includes(q) ||
        t.short_title.toLowerCase().includes(q) ||
        t.number.toLowerCase().includes(q)
      )
    }
    return true
  })

  const currentText =
    corpusTexts.find((t) => t.id === selectedTextId) || corpusTexts[1] || corpusTexts[0]
  const currentArticle =
    articles.find((a) => a.id === selectedArtId) || articles[0]
  const currentVer =
    currentArticle?.versions?.[currentArticle.versions.length - 1]

  const openReaderForText = (textId) => {
    setSelectedTextId(textId)
    const firstArt = articles.find((a) => a.text_id === textId) || articles[0]
    if (firstArt) setSelectedArtId(firstArt.id)
    setMode('reader')
  }

  return (
    <SignatureScrollPane className="p-6 max-w-[1280px] mx-auto w-full space-y-6">
      {/* Page Header + Breadcrumb mode switcher (§12) */}
      <div className="flex items-end justify-between gap-4 flex-wrap pb-4 border-b border-[var(--hairline)]">
        <div>
          <div className="flex items-center gap-2 text-[13px] text-[var(--text-3)] mb-1">
            <button
              type="button"
              onClick={() => setMode('index')}
              className={`hover:text-[var(--text-1)] cursor-pointer ${
                mode === 'index' ? 'font-semibold text-[var(--text-1)]' : ''
              }`}
            >
              Bibliothèque du corpus
            </button>
            {mode === 'reader' && (
              <>
                <span>›</span>
                <span className="text-[var(--text-1)] font-medium">
                  {currentText?.short_title} (Lecteur)
                </span>
              </>
            )}
          </div>
          <h1 className="font-serif-law text-[28px] leading-[34px] text-[var(--text-1)]">
            {mode === 'index'
              ? 'Bibliothèque des textes officiels'
              : `${currentText?.short_title} — Lecteur chronologique`}
          </h1>
          <p className="text-[14px] text-[var(--text-2)] mt-0.5">
            {mode === 'index'
              ? 'Consultez les textes classés par rang de norme, leur statut de vigueur et leur taux de validation.'
              : 'Naviguez dans la hiérarchie des articles et déplacez le curseur temporel pour comparer les versions.'}
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setMode(mode === 'index' ? 'reader' : 'index')}
            className="h-9 px-3.5 rounded-[8px] bg-[var(--raised)] hover:bg-[var(--hover-wash)] border border-[var(--hairline)] text-[13px] font-medium text-[var(--text-1)] inline-flex items-center gap-2 cursor-pointer"
          >
            <Icon name={mode === 'index' ? 'section' : 'library'} size={15} />
            <span>{mode === 'index' ? 'Ouvrir le lecteur 3 colonnes' : "Retour à l'index"}</span>
          </button>
        </div>
      </div>

      {/* Mode 1: Index of texts (§12.1) */}
      {mode === 'index' && (
        <div className="space-y-4">
          {/* Search + Filter pills: rang · statut */}
          <div className="flex items-center justify-between gap-3 flex-wrap">
            <div className="relative flex-1 min-w-[240px] max-w-md">
              <span className="absolute start-3 top-1/2 -translate-y-1/2 text-[var(--text-3)]">
                <Icon name="search" size={16} />
              </span>
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Rechercher un texte ou un numéro d'article (ex. 90-11, art. 33 bis)…"
                className="w-full h-9 ps-9 pe-3 rounded-[8px] bg-[var(--raised)] border border-[var(--hairline)] text-[13.5px] text-[var(--text-1)]"
              />
            </div>

            <div className="flex items-center gap-1.5 flex-wrap">
              {[
                { id: 'all', label: 'Tous les rangs' },
                { id: '1', label: 'Rang 1 · Constitution' },
                { id: '2', label: 'Rang 2 · Loi / Ord.' },
                { id: '3', label: 'Rang 3 · Décret' },
                { id: '4', label: 'Rang 4 · Arrêté' },
                { id: '5', label: 'Rang 5 · Circulaire' },
              ].map((rf) => (
                <button
                  key={rf.id}
                  type="button"
                  onClick={() => setRankFilter(rf.id)}
                  className={`px-3 py-1 rounded-full text-[12.5px] border transition-colors cursor-pointer ${
                    rankFilter === rf.id
                      ? 'bg-[var(--sunken)] text-[var(--text-1)] border-[var(--text-3)] font-medium'
                      : 'bg-[var(--raised)] text-[var(--text-2)] border-[var(--hairline)] hover:text-[var(--text-1)]'
                  }`}
                >
                  {rf.label}
                </button>
              ))}

              {[
                { id: 'all', label: 'Tout statut' },
                { id: 'en_vigueur', label: 'En vigueur' },
                { id: 'partiellement_modifie', label: 'Modifié' },
                { id: 'abroge', label: 'Abrogé' },
              ].map((sf) => (
                <button
                  key={sf.id}
                  type="button"
                  onClick={() => setStatusFilter(sf.id)}
                  className={`px-3 py-1 rounded-full text-[12.5px] border transition-colors cursor-pointer ${
                    statusFilter === sf.id
                      ? 'bg-[var(--sunken)] text-[var(--text-1)] border-[var(--text-3)] font-medium'
                      : 'bg-[var(--raised)] text-[var(--text-2)] border-[var(--hairline)] hover:text-[var(--text-1)]'
                  }`}
                >
                  {sf.label}
                </button>
              ))}
            </div>
          </div>

          {/* List of texts */}
          {filteredTexts.length === 0 ? (
            <div className="rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-8 text-center text-[14px] text-[var(--text-3)]">
              Aucun texte ne correspond à ces filtres.
            </div>
          ) : (
            <div className="rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] divide-y divide-[var(--hairline)]">
              {filteredTexts.map((txt) => (
                <div
                  key={txt.id}
                  onClick={() => openReaderForText(txt.id)}
                  className="p-4 hover:bg-[var(--hover-wash)] transition-colors cursor-pointer flex items-center justify-between gap-4 flex-wrap"
                >
                  <div className="space-y-1 min-w-[260px] flex-1">
                    <div className="flex items-center gap-2 flex-wrap">
                      <RankDot rank={txt.rank} />
                      <span className="text-[12px] font-medium text-[var(--text-2)]">
                        {txt.rank_label}
                      </span>
                      <span className="text-[var(--hairline)]">·</span>
                      <span className="text-[12px] text-[var(--text-3)] tabular-nums">
                        Publié le {txt.pub_date} (JO n° {txt.jo_number})
                      </span>
                    </div>
                    <div className="font-serif-law text-[18px] leading-[26px] text-[var(--text-1)]">
                      {txt.title}
                    </div>
                    <div className="flex items-center gap-1.5 flex-wrap pt-0.5">
                      {(txt.concepts || []).map((c, idx) => (
                        <EntityChip key={idx} variant="concept" label={c} />
                      ))}
                    </div>
                  </div>

                  {/* Right side: status pill, article/version counts, validation completeness bar with seal */}
                  <div className="flex items-center gap-5 shrink-0">
                    <div className="text-end text-[12.5px] text-[var(--text-2)] tabular-nums">
                      <div>{txt.articles_count} articles</div>
                      <div className="text-[var(--text-3)]">{txt.versions_count} versions suivies</div>
                    </div>

                    <div className="w-28 space-y-1">
                      <div className="flex items-center justify-between text-[11.5px] text-[var(--text-2)] tabular-nums">
                        <span className="inline-flex items-center gap-1">
                          <Icon
                            name="seal-verified"
                            size={12}
                            filled={txt.validated_pct === 100}
                            className="text-[var(--accent)]"
                          />
                          <span>Validé</span>
                        </span>
                        <span>{txt.validated_pct}&nbsp;%</span>
                      </div>
                      <div className="h-1.5 w-full rounded-full bg-[var(--sunken)] overflow-hidden">
                        <div
                          className="h-full bg-[var(--accent)] rounded-full"
                          style={{ width: `${txt.validated_pct}%` }}
                        />
                      </div>
                    </div>

                    <StatusPill
                      status={txt.status}
                      label={
                        txt.rank === 5
                          ? 'Interprétation'
                          : txt.status === 'en_vigueur'
                            ? 'En vigueur'
                            : txt.status === 'abroge'
                              ? 'Abrogé'
                              : 'Partiellement modifié'
                      }
                    />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Mode 2: Three-Column Reader (ToC · Article with sticky chronograph · Context) (§12.2) */}
      {mode === 'reader' && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
          {/* Column 1: Table of Contents tree */}
          <div className="lg:col-span-3 rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-3.5 space-y-3">
            <div className="small-caps-label">TABLE DES MATIÈRES</div>
            <div className="space-y-2 text-[13px]">
              <div className="font-medium text-[var(--text-2)]">Titre ‹I› — Dispositions générales</div>
              <div className="ps-2 border-s border-[var(--hairline)] space-y-1.5">
                {articles.map((art) => {
                  const active = art.id === currentArticle?.id
                  const vCount = (art.versions || []).length
                  return (
                    <button
                      key={art.id}
                      type="button"
                      onClick={() => setSelectedArtId(art.id)}
                      className={`w-full flex items-center justify-between gap-2 px-2.5 py-1.5 rounded-[8px] text-start transition-colors cursor-pointer ${
                        active
                          ? 'bg-[var(--sunken)] text-[var(--text-1)] font-medium'
                          : 'text-[var(--text-2)] hover:bg-[var(--hover-wash)]'
                      }`}
                    >
                      <span className="truncate">
                        Art. {art.number} — {art.title}
                      </span>
                      {vCount > 1 && (
                        <span className="px-1.5 py-0.5 rounded-full bg-[var(--accent-wash)] text-[var(--accent)] text-[10.5px] font-mono-code shrink-0">
                          {vCount} v.
                        </span>
                      )}
                    </button>
                  )
                })}
              </div>
            </div>
          </div>

          {/* Column 2: Article reader with embedded sticky Chronograph / Time Machine */}
          <div className="lg:col-span-6 rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] overflow-hidden">
            <TimeMachineTab
              article={currentArticle}
              onSwitchTab={(tab) =>
                onOpenPaneTab && onOpenPaneTab(tab, { artId: currentArticle?.id })
              }
            />
          </div>

          {/* Column 3: Context (relations, introduced-by, pop into workbench pane) */}
          <div className="lg:col-span-3 rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-4 space-y-4">
            <div className="flex items-center justify-between">
              <span className="small-caps-label">CONTEXTE & RELATIONS</span>
              <button
                type="button"
                onClick={() =>
                  onOpenPaneTab && onOpenPaneTab('citation', { artId: currentArticle?.id })
                }
                className="text-[12px] text-[var(--accent)] hover:underline cursor-pointer"
              >
                Détacher dans le panneau →
              </button>
            </div>

            <div className="space-y-2 text-[13px]">
              <div>
                <span className="text-[var(--text-3)]">Introduit par&nbsp;: </span>
                <span className="font-medium text-[var(--text-1)]">
                  {currentVer?.introduced_by}
                </span>
              </div>
              <div>
                <span className="text-[var(--text-3)]">Référence JO&nbsp;: </span>
                <span className="tabular-nums">
                  JO n° {currentVer?.jo_number} · p. {currentVer?.jo_page}
                </span>
              </div>
            </div>

            <div className="space-y-2 pt-2 border-t border-[var(--hairline)]">
              <div className="text-[12px] font-medium text-[var(--text-2)]">
                Relations sortantes / entrantes&nbsp;:
              </div>
              {(currentArticle?.relations || []).length === 0 ? (
                <div className="text-[12.5px] text-[var(--text-3)]">
                  Aucune relation directe enregistrée.
                </div>
              ) : (
                (currentArticle?.relations || []).map((r) => (
                  <div
                    key={r.id}
                    className="p-2.5 rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)] text-[12.5px] space-y-1"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-mono-code text-[var(--ardoise)]">{r.type}</span>
                      <span className="text-[11px] text-[var(--text-3)]">{r.effective_date}</span>
                    </div>
                    <div className="font-medium text-[var(--text-1)]">{r.source_text}</div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}
    </SignatureScrollPane>
  )
}
