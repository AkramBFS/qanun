import { useState, useEffect } from 'react'
import { Icon } from '../primitives/Icons'
import {
  RankDot,
  StatusPill,
  SignatureScrollPane,
  LoadingState,
  EmptyState,
  ErrorState,
} from '../primitives/Primitives'
import { TimeMachineTab } from '../pane/WorkbenchTabs'
import { useLocale } from '../../i18n'
import {
  formatRefKeyLabel,
  formatTextDisplayTitle,
  getArticleDetail,
  getTextDetail,
  listTexts,
} from '../../api/client'
import { buildCitationView } from '../../api/adapters'

// @feature F3.3  BibliothequePage - live corpus browser (GET /api/texts) and 3-column article reader
// @tests   frontend/tests/BibliothequePage.test.jsx
// @demo    npm run dev
export function BibliothequePage({
  initialTextRefKey = null,
  onOpenPaneTab,
  onCompareVersions,
}) {
  /**
   * Browse real legal texts from GET /api/texts and read any text's structural units, articles, and timeline.
   *
   * Example:
   *   <BibliothequePage initialTextRefKey="loi-90-11" onOpenPaneTab={handleOpenPaneTab} />
   */
  const { t } = useLocale()
  const [mode, setMode] = useState(initialTextRefKey ? 'reader' : 'index')
  const [selectedTextRefKey, setSelectedTextRefKey] = useState(initialTextRefKey)
  const [selectedArticleNumber, setSelectedArticleNumber] = useState(null)
  const [rankFilter, setRankFilter] = useState('all')
  const [langFilter, setLangFilter] = useState('all')
  const [statusFilter, setStatusFilter] = useState('all')
  const [searchQuery, setSearchQuery] = useState('')
  const [articleFilter, setArticleFilter] = useState('')

  const [textsRetry, setTextsRetry] = useState(0)
  const [textsState, setTextsState] = useState({
    fetchId: -1,
    items: [],
    error: null,
  })

  const [textRetry, setTextRetry] = useState(0)
  const [textDetailState, setTextDetailState] = useState({
    key: null,
    data: null,
    error: null,
  })

  const [artRetry, setArtRetry] = useState(0)
  const [artDetailState, setArtDetailState] = useState({
    key: null,
    data: null,
    error: null,
  })

  useEffect(() => {
    const controller = new AbortController()
    const currentFetchId = textsRetry
    listTexts({ limit: 100, signal: controller.signal })
      .then((res) => {
        setTextsState({
          fetchId: currentFetchId,
          items: res?.items || [],
          error: null,
        })
      })
      .catch((err) => {
        if (err?.name === 'AbortError') return
        setTextsState({ fetchId: currentFetchId, items: [], error: err })
      })
    return () => controller.abort()
  }, [textsRetry])

  const corpusTexts = textsState.items
  const textsLoading = textsState.fetchId !== textsRetry
  const textsError = textsState.fetchId === textsRetry ? textsState.error : null

  const activeTextRefKey =
    selectedTextRefKey || corpusTexts[0]?.ref_key || null
  const textFetchKey =
    mode === 'reader' && activeTextRefKey
      ? `${activeTextRefKey}#${textRetry}`
      : null

  useEffect(() => {
    if (!textFetchKey || !activeTextRefKey) return
    const controller = new AbortController()
    getTextDetail(activeTextRefKey, { signal: controller.signal })
      .then((res) => {
        setTextDetailState({ key: textFetchKey, data: res, error: null })
      })
      .catch((err) => {
        if (err?.name === 'AbortError') return
        setTextDetailState({ key: textFetchKey, data: null, error: err })
      })
    return () => controller.abort()
  }, [textFetchKey, activeTextRefKey])

  const textDetailLoading = Boolean(
    textFetchKey && textDetailState.key !== textFetchKey
  )
  const textDetailError =
    textDetailState.key === textFetchKey ? textDetailState.error : null
  const textDetail =
    textDetailState.key === textFetchKey ? textDetailState.data : null

  const textArticles = textDetail?.articles || []
  const activeArtNum =
    selectedArticleNumber &&
    textArticles.some((a) => a.number === selectedArticleNumber)
      ? selectedArticleNumber
      : textArticles[0]?.number || null

  const artFetchKey =
    mode === 'reader' && activeTextRefKey && activeArtNum
      ? `${activeTextRefKey}#${activeArtNum}#${artRetry}`
      : null

  useEffect(() => {
    if (!artFetchKey || !activeTextRefKey || !activeArtNum) return
    const controller = new AbortController()
    getArticleDetail(activeTextRefKey, activeArtNum, {
      signal: controller.signal,
    })
      .then((res) => {
        setArtDetailState({ key: artFetchKey, data: res, error: null })
      })
      .catch((err) => {
        if (err?.name === 'AbortError') return
        setArtDetailState({ key: artFetchKey, data: null, error: err })
      })
    return () => controller.abort()
  }, [artFetchKey, activeTextRefKey, activeArtNum])

  const artLoading = Boolean(artFetchKey && artDetailState.key !== artFetchKey)
  const artError = artDetailState.key === artFetchKey ? artDetailState.error : null
  const rawArtDetail =
    artDetailState.key === artFetchKey ? artDetailState.data : null

  const citationView = rawArtDetail
    ? buildCitationView(rawArtDetail, textDetail, null, '')
    : null

  const filteredTexts = corpusTexts.filter((txt) => {
    if (rankFilter !== 'all' && String(txt.norm_rank) !== String(rankFilter)) {
      return false
    }
    if (langFilter !== 'all' && txt.language !== langFilter) {
      return false
    }
    if (statusFilter === 'en_vigueur' && txt.in_force_count === 0) {
      return false
    }
    if (statusFilter === 'abroge' && txt.in_force_count > 0) {
      return false
    }
    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase()
      return (
        (txt.title || '').toLowerCase().includes(q) ||
        (txt.ref_key || '').toLowerCase().includes(q) ||
        String(txt.number || '').toLowerCase().includes(q) ||
        (txt.kind || '').toLowerCase().includes(q)
      )
    }
    return true
  })

  const currentSummary =
    corpusTexts.find((txt) => txt.ref_key === activeTextRefKey) ||
    textDetail?.text ||
    null

  const currentTitle = currentSummary
    ? formatTextDisplayTitle(
        currentSummary.ref_key || activeTextRefKey,
        currentSummary.title,
        currentSummary.number
      )
    : activeTextRefKey
      ? formatRefKeyLabel(activeTextRefKey)
      : t('topbar.pageLibrary')

  const openReaderForText = (refKey) => {
    setSelectedTextRefKey(refKey)
    setSelectedArticleNumber(null)
    setArticleFilter('')
    setMode('reader')
  }

  const filteredArticles = textArticles.filter((art) => {
    if (!articleFilter.trim()) return true
    const q = articleFilter.toLowerCase()
    return (
      String(art.number || '').toLowerCase().includes(q) ||
      (art.heading_path || '').toLowerCase().includes(q)
    )
  })

  const structuralUnits = textDetail?.structural_units || []
  const textRelations = textDetail?.relations || []
  const activeArticleCanonicalRef =
    activeTextRefKey && activeArtNum ? `${activeTextRefKey}#${activeArtNum}` : null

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
                  {currentTitle} ({t('library.readerSuffix')})
                </span>
              </>
            )}
          </div>
          <h1 className="font-serif-law text-[28px] leading-[34px] text-[var(--text-1)]">
            {mode === 'index'
              ? t('library.titleIndex')
              : `${currentTitle} — ${t('library.readerSuffix')}`}
          </h1>
          <p className="text-[14px] text-[var(--text-2)] mt-0.5">
            {mode === 'index' ? t('library.subtitleIndex') : t('library.subtitleReader')}
          </p>
        </div>

        {corpusTexts.length > 0 && (
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setMode(mode === 'index' ? 'reader' : 'index')}
              className="btn-secondary h-9 px-3.5 text-[13px]"
            >
              <Icon name={mode === 'index' ? 'section' : 'library'} size={15} />
              <span>
                {mode === 'index' ? t('library.openReader') : t('library.backToIndex')}
              </span>
            </button>
          </div>
        )}
      </div>

      {/* Mode 1: Index of texts */}
      {mode === 'index' && (
        <div className="space-y-4">
          {textsLoading ? (
            <LoadingState />
          ) : textsError ? (
            <ErrorState
              body={textsError.message || String(textsError)}
              onRetry={() => setTextsRetry((n) => n + 1)}
            />
          ) : corpusTexts.length === 0 ? (
            <EmptyState
              icon="library"
              title={t('library.emptyCorpusTitle')}
              body={t('library.emptyCorpusBody')}
            />
          ) : (
            <>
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
                    { id: 'all', label: t('library.allLanguages') },
                    { id: 'fr', label: t('library.langFr') },
                    { id: 'ar', label: t('library.langAr') },
                  ].map((lf) => (
                    <button
                      key={lf.id}
                      type="button"
                      onClick={() => setLangFilter(lf.id)}
                      className={`btn-chip px-3 py-1 text-[12.5px] ${
                        langFilter === lf.id ? 'btn-chip-active' : ''
                      }`}
                    >
                      {lf.label}
                    </button>
                  ))}

                  {[
                    { id: 'all', label: t('library.allStatus') },
                    { id: 'en_vigueur', label: t('library.statusInForce') },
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

              {filteredTexts.length === 0 ? (
                <div className="rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-8 text-center text-[14px] text-[var(--text-3)]">
                  {t('library.emptyFilter')}
                </div>
              ) : (
                <div className="space-y-3">
                  {filteredTexts.map((txt) => {
                    const isStub = txt.article_count === 0
                    const isAbrogatedAll =
                      txt.article_count > 0 && txt.in_force_count === 0
                    const statusKey = isStub
                      ? 'a_relire'
                      : isAbrogatedAll
                        ? 'abroge'
                        : txt.norm_rank === 5
                          ? 'interpretation'
                          : 'en_vigueur'
                    const displayTitle = formatTextDisplayTitle(
                      txt.ref_key,
                      txt.title,
                      txt.number
                    )
                    const rankTitleKey = `rank.${txt.norm_rank || 2}.title`
                    const joStr = [
                      txt.date_signed ? `${t('library.publishedOn')} ${txt.date_signed}` : null,
                      txt.jo_year || txt.jo_number
                        ? `(JO ${txt.jo_year || ''} n° ${txt.jo_number || '—'})`
                        : null,
                    ]
                      .filter(Boolean)
                      .join(' ')

                    return (
                      <div
                        key={txt.ref_key}
                        role="button"
                        tabIndex={0}
                        onClick={() => openReaderForText(txt.ref_key)}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter' || e.key === ' ') {
                            e.preventDefault()
                            openReaderForText(txt.ref_key)
                          }
                        }}
                        className="rounded-[14px] bg-[var(--raised)] border border-[var(--hairline)] p-4 hover:bg-[var(--hover-wash)] transition-colors cursor-pointer flex items-center justify-between gap-4 flex-wrap"
                      >
                        <div className="space-y-1 min-w-[260px] flex-1">
                          <div className="flex items-center gap-2 flex-wrap">
                            <RankDot rank={txt.norm_rank} />
                            <span className="text-[12px] font-medium text-[var(--text-2)]">
                              {t(rankTitleKey)}
                            </span>
                            {joStr && (
                              <>
                                <span className="text-[var(--hairline)]">·</span>
                                <span className="text-[12px] text-[var(--text-3)] tabular-nums">
                                  {joStr}
                                </span>
                              </>
                            )}
                            <span className="px-1.5 py-0.2 rounded bg-[var(--sunken)] border border-[var(--hairline)] text-[10.5px] font-mono-code text-[var(--text-3)] uppercase">
                              {txt.language}
                            </span>
                            {txt.is_consolidated && (
                              <span className="px-1.5 py-0.2 rounded bg-[var(--sunken)] border border-[var(--hairline)] text-[10.5px] text-[var(--text-2)]">
                                {t('library.consolidatedBadge')}
                              </span>
                            )}
                          </div>
                          <div
                            className="font-serif-law text-[18px] leading-[26px] text-[var(--text-1)]"
                            lang={txt.language}
                          >
                            {displayTitle}
                          </div>
                          <div className="text-[11.5px] font-mono-code text-[var(--text-3)]">
                            {txt.ref_key}
                            {txt.snapshot_not_before &&
                              ` · ${t('library.snapshotFrom', { date: txt.snapshot_not_before })}`}
                          </div>
                        </div>

                        <div className="flex items-center gap-5 shrink-0">
                          <div className="text-end text-[12.5px] text-[var(--text-2)] tabular-nums">
                            <div>
                              {txt.article_count} {t('library.articles')}
                            </div>
                            <div className="text-[var(--text-3)]">
                              {t('library.inForceCount', { count: txt.in_force_count })}
                            </div>
                          </div>

                          <StatusPill
                            status={statusKey}
                            label={isStub ? t('library.stubStatus') : undefined}
                          />
                        </div>
                      </div>
                    )
                  })}
                </div>
              )}
            </>
          )}
        </div>
      )}

      {/* Mode 2: Three-Column Reader */}
      {mode === 'reader' && (
        textDetailLoading ? (
          <LoadingState />
        ) : textDetailError ? (
          <ErrorState
            body={textDetailError.message || String(textDetailError)}
            onRetry={() => setTextRetry((n) => n + 1)}
          />
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
            {/* Column 1: Structure + Article Table of Contents */}
            <div className="lg:col-span-3 rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-3.5 space-y-3">
              <div className="small-caps-label">{t('library.toc')}</div>

              <div className="input-shell h-8 px-2.5 rounded-[7px] flex items-center gap-2">
                <Icon name="search" size={14} className="text-[var(--text-3)] shrink-0" />
                <input
                  type="text"
                  value={articleFilter}
                  onChange={(e) => setArticleFilter(e.target.value)}
                  placeholder={t('library.filterArticlesPlaceholder')}
                  className="w-full bg-transparent text-[12.5px] text-[var(--text-1)]"
                />
              </div>

              {structuralUnits.length > 0 && (
                <div className="space-y-1 pb-2 border-b border-[var(--hairline)]">
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-3)]">
                    {t('library.structuralOutline')}
                  </div>
                  <div className="space-y-1 max-h-36 overflow-y-auto juri-scroll text-[12px] text-[var(--text-2)]">
                    {structuralUnits.slice(0, 20).map((su) => (
                      <div key={su.id} className="truncate">
                        {su.label}
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {filteredArticles.length === 0 ? (
                <p className="text-[12.5px] text-[var(--text-3)] italic">
                  {t('library.noArticlesInText')}
                </p>
              ) : (
                <div className="space-y-1 max-h-[520px] overflow-y-auto juri-scroll pe-1">
                  {filteredArticles.map((art) => {
                    const active = art.number === activeArtNum
                    return (
                      <button
                        key={art.id}
                        type="button"
                        onClick={() => setSelectedArticleNumber(art.number)}
                        className={`w-full flex items-center justify-between gap-2 px-2.5 py-1.5 rounded-[8px] text-start text-[12.5px] transition-colors cursor-pointer ${
                          active
                            ? 'bg-[var(--sunken)] text-[var(--text-1)] font-medium'
                            : 'text-[var(--text-2)] hover:bg-[var(--hover-wash)]'
                        }`}
                      >
                        <span className="truncate">
                          Art. {art.number}
                          {art.heading_path ? ` · ${art.heading_path}` : ''}
                        </span>
                        <span className="inline-flex items-center gap-1 shrink-0">
                          {art.is_abrogated && (
                            <span className="px-1 py-0.2 rounded bg-[var(--rouille-wash)] text-[var(--rouille)] text-[10px]">
                              {t('status.abroge')}
                            </span>
                          )}
                          {art.version_count > 1 && (
                            <span className="px-1.5 py-0.2 rounded-full bg-[var(--accent-wash)] text-[var(--accent)] text-[10.5px] font-mono-code">
                              {art.version_count} v.
                            </span>
                          )}
                        </span>
                      </button>
                    )
                  })}
                </div>
              )}
            </div>

            {/* Column 2: Article reader + Time Machine */}
            <div className="lg:col-span-6 rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] overflow-hidden">
              {artLoading ? (
                <div className="p-5">
                  <LoadingState />
                </div>
              ) : artError ? (
                <div className="p-5">
                  <ErrorState
                    body={artError.message || String(artError)}
                    onRetry={() => setArtRetry((n) => n + 1)}
                  />
                </div>
              ) : citationView ? (
                <TimeMachineTab
                  article={citationView}
                  onSwitchTab={(tab) =>
                    onOpenPaneTab &&
                    activeArticleCanonicalRef &&
                    onOpenPaneTab(tab, { ref: activeArticleCanonicalRef })
                  }
                  onCompareVersions={
                    onCompareVersions
                      ? (preset) => onCompareVersions(preset, activeArticleCanonicalRef)
                      : undefined
                  }
                  onOpenArticleRef={
                    onOpenPaneTab
                      ? (ref) => onOpenPaneTab('citation', { ref })
                      : undefined
                  }
                />
              ) : (
                <div className="p-5">
                  <EmptyState
                    icon="citation"
                    title={t('workbench.citation.emptyTitle')}
                    body={t('library.selectArticleHint')}
                  />
                </div>
              )}
            </div>

            {/* Column 3: Provenance & Text Relations */}
            <div className="lg:col-span-3 rounded-[12px] bg-[var(--raised)] border border-[var(--hairline)] p-4 space-y-4">
              <div className="flex items-center justify-between gap-2 flex-wrap">
                <span className="small-caps-label">{t('library.contextRelations')}</span>
                {activeArticleCanonicalRef && onOpenPaneTab && (
                  <button
                    type="button"
                    onClick={() =>
                      onOpenPaneTab('citation', { ref: activeArticleCanonicalRef })
                    }
                    className="text-[12px] text-[var(--accent)] hover:underline cursor-pointer"
                  >
                    {t('library.detachToPanel')}
                  </button>
                )}
              </div>

              <div className="space-y-2 text-[12.5px]">
                {textDetail?.source_document_title && (
                  <div>
                    <span className="text-[var(--text-3)]">
                      {t('library.sourceDocLabel')}:{' '}
                    </span>
                    <span className="font-medium text-[var(--text-1)]">
                      {textDetail.source_document_title}
                    </span>
                  </div>
                )}
                {(currentSummary?.jo_year || currentSummary?.jo_number) && (
                  <div>
                    <span className="text-[var(--text-3)]">{t('library.joRef')}: </span>
                    <span className="tabular-nums font-mono-code">
                      {currentSummary.jo_year || ''} n° {currentSummary.jo_number || '—'}
                    </span>
                  </div>
                )}
                {textDetail?.extraction_method && (
                  <div>
                    <span className="text-[var(--text-3)]">
                      {t('panel.extractionMethod')}:{' '}
                    </span>
                    <span className="font-mono-code">{textDetail.extraction_method}</span>
                  </div>
                )}
                {textDetail?.source_url && (
                  <div>
                    <a
                      href={textDetail.source_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-[var(--accent)] hover:underline font-medium inline-flex items-center gap-1"
                    >
                      <Icon name="source-page" size={13} />
                      <span>{t('library.openPdfLink')}</span>
                    </a>
                  </div>
                )}
              </div>

              <div className="space-y-2 pt-2 border-t border-[var(--hairline)]">
                <div className="text-[12px] font-medium text-[var(--text-2)]">
                  {t('library.relationsList')}:
                </div>
                {textRelations.length === 0 ? (
                  <div className="text-[12.5px] text-[var(--text-3)]">
                    {t('library.noRelations')}
                  </div>
                ) : (
                  textRelations.map((r) => (
                    <div
                      key={r.id}
                      className="p-2.5 rounded-[8px] bg-[var(--sunken)] border border-[var(--hairline)] text-[12.5px] space-y-1"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono-code text-[var(--ardoise)]">
                          {r.relation_type}
                        </span>
                        {r.effective_date && (
                          <span className="text-[11px] text-[var(--text-3)]">
                            {r.effective_date}
                          </span>
                        )}
                      </div>
                      <div className="font-medium text-[var(--text-1)]">
                        {formatRefKeyLabel(r.from_ref_key)} →{' '}
                        {r.to_article_ref || formatRefKeyLabel(r.to_ref_key)}
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        )
      )}
    </SignatureScrollPane>
  )
}
