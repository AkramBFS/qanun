import { useState } from 'react'
import { Icon } from '../primitives/Icons'
import {
  RankDot,
  EntityChip,
  StatusPill,
  SignatureScrollPane,
} from '../primitives/Primitives'
import { TimeMachineTab } from '../pane/WorkbenchTabs'
import { useLocale } from '../../i18n'

// @feature F3.3  BibliothequePage - corpus browser with Index of texts and 3-column Reader (ToC + sticky Time Machine + Context)
// @tests   frontend/tests/BibliothequePage.test.jsx
// @demo    npm run dev
export function BibliothequePage({
  corpusTexts = [],
  articles = [],
  onOpenPaneTab,
}) {
  const { t, localize } = useLocale()
  const [mode, setMode] = useState('index') // 'index' | 'reader'
  const [selectedTextId, setSelectedTextId] = useState(
    corpusTexts[1]?.id || 'fake-txt-90-11'
  )
  const [selectedArtId, setSelectedArtId] = useState(
    articles[0]?.id || 'fake-art-1'
  )
  const [rankFilter, setRankFilter] = useState('all')
  const [statusFilter, setStatusFilter] = useState('all')
  const [searchQuery, setSearchQuery] = useState('')

  const filteredTexts = corpusTexts.filter((txt) => {
    if (rankFilter !== 'all' && String(txt.rank) !== String(rankFilter))
      return false
    if (statusFilter !== 'all' && txt.status !== statusFilter) return false
    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase()
      return (
        localize(txt.title).toLowerCase().includes(q) ||
        localize(txt.short_title).toLowerCase().includes(q) ||
        String(txt.number || '').toLowerCase().includes(q)
      )
    }
    return true
  })

  const currentText =
    corpusTexts.find((txt) => txt.id === selectedTextId) ||
    corpusTexts[1] ||
    corpusTexts[0]
  const currentArticle =
    articles.find((a) => a.id === selectedArtId) || articles[0]
  const currentVer =
    currentArticle?.versions?.[currentArticle.versions.length - 1]

  const openReaderForText = (textId) => {
    setSelectedTextId(textId)
    const firstArt =
      articles.find((a) => a.text_id === textId) || articles[0]
    if (firstArt) setSelectedArtId(firstArt.id)
    setMode('reader')
  }

  return (
    <SignatureScrollPane className="p-6 max-w-[1280px] mx-auto w-full space-y-6">
      {/* Page Header + Breadcrumb mode switcher */}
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
              {t('library.breadcrumb')}
            </button>
            {mode === 'reader' && (
              <>
                <span>›</span>
                <span className="text-[var(--text-1)] font-medium">
                  {localize(currentText?.short_title)} ({t('library.readerSuffix')})
                </span>
              </>
            )}
          </div>
          <h1 className="font-serif-law text-[28px] leading-[34px] text-[var(--text-1)]">
            {mode === 'index'
              ? t('library.titleIndex')
              : `${localize(currentText?.short_title)} — ${t('library.titleReaderSuffix')}`}
          </h1>
          <p className="text-[14px] text-[var(--text-2)] mt-0.5">
            {mode === 'index'
              ? t('library.subtitleIndex')
              : t('library.subtitleReader')}
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setMode(mode === 'index' ? 'reader' : 'index')}
            className="btn-secondary h-9 px-3.5 text-[13px]"
          >
            <Icon name={mode === 'index' ? 'section' : 'library'} size={15} />
            <span>
              {mode === 'index'
                ? t('library.openReader')
                : t('library.backToIndex')}
            </span>
          </button>
        </div>
      </div>

      {/* Mode 1: Index of texts */}
      {mode === 'index' && (
        <div className="space-y-4">
          {/* Search + Filter pills */}
          <div className="flex items-center justify-between gap-3 flex-wrap">
            <div className="input-shell flex-1 min-w-[240px] max-w-md h-9 px-3 rounded-[8px] flex items-center gap-2">
              <span className="text-[var(--text-3)] shrink-0">
                <Icon name="search" size={16} />
              </span>
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder={t('library.searchPlaceholder')}
                className="w-full bg-transparent text-[13.5px] text-[var(--text-1)]"
              />
            </div>

            <div className="flex items-center gap-1.5 flex-wrap">
              {[
                { id: 'all', label: t('library.allRanks') },
                { id: '1', label: t('library.rank1') },
                { id: '2', label: t('library.rank2') },
                { id: '3', label: t('library.rank3') },
                { id: '4', label: t('library.rank4') },
                { id: '5', label: t('library.rank5') },
              ].map((rf) => (
                <button
                  key={rf.id}
                  type="button"
                  onClick={() => setRankFilter(rf.id)}
                  className={`btn-chip px-3 py-1 text-[12.5px] ${
                    rankFilter === rf.id ? 'btn-chip-active' : ''
                  }`}
                >
                  {rf.label}
                </button>
              ))}

              {[
                { id: 'all', label: t('library.allStatus') },
                { id: 'en_vigueur', label: t('library.statusInForce') },
                { id: 'partiellement_modifie', label: t('library.statusModified') },
                { id: 'abroge', label: t('library.statusAbrogated') },
              ].map((sf) => (
                <button
                  key={sf.id}
                  type="button"
                  onClick={() => setStatusFilter(sf.id)}
                  className={`btn-chip px-3 py-1 text-[12.5px] ${
                    statusFilter === sf.id ? 'btn-chip-active' : ''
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
              {t('library.emptyFilter')}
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
                        {localize(txt.rank_label)}
                      </span>
                      <span className="text-[var(--hairline)]">·</span>
                      <span className="text-[12px] text-[var(--text-3)] tabular-nums">
                        {t('library.publishedOn')} {txt.pub_date} (JO n° {txt.jo_number})
                      </span>
                    </div>
                    <div
                      className="font-serif-law text-[18px] leading-[26px] text-[var(--text-1)]"
                      lang="fr"
                    >
                      {localize(txt.title)}
                    </div>
                    <div className="flex items-center gap-1.5 flex-wrap pt-0.5">
                      {(txt.concepts || []).map((c, idx) => (
                        <EntityChip key={idx} variant="concept" label={c} />
                      ))}
                    </div>
                  </div>

                  {/* Right side: status pill, article/version counts, validation completeness bar */}
                  <div className="flex items-center gap-5 shrink-0">
                    <div className="text-end text-[12.5px] text-[var(--text-2)] tabular-nums">
                      <div>
                        {txt.articles_count} {t('library.articles')}
                      </div>
                      <div className="text-[var(--text-3)]">
                        {txt.versions_count} {t('library.versionsTracked')}
                      </div>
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
                          <span>{t('library.validated')}</span>
                        </span>
                        <span>{txt.validated_pct}%</span>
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
                          ? t('status.interpretation')
                          : txt.status === 'en_vigueur'
                            ? t('status.en_vigueur')
                            : txt.status === 'abroge'
                              ? t('status.abroge')
                              : t('status.partiellement_modifie')
                      }
                    />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Mode 2: Three-Column Reader (ToC · Article with sticky chronograph · Context) */}
      {mode === 'reader' && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
          {/* Column 1: Table of Contents tree */}
          <div className="lg:col-span-3 rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-3.5 space-y-3">
            <div className="small-caps-label">{t('library.toc')}</div>
            <div className="space-y-2 text-[13px]">
              <div className="font-medium text-[var(--text-2)]">
                {t('library.generalProvisions')}
              </div>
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
                        Art. {art.number} — {localize(art.title)}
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

          {/* Column 2: Article reader with embedded Chronograph / Time Machine */}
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
            <div className="flex items-center justify-between gap-2 flex-wrap">
              <span className="small-caps-label">{t('library.contextRelations')}</span>
              <button
                type="button"
                onClick={() =>
                  onOpenPaneTab &&
                  onOpenPaneTab('citation', { artId: currentArticle?.id })
                }
                className="text-[12px] text-[var(--accent)] hover:underline cursor-pointer"
              >
                {t('library.detachToPanel')}
              </button>
            </div>

            <div className="space-y-2 text-[13px]">
              <div>
                <span className="text-[var(--text-3)]">
                  {t('library.introducedBy')} :{' '}
                </span>
                <span className="font-medium text-[var(--text-1)]">
                  {localize(currentVer?.introduced_by)}
                </span>
              </div>
              <div>
                <span className="text-[var(--text-3)]">
                  {t('library.joRef')} :{' '}
                </span>
                <span className="tabular-nums">
                  JO n° {currentVer?.jo_number} · p. {currentVer?.jo_page}
                </span>
              </div>
            </div>

            <div className="space-y-2 pt-2 border-t border-[var(--hairline)]">
              <div className="text-[12px] font-medium text-[var(--text-2)]">
                {t('library.relationsList')} :
              </div>
              {(currentArticle?.relations || []).length === 0 ? (
                <div className="text-[12.5px] text-[var(--text-3)]">
                  {t('library.noRelations')}
                </div>
              ) : (
                (currentArticle?.relations || []).map((r) => (
                  <div
                    key={r.id}
                    className="p-2.5 rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)] text-[12.5px] space-y-1"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-mono-code text-[var(--ardoise)]">
                        {r.type}
                      </span>
                      <span className="text-[11px] text-[var(--text-3)]">
                        {r.effective_date}
                      </span>
                    </div>
                    <div className="font-medium text-[var(--text-1)]">
                      {localize(r.source_text)}
                    </div>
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
