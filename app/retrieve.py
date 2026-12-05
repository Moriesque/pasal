"""Find the articles that best match a question, with Indonesian full-text search.

The question is stemmed by Postgres ('indonesian' config, stopwords dropped) and turned into an OR query,
so a natural question does not need every word to appear. Ranking is ts_rank_cd with the body weighted
above the chapter title, plus a small boost when the question names a regulation (e.g. "POJK 22").
"""
import re
from dataclasses import dataclass

# Everyday words people use, mapped to the terms the regulations use.
SYNONYMS = {
    "pinjol": "pendanaan bersama penyelenggara",
    "pinjaman online": "pendanaan bersama",
    "pinjaman": "pendanaan",
    "peminjam": "penerima dana",
    "pemberi pinjaman": "pemberi dana",
    "e-wallet": "uang elektronik",
    "ewallet": "uang elektronik",
    "dompet digital": "uang elektronik",
    "debt collector": "penagihan",
    "menagih": "penagihan",
    "registrasi": "registered unregistered",
    "lembaga keuangan": "pujk",
    "lembaga jasa keuangan": "pujk",
    "sandbox": "ruang uji coba",
    "qris": "qr code standar nasional",
    "komplain": "pengaduan",
    "keluhan": "pengaduan",
}

# Topic words that point at one regulation. A small boost, not a filter: other regulations still rank.
TOPICS = {
    "POJK 10/2022": ("pinjol", "pinjaman online", "pendanaan bersama", "lpbbti", "pemberi dana", "penerima dana", "peminjam"),
    "PBI 20/6/2018": ("uang elektronik", "e-wallet", "ewallet", "dompet digital", "saldo", "penerbit"),
    "PBI 23/11/2021": ("qris", "standar nasional"),
    "POJK 3/2024": ("sandbox", "inovasi teknologi", "itsk"),
    "POJK 4/2025": ("agregasi", "aggregator", "agregator"),
    "POJK 22/2023": ("penagihan", "debt collector", "pengaduan", "komplain", "lembaga keuangan", "pujk"),
    "PBI 22/20/2020": ("sistem pembayaran", "penyelenggara sistem pembayaran"),
}
DEFINITION = re.compile(r"^\s*(apa\s+itu|apa\s+yang\s+dimaksud|pengertian|definisi)\b", re.I)

DOC_HINT = re.compile(r"\b(POJK|PBI)\s*(?:No\.?\s*)?(\d+)", re.I)


@dataclass
class Hit:
    id: int
    doc: str
    title: str
    status: str
    source_url: str
    pasal: str
    part: int
    bab: str | None
    text: str
    score: float


def expand(question: str) -> str:
    q = question.lower()
    extra = [v for k, v in SYNONYMS.items() if k in q]
    return " ".join([question, *extra])


# BM25 over the tsvector: idf from pasal.lexemes, term frequency from the stored positions.
# The GIN index narrows to chunks that share at least one word before scoring.
SQL = """
WITH q AS (
  SELECT DISTINCT lexeme FROM unnest(to_tsvector('indonesian', %(text)s))
), tsq AS (
  SELECT to_tsquery('indonesian', coalesce(nullif(string_agg(quote_literal(lexeme), ' | '), ''), 'xyzzy')) AS v FROM q
), scored AS (
  SELECT c.id,
         sum(l.idf * (array_length(u.positions, 1) * 2.2)
             / (array_length(u.positions, 1) + 1.2 * (0.25 + 0.75 * length(c.tsv) / s.avg_len))) AS bm25
  FROM pasal.chunks c
  CROSS JOIN tsq CROSS JOIN pasal.stats s
  CROSS JOIN LATERAL unnest(c.tsv) AS u(lexeme, positions, weights)
  JOIN q ON q.lexeme = u.lexeme
  JOIN pasal.lexemes l ON l.lexeme = u.lexeme
  WHERE c.tsv @@ tsq.v
  GROUP BY c.id
)
SELECT c.id, c.doc, d.title, d.status, d.source_url, c.pasal, c.part, c.bab, c.text,
       sc.bm25
         + CASE WHEN %(hint)s <> '' AND c.doc ILIKE %(hint)s THEN 2 ELSE 0 END
         + CASE WHEN c.doc = ANY(%(topics)s) THEN 1.5 ELSE 0 END
         + CASE WHEN %(definition)s AND c.pasal = '1' THEN 3 ELSE 0 END AS score
FROM scored sc JOIN pasal.chunks c ON c.id = sc.id JOIN pasal.documents d ON d.code = c.doc
ORDER BY score DESC, c.id
LIMIT %(k)s
"""


def search(conn, question: str, k: int = 5) -> list[Hit]:
    m = DOC_HINT.search(question)
    hint = f"{m.group(1).upper()} {m.group(2)}/%" if m else ""
    q = question.lower()
    topics = [doc for doc, words in TOPICS.items() if any(w in q for w in words)]
    params = {"text": expand(question), "hint": hint, "topics": topics,
              "definition": bool(DEFINITION.search(question)), "k": k}
    rows = conn.execute(SQL, params).fetchall()
    return [Hit(*r[:9], float(r[9])) for r in rows]
