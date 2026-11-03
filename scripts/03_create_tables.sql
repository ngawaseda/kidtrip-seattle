CREATE TABLE IF NOT EXISTS source (
    source_id    text PRIMARY KEY,
    name         text NOT NULL,
    url          text,
    kind         text NOT NULL DEFAULT 'open_data'
                 CHECK (kind IN ('open_data', 'official', 'blog')),
    retrieved_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS list_entry (
    id           bigserial PRIMARY KEY,
    source_id    text NOT NULL REFERENCES source (source_id),
    source_key   text NOT NULL,
    name         text NOT NULL,
    address      text,
    latitude     double precision,
    longitude    double precision,
    list_label   text,
    source_url   text,
    retrieved_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (source_id, source_key)
);

CREATE INDEX IF NOT EXISTS list_entry_source_idx ON list_entry (source_id);