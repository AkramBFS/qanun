-- F2.6: auditable reviewer decisions for heterogeneous queue items.
-- No FK is used because item_id refers to different source tables by kind.
CREATE TABLE IF NOT EXISTS review_decision (
    kind TEXT NOT NULL
        CHECK (kind IN ('relation', 'rule_card', 'concept_tag')),
    item_id INTEGER NOT NULL CHECK (item_id > 0),
    decision TEXT NOT NULL
        CHECK (decision IN ('accept', 'reject', 'edit')),
    reviewer TEXT NOT NULL CHECK (length(trim(reviewer)) > 0),
    edited_text TEXT,
    decided_at TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (kind, item_id),
    CHECK (decision = 'edit' OR edited_text IS NULL)
);

CREATE INDEX IF NOT EXISTS idx_review_decision_decided_at
    ON review_decision(decided_at);
