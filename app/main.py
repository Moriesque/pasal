import json
import time
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from . import config, llm, ratelimit
from .retrieve import search

app = FastAPI(title="Pasal", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_methods=["GET", "POST"],
    allow_headers=["content-type"],
    expose_headers=["Retry-After", "X-RateLimit-Limit-Hour", "X-RateLimit-Remaining-Hour", "X-RateLimit-Remaining-Day"],
)

EVAL = Path(__file__).parent.parent / "eval" / "results.json"


class Ask(BaseModel):
    question: str = Field(min_length=3, max_length=config.MAX_QUESTION_CHARS)


def client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for")
    return fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else "unknown")


@app.get("/health")
def health():
    return {"ok": True, "mode": llm.mode()}


@app.get("/limits")
def limits():
    return {"per_hour": config.LIMIT_PER_HOUR, "per_day": config.LIMIT_PER_DAY,
            "global_per_day": config.GLOBAL_LIMIT_PER_DAY, "max_question_chars": config.MAX_QUESTION_CHARS,
            "mode": llm.mode()}


@app.get("/documents")
def documents():
    with config.connect() as c:
        rows = c.execute(
            """SELECT d.code, d.title, d.status, d.source_url, d.fetched_on, count(DISTINCT c.pasal)
               FROM pasal.documents d JOIN pasal.chunks c ON c.doc = d.code
               GROUP BY d.code ORDER BY d.code""").fetchall()
    return JSONResponse(
        headers={"Cache-Control": "public, max-age=3600"},
        content=[{"code": r[0], "title": r[1], "status": r[2], "source_url": r[3],
                  "fetched_on": r[4].isoformat(), "articles": r[5]} for r in rows])


@app.get("/eval")
def eval_results():
    if not EVAL.exists():
        return JSONResponse(status_code=404, content={"error": "Belum ada hasil evaluasi"})
    return JSONResponse(headers={"Cache-Control": "public, max-age=3600"}, content=json.loads(EVAL.read_text()))


@app.post("/ask")
def ask(body: Ask, request: Request):
    key = ratelimit.client_key(client_ip(request))
    started = time.monotonic()
    with config.connect(autocommit=True) as conn:
        verdict = ratelimit.check(conn, key)
        headers = {
            "X-RateLimit-Limit-Hour": str(config.LIMIT_PER_HOUR),
            "X-RateLimit-Remaining-Hour": str(max(0, verdict.hour_left - 1) if verdict.allowed else 0),
            "X-RateLimit-Remaining-Day": str(max(0, verdict.day_left - 1) if verdict.allowed else verdict.day_left),
        }
        if not verdict.allowed:
            headers["Retry-After"] = str(verdict.retry_after_s)
            return JSONResponse(status_code=429, headers=headers,
                                content={"error": verdict.reason, "retry_after_s": verdict.retry_after_s})

        hits = search(conn, body.question, config.TOP_K)
        sources = [{"id": h.id, "doc": h.doc, "title": h.title, "status": h.status, "source_url": h.source_url,
                    "pasal": h.pasal, "part": h.part, "bab": h.bab, "text": h.text, "score": round(h.score, 3)}
                   for h in hits]
        mode, draft, error = llm.mode(), None, None
        if mode == "answer" and hits:
            try:
                raw = llm.get_answerer().answer(body.question, sources)
                draft = llm.verify(raw, {h.id for h in hits})
            except llm.ProviderUnavailable as e:
                error, mode = str(e), "search"  # still show the articles found

        latency = int((time.monotonic() - started) * 1000)
        conn.execute(
            """INSERT INTO pasal.request_log (client_key, question, mode, ok, latency_ms, input_tokens, output_tokens)
               VALUES (%s,%s,%s,%s,%s,%s,%s)""",
            (key, body.question, mode, error is None, latency,
             draft.input_tokens if draft else None, draft.output_tokens if draft else None))

    return JSONResponse(headers=headers, content={
        "question": body.question,
        "mode": mode,
        "answerable": draft.answerable if draft else None,
        "paragraphs": draft.paragraphs if draft else [],
        "note": draft.note if draft else None,
        "sources": sources,
        "error": error,
        "latency_ms": latency,
    })
