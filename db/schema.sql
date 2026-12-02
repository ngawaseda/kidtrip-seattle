-- KidTrip Seattle — Postgres schema (Render Postgres)
-- Week 1 scope: sources, scraped/open-data list entries, Seattle businesses from Google Local.
-- Raw review text stays local (DuckDB/Parquet); only business-level data goes to Render.
-- Re-runnable: every object is created only if missing.

CREATE TABLE IF NOT EXISTS source (
    source_id     TEXT PRIMARY KEY,            -- e.g. 'seattle_parks_play_area', 'visit_seattle', 'parentmap'
    name          TEXT NOT NULL,
    url           TEXT,
    kind          TEXT NOT NULL CHECK (kind IN ('open_data', 'official', 'blog', 'review_corpus')),
    retrieved_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    notes         TEXT
);

-- One row per venue mention in a kid-friendly list (open data, Visit Seattle, ParentMap, ...).
CREATE TABLE IF NOT EXISTS list_entry (
    entry_id      BIGSERIAL PRIMARY KEY,
    source_id     TEXT NOT NULL REFERENCES source(source_id),
    source_key    TEXT,                         -- the source's own id for the row, if it has one
    name          TEXT NOT NULL,
    address       TEXT,
    latitude      DOUBLE PRECISION,
    longitude     DOUBLE PRECISION,
    list_label    TEXT,                         -- raw label from the list, e.g. 'play area', 'museum'
    source_url    TEXT,
    extract       TEXT,                         -- short excerpt only (respect site terms)
    retrieved_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (source_id, source_key)
);
CREATE INDEX IF NOT EXISTS list_entry_name_idx ON list_entry (lower(name));

-- Seattle businesses from Google Local Data (2021) metadata.
CREATE TABLE IF NOT EXISTS gl_business (
    gmap_id        TEXT PRIMARY KEY,
    name           TEXT,
    address        TEXT,
    latitude       DOUBLE PRECISION,
    longitude      DOUBLE PRECISION,
    category       TEXT[],                      -- Google categories
    avg_rating     REAL,
    num_of_reviews INTEGER,
    price          TEXT,
    hours          JSONB,
    misc           JSONB,                       -- service options, accessibility, etc.
    status         TEXT,                        -- e.g. 'Permanently closed'
    url            TEXT,
    n_reviews_in_corpus INTEGER                 -- reviews we actually hold for this business
);
CREATE INDEX IF NOT EXISTS gl_business_name_idx ON gl_business (lower(name));

-- Week 2+: matches between list entries and Google businesses.
CREATE TABLE IF NOT EXISTS venue_match (
    entry_id      BIGINT REFERENCES list_entry(entry_id) ON DELETE CASCADE,
    gmap_id       TEXT REFERENCES gl_business(gmap_id) ON DELETE CASCADE,
    name_score    REAL,
    distance_m    REAL,
    checked_by    TEXT,                         -- set when a person hand-checks the pair
    is_correct    BOOLEAN,
    PRIMARY KEY (entry_id, gmap_id)
);

-- Week 3+: labels per venue (from lists, the classifier, or annotators).
-- label_type vocabulary (see docs/labels.md):
--   theme | age_group | exposure | seasonality | accessibility | adult_only
-- age_group labels: preschoolers | children | youth | mixed_age
-- exposure: indoor | outdoor | mixed
-- seasonality: summer | winter | yearround | seasonal_other
CREATE TABLE IF NOT EXISTS venue_label (
    gmap_id       TEXT REFERENCES gl_business(gmap_id) ON DELETE CASCADE,
    label_type    TEXT NOT NULL CHECK (label_type IN (
                      'theme', 'age_group', 'exposure', 'seasonality',
                      'accessibility', 'adult_only')),
    label         TEXT NOT NULL,
    origin        TEXT NOT NULL CHECK (origin IN ('list', 'classifier', 'annotator', 'misc', 'category_default')),
    confidence    REAL,
    PRIMARY KEY (gmap_id, label_type, label, origin)
);

-- Re-runnable upgrade when venue_label already existed with the older CHECK.
DO $$
BEGIN
  IF EXISTS (
    SELECT 1 FROM pg_constraint
    WHERE conname = 'venue_label_label_type_check'
  ) THEN
    ALTER TABLE venue_label DROP CONSTRAINT venue_label_label_type_check;
  END IF;
  ALTER TABLE venue_label ADD CONSTRAINT venue_label_label_type_check
    CHECK (label_type IN (
      'theme', 'age_group', 'exposure', 'seasonality',
      'accessibility', 'adult_only'));
EXCEPTION WHEN duplicate_object THEN
  NULL;
END $$;

DO $$
BEGIN
  IF EXISTS (
    SELECT 1 FROM pg_constraint
    WHERE conname = 'venue_label_origin_check'
  ) THEN
    ALTER TABLE venue_label DROP CONSTRAINT venue_label_origin_check;
  END IF;
  ALTER TABLE venue_label ADD CONSTRAINT venue_label_origin_check
    CHECK (origin IN ('list', 'classifier', 'annotator', 'misc', 'category_default'));
EXCEPTION WHEN duplicate_object THEN
  NULL;
END $$;

-- Week 4+: hourly NWS forecast snapshots.
CREATE TABLE IF NOT EXISTS forecast_hour (
    fetched_at    TIMESTAMPTZ NOT NULL,
    start_time    TIMESTAMPTZ NOT NULL,
    temperature_f REAL,
    precip_prob   REAL,
    wind_mph      REAL,
    short_forecast TEXT,
    PRIMARY KEY (fetched_at, start_time)
);
