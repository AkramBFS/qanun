CREATE TABLE llm_call_log (
    id            INTEGER PRIMARY KEY,
    created_at    TEXT NOT NULL DEFAULT (datetime('now')),
    task          TEXT NOT NULL,
    model         TEXT NOT NULL,
    mode          TEXT NOT NULL CHECK (mode IN ('fake', 'real')),
    cache_hit     INTEGER NOT NULL CHECK (cache_hit IN (0, 1)),
    backend_calls INTEGER NOT NULL DEFAULT 0 CHECK (backend_calls >= 0),
    tokens_in     INTEGER,
    tokens_out    INTEGER,
    latency_ms    INTEGER,
    status        TEXT NOT NULL CHECK (status IN ('ok', 'failed')),
    error         TEXT
);

CREATE INDEX idx_llm_call_log_task ON llm_call_log(task, created_at);
