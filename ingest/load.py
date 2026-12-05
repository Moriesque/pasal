"""Load data/raw/meta.json and data/chunks.jsonl into Postgres (DATABASE_URL). Safe to rerun: replaces the corpus."""
import json
import os
from pathlib import Path

import psycopg

ROOT = Path(__file__).parent.parent


def main() -> None:
    meta = json.loads((ROOT / "data/raw/meta.json").read_text())
    rows = [json.loads(l) for l in (ROOT / "data/chunks.jsonl").open()]
    with psycopg.connect(os.environ["DATABASE_URL"], prepare_threshold=None) as c:
        c.execute("TRUNCATE pasal.chunks, pasal.documents")
        with c.cursor() as cur:
            cur.executemany(
                "INSERT INTO pasal.documents (code, title, status, source_url) VALUES (%s,%s,%s,%s)",
                [(d["code"], d["title"], d["status"], d["source_url"]) for d in meta])
            cur.executemany(
                "INSERT INTO pasal.chunks (doc, pasal, part, bab, text) VALUES (%s,%s,%s,%s,%s)",
                [(r["doc"], r["pasal"], r["part"], r["bab"], r["text"]) for r in rows])
        c.execute("SELECT pasal.refresh_stats()")
    print(len(meta), "documents,", len(rows), "chunks")


if __name__ == "__main__":
    main()
