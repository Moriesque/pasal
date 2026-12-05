-- Pasal: regulation articles searchable with Indonesian full-text search.
CREATE SCHEMA IF NOT EXISTS pasal;

CREATE TABLE pasal.documents (
  code       text PRIMARY KEY,           -- e.g. 'POJK 22/2023'
  title      text NOT NULL,
  status     text NOT NULL,              -- as stated by JDIH BPK when fetched
  source_url text NOT NULL,
  fetched_on date NOT NULL DEFAULT current_date
);

CREATE TABLE pasal.chunks (
  id     serial PRIMARY KEY,
  doc    text NOT NULL REFERENCES pasal.documents,
  pasal  text NOT NULL,
  part   int  NOT NULL DEFAULT 1,
  bab    text,
  text   text NOT NULL,
  tsv    tsvector GENERATED ALWAYS AS (
           setweight(to_tsvector('indonesian', coalesce(bab, '')), 'B') ||
           setweight(to_tsvector('indonesian', text), 'A')) STORED,
  UNIQUE (doc, pasal, part)
);
CREATE INDEX ON pasal.chunks USING gin (tsv);

CREATE TABLE pasal.request_log (
  id            bigserial PRIMARY KEY,
  client_key    text NOT NULL,           -- hashed IP, never the raw address
  created_at    timestamptz NOT NULL DEFAULT now(),
  question      text NOT NULL,
  mode          text NOT NULL,           -- 'search' or 'answer'
  ok            boolean NOT NULL,
  latency_ms    int,
  input_tokens  int,
  output_tokens int
);
CREATE INDEX ON pasal.request_log (client_key, created_at);
CREATE INDEX ON pasal.request_log (created_at);
