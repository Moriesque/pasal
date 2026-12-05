"""Download the corpus from JDIH BPK (peraturan.bpk.go.id), which allows automated access to public pages.
Regulations are not protected by copyright in Indonesia (UU Hak Cipta Pasal 42).
One request every two seconds, an honest User-Agent, and each document keeps its source link."""
import json
import re
import sys
import time
from pathlib import Path

import httpx

BASE = "https://peraturan.bpk.go.id"
UA = {"User-Agent": "pasal (portfolio project; regulation search demo)"}
RAW = Path(__file__).parent.parent / "data" / "raw"

# Detail pages of the regulations in the corpus. Only ones marked "Berlaku" by JDIH BPK.
DOCS = [
    ("POJK 22/2023", "302699/peraturan-ojk-no-22-tahun-2023"),
    ("POJK 10/2022", "227369/peraturan-ojk-no-10pojk052022-tahun-2022"),
    ("PBI 22/20/2020", "219265/peraturan-bi-no-2220pbi2020"),
    ("PBI 23/7/2021", "219353/peraturan-bi-no-237pbi2021"),
    ("PBI 23/11/2021", "219370/peraturan-bi-no-2311pbi2021"),
    ("POJK 3/2024", "301678/peraturan-ojk-no-3-tahun-2024"),
    ("POJK 4/2025", "317479/peraturan-ojk-no-4-tahun-2025"),
    ("PBI 20/6/2018", "135874/peraturan-bi-no-206pbi2018-tahun-2018"),
]


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    meta = []
    with httpx.Client(headers=UA, timeout=60, follow_redirects=True) as c:
        for code, path in DOCS:
            page = c.get(f"{BASE}/Details/{path}").text
            title = re.search(r"<title>([^<]+?) - JDIH BPK", page).group(1).strip()
            status = (re.search(r"Status: ([A-Za-z ]+?)\.", page) or [None, "Tidak diketahui"])[1]
            dl = re.search(r'href="(/Download/[^"]+\.pdf)"', page).group(1)
            pdf = RAW / f"{code.replace('/', '-').replace(' ', '_')}.pdf"
            if not pdf.exists():
                time.sleep(2)
                pdf.write_bytes(c.get(BASE + dl).content)
            meta.append({"code": code, "title": title, "status": status,
                         "source_url": f"{BASE}/Details/{path}", "pdf": pdf.name})
            print(code, status, pdf.stat().st_size, file=sys.stderr)
            time.sleep(2)
    (RAW / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
