-- BM25 support: document frequency per word, refreshed after every load (pasal.refresh_stats()).
CREATE TABLE IF NOT EXISTS pasal.lexemes (lexeme text PRIMARY KEY, idf real NOT NULL);
CREATE TABLE IF NOT EXISTS pasal.stats (avg_len real NOT NULL);

CREATE OR REPLACE FUNCTION pasal.refresh_stats() RETURNS void LANGUAGE sql AS $$
  TRUNCATE pasal.lexemes, pasal.stats;
  INSERT INTO pasal.lexemes
  SELECT word, ln(1 + ((SELECT count(*) FROM pasal.chunks) - ndoc + 0.5) / (ndoc + 0.5))
  FROM ts_stat('SELECT tsv FROM pasal.chunks');
  INSERT INTO pasal.stats SELECT avg(length(tsv)) FROM pasal.chunks;
$$;
