CREATE TABLE source (
    id             INTEGER PRIMARY KEY,
    name           TEXT NOT NULL UNIQUE,
    base_url       TEXT,
    licence        TEXT,
    robots_allowed INTEGER CHECK (robots_allowed IN (0, 1)),
    notes          TEXT
);

CREATE TABLE source_document (
    id                INTEGER PRIMARY KEY,
    source_id         INTEGER REFERENCES source(id) ON DELETE SET NULL,
    kind              TEXT NOT NULL CHECK (kind IN ('jo_issue', 'consolidated_text', 'other')),
    title             TEXT,
    jo_year           INTEGER,
    jo_number         TEXT,
    language          TEXT NOT NULL DEFAULT 'fr' CHECK (language IN ('fr', 'ar')),
    url               TEXT,
    local_path        TEXT,
    sha256            TEXT NOT NULL UNIQUE,
    extraction_method TEXT NOT NULL CHECK (extraction_method IN ('text_layer', 'ocr', 'manual')),
    page_count        INTEGER,
    ingested_at       TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE legal_text (
    id                  INTEGER PRIMARY KEY,
    ref_key             TEXT NOT NULL UNIQUE
                        CHECK (ref_key GLOB '[a-z0-9]*' AND ref_key NOT GLOB '*[^a-z0-9-]*'),
    source_document_id  INTEGER REFERENCES source_document(id) ON DELETE CASCADE,
    kind                TEXT NOT NULL CHECK (kind IN ('constitution', 'loi', 'ordonnance',
                        'decret_legislatif', 'decret_presidentiel', 'decret_executif',
                        'arrete', 'circulaire', 'other')),
    number              TEXT,
    date_signed         TEXT CHECK (date_signed IS NULL OR date_signed GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    title               TEXT,
    norm_rank           INTEGER NOT NULL CHECK (norm_rank BETWEEN 1 AND 5),
    is_interpretation   INTEGER NOT NULL DEFAULT 0 CHECK (is_interpretation IN (0, 1)),
    is_consolidated     INTEGER NOT NULL DEFAULT 0 CHECK (is_consolidated IN (0, 1)),
    snapshot_not_before TEXT CHECK (snapshot_not_before IS NULL OR snapshot_not_before GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    is_stub             INTEGER NOT NULL DEFAULT 0 CHECK (is_stub IN (0, 1)),
    relevance_score     REAL,
    relevance_manual    INTEGER CHECK (relevance_manual IN (0, 1)),
    preamble            TEXT,
    closing             TEXT,
    raw_text            TEXT,
    notes               TEXT,
    page_start          INTEGER,
    page_end            INTEGER
);

CREATE TABLE structural_unit (
    id            INTEGER PRIMARY KEY,
    legal_text_id INTEGER NOT NULL REFERENCES legal_text(id) ON DELETE CASCADE,
    parent_id     INTEGER REFERENCES structural_unit(id) ON DELETE CASCADE,
    level         INTEGER NOT NULL CHECK (level BETWEEN 1 AND 4),
    label         TEXT NOT NULL,
    order_idx     INTEGER NOT NULL,
    UNIQUE (legal_text_id, order_idx)
);

CREATE TABLE article (
    id                   INTEGER PRIMARY KEY,
    legal_text_id        INTEGER NOT NULL REFERENCES legal_text(id) ON DELETE CASCADE,
    unit_id              INTEGER REFERENCES structural_unit(id) ON DELETE SET NULL,
    number               TEXT NOT NULL,
    base_number          INTEGER NOT NULL,
    sub_number           INTEGER,
    suffix               TEXT,
    order_idx            INTEGER NOT NULL,
    abrogated_on         TEXT CHECK (abrogated_on IS NULL OR abrogated_on GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    abrogated_by_text_id INTEGER REFERENCES legal_text(id) ON DELETE SET NULL,
    CHECK (NOT (sub_number IS NOT NULL AND suffix IS NOT NULL)),
    UNIQUE (legal_text_id, number),
    UNIQUE (legal_text_id, order_idx)
);

CREATE TABLE article_version (
    id                    INTEGER PRIMARY KEY,
    article_id            INTEGER NOT NULL REFERENCES article(id) ON DELETE CASCADE,
    introduced_by_text_id INTEGER REFERENCES legal_text(id) ON DELETE SET NULL,
    version_kind          TEXT NOT NULL DEFAULT 'consolidated_snapshot'
                          CHECK (version_kind IN ('original', 'amendment', 'consolidated_snapshot')),
    content               TEXT NOT NULL,
    paragraphs_json       TEXT NOT NULL DEFAULT '[]',
    valid_from            TEXT CHECK (valid_from IS NULL OR valid_from GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    valid_to              TEXT CHECK (valid_to IS NULL OR valid_to GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    content_hash          TEXT NOT NULL,
    page_start            INTEGER,
    page_end              INTEGER,
    is_abrogated_marker   INTEGER NOT NULL DEFAULT 0 CHECK (is_abrogated_marker IN (0, 1)),
    flags_json            TEXT NOT NULL DEFAULT '[]',
    CHECK (valid_to IS NULL OR valid_from IS NULL OR valid_to >= valid_from)
);

CREATE TABLE text_relation (
    id               INTEGER PRIMARY KEY,
    from_text_id     INTEGER NOT NULL REFERENCES legal_text(id) ON DELETE CASCADE,
    to_text_id       INTEGER REFERENCES legal_text(id) ON DELETE CASCADE,
    to_article_id    INTEGER REFERENCES article(id) ON DELETE CASCADE,
    relation_type    TEXT NOT NULL CHECK (relation_type IN ('modifies', 'abrogates',
                     'completes', 'applies', 'cites')),
    effective_date   TEXT CHECK (effective_date IS NULL OR effective_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    evidence_snippet TEXT,
    status           TEXT NOT NULL DEFAULT 'proposed'
                     CHECK (status IN ('proposed', 'validated', 'rejected', 'unresolved')),
    validated_by     TEXT,
    validated_at     TEXT,
    CHECK (to_text_id IS NOT NULL OR to_article_id IS NOT NULL)
);

CREATE TABLE concept (
    id        INTEGER PRIMARY KEY,
    parent_id INTEGER REFERENCES concept(id) ON DELETE SET NULL,
    label_fr  TEXT NOT NULL UNIQUE,
    label_ar  TEXT
);

CREATE TABLE concept_synonym (
    id         INTEGER PRIMARY KEY,
    concept_id INTEGER NOT NULL REFERENCES concept(id) ON DELETE CASCADE,
    term       TEXT NOT NULL,
    UNIQUE (concept_id, term)
);

CREATE TABLE article_concept (
    article_id INTEGER NOT NULL REFERENCES article(id) ON DELETE CASCADE,
    concept_id INTEGER NOT NULL REFERENCES concept(id) ON DELETE CASCADE,
    source     TEXT NOT NULL DEFAULT 'llm' CHECK (source IN ('llm', 'manual')),
    validated  INTEGER NOT NULL DEFAULT 0 CHECK (validated IN (0, 1)),
    PRIMARY KEY (article_id, concept_id)
);

CREATE TABLE rule_card (
    id                 INTEGER PRIMARY KEY,
    article_version_id INTEGER NOT NULL REFERENCES article_version(id) ON DELETE CASCADE,
    name               TEXT NOT NULL,
    conditions_json    TEXT NOT NULL,
    conclusion_json    TEXT NOT NULL,
    validated          INTEGER NOT NULL DEFAULT 0 CHECK (validated IN (0, 1)),
    validated_by       TEXT,
    notes              TEXT,
    UNIQUE (article_version_id, name)
);

CREATE TABLE article_embedding (
    article_version_id INTEGER NOT NULL REFERENCES article_version(id) ON DELETE CASCADE,
    model              TEXT NOT NULL,
    dim                INTEGER NOT NULL,
    vector             BLOB NOT NULL,
    PRIMARY KEY (article_version_id, model)
);

CREATE TABLE qa_test (
    id                         INTEGER PRIMARY KEY,
    external_id                TEXT NOT NULL UNIQUE,
    question                   TEXT NOT NULL,
    level                      TEXT NOT NULL CHECK (level IN ('direct', 'combined', 'practical',
                               'dated', 'out_of_scope')),
    split                      TEXT NOT NULL DEFAULT 'dev' CHECK (split IN ('dev', 'heldout')),
    expected_answer            TEXT,
    expected_article_refs_json TEXT NOT NULL DEFAULT '[]',
    as_of_date                 TEXT CHECK (as_of_date IS NULL OR as_of_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    should_refuse              INTEGER NOT NULL DEFAULT 0 CHECK (should_refuse IN (0, 1)),
    annotated_by               TEXT,
    notes                      TEXT
);

CREATE TABLE qa_run (
    id          INTEGER PRIMARY KEY,
    started_at  TEXT NOT NULL DEFAULT (datetime('now')),
    config_json TEXT NOT NULL,
    split       TEXT CHECK (split IN ('dev', 'heldout')),
    llm_calls   INTEGER NOT NULL DEFAULT 0,
    notes       TEXT
);

CREATE TABLE qa_result (
    id                  INTEGER PRIMARY KEY,
    run_id              INTEGER NOT NULL REFERENCES qa_run(id) ON DELETE CASCADE,
    test_id             INTEGER NOT NULL REFERENCES qa_test(id) ON DELETE CASCADE,
    retrieved_refs_json TEXT NOT NULL DEFAULT '[]',
    rank_of_expected    INTEGER,
    answer_json         TEXT,
    citation_valid      INTEGER CHECK (citation_valid IN (0, 1)),
    refused             INTEGER CHECK (refused IN (0, 1)),
    status              TEXT NOT NULL DEFAULT 'ok' CHECK (status IN ('ok', 'skipped', 'failed')),
    score               REAL,
    UNIQUE (run_id, test_id)
);

CREATE TABLE llm_cache (
    cache_key   TEXT PRIMARY KEY,
    model       TEXT NOT NULL,
    prompt_hash TEXT NOT NULL,
    response    TEXT NOT NULL,
    tokens_in   INTEGER,
    tokens_out  INTEGER,
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE VIRTUAL TABLE fts_article USING fts5(
    body,
    headings,
    tokenize = 'unicode61 remove_diacritics 2'
);

CREATE INDEX idx_article_text ON article(legal_text_id, base_number, sub_number, suffix);
CREATE INDEX idx_version_article ON article_version(article_id, valid_from);
CREATE INDEX idx_unit_text ON structural_unit(legal_text_id, parent_id);
CREATE INDEX idx_relation_from ON text_relation(from_text_id);
CREATE INDEX idx_relation_to_text ON text_relation(to_text_id);
CREATE INDEX idx_relation_to_article ON text_relation(to_article_id);
CREATE INDEX idx_qa_result_run ON qa_result(run_id);
