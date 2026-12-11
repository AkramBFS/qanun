-- X2: Schema completion migration (P-001, P-008, P-009, E05-E08, F2.6).
-- Builds on 0003_review_queue.sql without altering earlier migrations.

ALTER TABLE source_document ADD COLUMN publication_date TEXT
    CHECK (publication_date IS NULL OR publication_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]');

ALTER TABLE legal_text ADD COLUMN language TEXT NOT NULL DEFAULT 'fr'
    CHECK (language IN ('fr', 'ar'));
ALTER TABLE legal_text ADD COLUMN parallel_of_id INTEGER REFERENCES legal_text(id) ON DELETE SET NULL;
ALTER TABLE legal_text ADD COLUMN jo_number TEXT;

ALTER TABLE qa_test ADD COLUMN language TEXT NOT NULL DEFAULT 'fr'
    CHECK (language IN ('fr', 'ar'));

ALTER TABLE article_concept ADD COLUMN validated_by TEXT;
ALTER TABLE article_concept ADD COLUMN validated_at TEXT;

ALTER TABLE rule_card ADD COLUMN validated_at TEXT;

-- Relax text_relation target CHECK so E07 unresolved proposals can persist for F2.6 review.
CREATE TABLE text_relation_new (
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
    CHECK (to_text_id IS NOT NULL OR to_article_id IS NOT NULL OR status = 'unresolved')
);

INSERT INTO text_relation_new (
    id, from_text_id, to_text_id, to_article_id, relation_type,
    effective_date, evidence_snippet, status, validated_by, validated_at
)
SELECT
    id, from_text_id, to_text_id, to_article_id, relation_type,
    effective_date, evidence_snippet, status, validated_by, validated_at
FROM text_relation;

DROP TABLE text_relation;
ALTER TABLE text_relation_new RENAME TO text_relation;

CREATE INDEX idx_relation_from ON text_relation(from_text_id);
CREATE INDEX idx_relation_to_text ON text_relation(to_text_id);
CREATE INDEX idx_relation_to_article ON text_relation(to_article_id);

-- Extend review_decision kind CHECK to include 'boundary' (F2.6 / E05 / E06).
CREATE TABLE review_decision_new (
    kind TEXT NOT NULL
        CHECK (kind IN ('relation', 'rule_card', 'concept_tag', 'boundary')),
    item_id INTEGER NOT NULL CHECK (item_id > 0),
    decision TEXT NOT NULL
        CHECK (decision IN ('accept', 'reject', 'edit')),
    reviewer TEXT NOT NULL CHECK (length(trim(reviewer)) > 0),
    edited_text TEXT,
    decided_at TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (kind, item_id),
    CHECK (decision = 'edit' OR edited_text IS NULL)
);

INSERT INTO review_decision_new (kind, item_id, decision, reviewer, edited_text, decided_at)
SELECT kind, item_id, decision, reviewer, edited_text, decided_at
FROM review_decision;

DROP TABLE review_decision;
ALTER TABLE review_decision_new RENAME TO review_decision;

CREATE INDEX idx_review_decision_decided_at ON review_decision(decided_at);

-- Boundary review items for ambiguous gazette splits or unstructured texts (E05, E06, F2.6).
CREATE TABLE IF NOT EXISTS boundary_review (
    id                 INTEGER PRIMARY KEY,
    source_document_id INTEGER REFERENCES source_document(id) ON DELETE CASCADE,
    legal_text_id      INTEGER REFERENCES legal_text(id) ON DELETE CASCADE,
    page_start         INTEGER,
    page_end           INTEGER,
    summary            TEXT NOT NULL,
    evidence_snippet   TEXT NOT NULL DEFAULT '',
    status             TEXT NOT NULL DEFAULT 'open'
                       CHECK (status IN ('open', 'accepted', 'rejected', 'edited')),
    edited_text        TEXT,
    reviewed_by        TEXT,
    reviewed_at        TEXT
);

CREATE INDEX IF NOT EXISTS idx_boundary_review_status ON boundary_review(status);
CREATE INDEX IF NOT EXISTS idx_legal_text_parallel ON legal_text(parallel_of_id);
