# Pasal

Ask Indonesian financial regulations (OJK and Bank Indonesia) a question in plain language and get the articles that answer it, with a link to the official source. With an API key, Pasal also writes a short answer in which every paragraph cites the articles it comes from.

Live: https://marvin-sachio-portfolio.vercel.app/pasal

## How it works

```
question ──► expand everyday words ──► BM25 over Indonesian full-text search (Postgres) ──► top 5 articles
                                                                                     │
                                         (with AI_API_KEY) model writes JSON ◄┘
                                         paragraphs + cited article ids
                                                     │
                                         code keeps only citations to articles it sent;
                                         a paragraph with none is dropped
```

- **Corpus**: 8 regulations marked *Berlaku* by JDIH BPK (peraturan.bpk.go.id, which allows automated access), split into 786 article chunks with their chapter. Regulations carry no copyright in Indonesia (UU Hak Cipta Pasal 42). Each answer links to the source page.
- **Search without a model**: Postgres `indonesian` stemming, BM25 computed in SQL from the tsvector positions and a word statistics table, a small boost for topic words (e.g. *pinjol* points at POJK 10/2022) and for definition questions (Pasal 1).
- **Answers with a model**: structured JSON output, then a code check that every citation is one of the articles retrieved. The model never sees anything else and cannot cite outside them.
- **Limits**: 8 questions an hour, 30 a day per hashed IP, 400 a day overall, counted in Postgres.
- **Least privilege**: the API connects as `pasal_app`, which can read the corpus and insert into the request log, nothing else.

## Evaluation

`eval/questions.json` holds questions people actually ask, each with the article that answers it, checked against the regulation text. `python -m eval.run` measures whether that article is ranked first and whether it is in the top 5. Results are served at `/eval` and shown on the page.

Current: hit@1 75%, hit@5 100% on 16 questions. The topic boosts were tuned while looking at these questions, so treat this as optimistic until a held out set is added.

## Run

```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt httpx pytest
python ingest/fetch.py          # downloads the PDFs (needs network; 2 s between requests)
python ingest/parse.py          # needs pdftotext (poppler)
psql "$DATABASE_URL" -f db/01_schema.sql -f db/02_bm25.sql
DATABASE_URL=... python ingest/load.py
DATABASE_URL=... python -m eval.run
DATABASE_URL=... uvicorn app.main:app --reload
pytest
```

Environment: `DATABASE_URL`, `IP_HASH_SALT`, `CORS_ORIGINS`, optional `AI_API_KEY` (turns on written answers), `AI_BASE_URL` (default `https://router.bynara.id`), `AI_MODEL` (default `claude-haiku-5.5`), `AI_EFFORT` (default `low`), `LIMIT_PER_HOUR`, `LIMIT_PER_DAY`, `GLOBAL_LIMIT_PER_DAY`.

Not legal advice. Pasal shows what the text of a regulation says; it does not know about later amendments that are not in its corpus.
