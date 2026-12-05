"""Split each regulation into its articles (pasal), with the chapter (bab) as context.
The elucidation part (Penjelasan) is left out: it repeats the article numbers with different text.
Long articles are split at their paragraph (ayat) boundaries so each chunk stays readable."""
import json
import re
import subprocess
import sys
from pathlib import Path

RAW = Path(__file__).parent.parent / "data" / "raw"
OUT = Path(__file__).parent.parent / "data" / "chunks.jsonl"

HEAD = re.compile(r"^\s*Pasal\s+(\d+[A-Z]?)\s*$")
BAB = re.compile(r"^\s*BAB\s+([IVXLC]+)\s*$")
NOISE = re.compile(r"^\s*(-\s*\d+\s*-|\d+\s*/\s*\d+|www\.\S+|jdih\.\S+|SALINAN|PRESIDEN REPUBLIK INDONESIA|OTORITAS JASA KEUANGAN|REPUBLIK INDONESIA)\s*$", re.I)
MAX = 1800


def text_of(pdf: Path) -> list[str]:
    out = subprocess.run(["pdftotext", "-q", "-layout", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
    lines = [l.rstrip() for l in out.replace("\f", "\n").split("\n")]
    # Cut before the elucidation, which restates every article.
    for i, l in enumerate(lines):
        if re.match(r"^\s*PENJELASAN\s*$", l) or re.match(r"^\s*PENJELASAN\s+ATAS\b", l):
            lines = lines[:i]
            break
    return [l for l in lines if not NOISE.match(l)]


def split_long(body: str) -> list[str]:
    if len(body) <= MAX:
        return [body]
    parts = re.split(r"(?=\n\(\d+\)\s)", body)
    if len(parts) == 1:  # no ayat: split at numbered items, e.g. the definitions in Pasal 1
        parts = re.split(r"(?=\n\d+\.\s)", body)
    chunks, cur = [], ""
    for p in parts:
        if cur and len(cur) + len(p) > MAX:
            chunks.append(cur.strip())
            cur = ""
        cur += p
    if cur.strip():
        chunks.append(cur.strip())
    return chunks


def clean(s: str) -> str:
    s = "\n".join(l.strip() for l in s.split("\n"))
    s = re.sub(r"-\n(\w)", r"\1", s)          # words broken across lines
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n{2,}", "\n", s)
    return s.strip()


def parse(doc: dict) -> list[dict]:
    lines = text_of(RAW / doc["pdf"])
    out, bab, cur, cur_bab, buf, seen = [], None, None, None, [], set()

    def flush():
        if cur is None:
            return
        body = clean("\n".join(buf))
        if len(body) < 20:
            return
        for k, piece in enumerate(split_long(body)):
            out.append({"doc": doc["code"], "pasal": cur, "part": k + 1, "bab": cur_bab, "text": piece})

    i = 0
    while i < len(lines):
        l = lines[i]
        m_bab = BAB.match(l)
        if m_bab:
            # The chapter title is the uppercase line(s) right under "BAB n".
            title = []
            for x in lines[i + 1:i + 5]:
                x = x.strip()
                if not x:
                    if title:
                        break
                    continue
                if x.upper() != x or HEAD.match(x):
                    break
                title.append(x)
            bab = f"BAB {m_bab.group(1)} {' '.join(title).title()}".strip()
        m = HEAD.match(l)
        if m and m.group(1) not in seen:
            flush()
            cur, cur_bab, buf = m.group(1), bab, []
            seen.add(cur)
        elif cur is not None and not m_bab:
            buf.append(l)
        i += 1
    flush()
    return out


def main() -> None:
    meta = json.loads((RAW / "meta.json").read_text())
    n = 0
    with OUT.open("w") as f:
        for doc in meta:
            chunks = parse(doc)
            for c in chunks:
                f.write(json.dumps(c, ensure_ascii=False) + "\n")
            n += len(chunks)
            print(doc["code"], len({c["pasal"] for c in chunks}), "pasal,", len(chunks), "chunks", file=sys.stderr)
    print("total", n, file=sys.stderr)


if __name__ == "__main__":
    main()
