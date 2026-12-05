-- Least-privilege role for the API: read the corpus, write the request log. Password set by psql variable.
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'pasal_app') THEN
    CREATE ROLE pasal_app LOGIN;
  END IF;
END $$;
ALTER ROLE pasal_app PASSWORD :'pw';
ALTER ROLE pasal_app SET statement_timeout = '5s';
GRANT USAGE ON SCHEMA pasal TO pasal_app;
GRANT SELECT ON pasal.documents, pasal.chunks, pasal.lexemes, pasal.stats TO pasal_app;
GRANT SELECT, INSERT ON pasal.request_log TO pasal_app;
GRANT USAGE ON SEQUENCE pasal.request_log_id_seq TO pasal_app;
