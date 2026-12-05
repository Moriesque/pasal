"""Retrieval eval: for each question, is an expected article in the top k results?
Runs without an API key. Writes eval/results.json, which the API serves at /eval.

    DATABASE_URL=... python -m eval.run
"""
import json
import os
import time
from pathlib import Path

import psycopg

from app.retrieve import search

HERE = Path(__file__).parent


def main(k: int = 5) -> dict:
    qs = json.loads((HERE / "questions.json").read_text())
    rows, hit1, hitk = [], 0, 0
    with psycopg.connect(os.environ["DATABASE_URL"], prepare_threshold=None) as c:
        for item in qs:
            t = time.monotonic()
            hits = search(c, item["q"], k)
            ms = round((time.monotonic() - t) * 1000)
            got = [(h.doc, h.pasal) for h in hits]
            want = {tuple(e) for e in item["expect"]}
            rank = next((i + 1 for i, g in enumerate(got) if g in want), None)
            hit1 += rank == 1
            hitk += rank is not None
            rows.append({"q": item["q"], "expect": item["expect"], "rank": rank, "top": [f"{d} Pasal {p}" for d, p in got[:3]], "ms": ms})
    n = len(qs)
    result = {"questions": n, "k": k, "hit_at_1": round(hit1 / n, 3), "hit_at_k": round(hitk / n, 3),
              "median_ms": sorted(r["ms"] for r in rows)[n // 2], "rows": rows}
    (HERE / "results.json").write_text(json.dumps(result, ensure_ascii=False, indent=1))
    return result


if __name__ == "__main__":
    r = main()
    print(f"hit@1 {r['hit_at_1']:.0%}  hit@{r['k']} {r['hit_at_k']:.0%}  median {r['median_ms']} ms")
    for row in r["rows"]:
        if row["rank"] != 1:
            print(f"  rank={row['rank']}  {row['q']}  -> {row['top']}")
