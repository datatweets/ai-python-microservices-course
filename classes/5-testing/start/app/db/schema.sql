-- The knowledge index: one row per chunk of a manual, work order or device log.
-- Given code (Lesson 2.5). Safe to run again: everything is IF NOT EXISTS.

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS knowledge_chunks (
    chunk_id        text PRIMARY KEY,           -- "rx-200-manual-v3.1#6-procedures-6-1-...#0"
    doc_id          text NOT NULL,              -- "rx-200-manual-v3.1", "wo-sr-001042", ...
    source          text NOT NULL CHECK (source IN ('manual', 'work_order', 'log')),
    model           text,                       -- RX-200 | RX-300 | PX-50
    version         text,                       -- manual version ("3.1"); NULL for records
    section         text NOT NULL,              -- heading path: "5. Troubleshooting > 5.1 ..."
    text            text NOT NULL,
    content_hash    text NOT NULL,              -- sha256 of section + text: re-index only changes
    metadata        jsonb NOT NULL DEFAULT '{}'::jsonb,   -- lean, PII-free extras
    embedding       vector(768),                -- semantic vector (Gemini, precomputed or live)
    embedding_local vector(768),                -- LocalEmbedder vector (offline fallback)
    -- Full-text search vector, kept up to date by Postgres itself.
    tsv             tsvector GENERATED ALWAYS AS (
                        to_tsvector('english', coalesce(section, '') || ' ' || text)
                    ) STORED,
    indexed_at      timestamptz NOT NULL DEFAULT now()
);

-- Approximate nearest-neighbour indexes (HNSW) for cosine distance (the <=> operator).
-- Without them Postgres compares the query with every row: exact, but slower at scale.
CREATE INDEX IF NOT EXISTS knowledge_chunks_embedding_hnsw
    ON knowledge_chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS knowledge_chunks_embedding_local_hnsw
    ON knowledge_chunks USING hnsw (embedding_local vector_cosine_ops);
CREATE INDEX IF NOT EXISTS knowledge_chunks_tsv_gin ON knowledge_chunks USING gin (tsv);
CREATE INDEX IF NOT EXISTS knowledge_chunks_filters ON knowledge_chunks (model, source, version);
CREATE INDEX IF NOT EXISTS knowledge_chunks_doc ON knowledge_chunks (doc_id);

-- One row per `make index` run. The latest run_id with changes is the "index version"
-- (Class 4 puts it in cache keys, so a re-index makes old cached answers unreachable).
CREATE TABLE IF NOT EXISTS index_runs (
    run_id      serial PRIMARY KEY,
    finished_at timestamptz NOT NULL DEFAULT now(),
    embedder    text NOT NULL,
    inserted    integer NOT NULL,
    updated     integer NOT NULL,
    deleted     integer NOT NULL,
    unchanged   integer NOT NULL
);
