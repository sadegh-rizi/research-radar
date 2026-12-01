"""Semantic Scholar: new papers citing watched methods, and papers by followed authors."""
from __future__ import annotations

import time

from .. import http

BASE = "https://api.semanticscholar.org/graph/v1"
FIELDS = "title,externalIds,year,venue,publicationDate,authors,abstract,publicationTypes"


def _headers(api_key: str) -> dict:
    return {"x-api-key": api_key} if api_key else {}


def to_record(p: dict) -> dict:
    ext = p.get("externalIds") or {}
    doi = ext.get("DOI")
    arxiv = ext.get("ArXiv")
    url = (f"https://doi.org/{doi}" if doi else
           f"https://arxiv.org/abs/{arxiv}" if arxiv else
           f"https://www.semanticscholar.org/paper/{p.get('paperId')}")
    venue = p.get("venue") or ""
    preprint = 1 if (not doi and arxiv) or "biorxiv" in venue.lower() or "arxiv" in venue.lower() \
        or (doi or "").startswith("10.1101/") else 0
    authors = ", ".join(a.get("name", "") for a in (p.get("authors") or [])[:12])
    if len(p.get("authors") or []) > 12:
        authors += ", et al."
    return {
        "kind": "paper",
        "title": (p.get("title") or "").rstrip("."),
        "doi": doi,
        "pmid": ext.get("PubMed"),
        "url": url,
        "venue": venue or None,
        "preprint": preprint,
        "year": p.get("year"),
        "pub_date": p.get("publicationDate"),
        "authors": authors or None,
        "abstract": p.get("abstract"),
        "feeds": ["semanticscholar"],
    }


def citations(doi: str, api_key: str = "", max_pages: int = 10, pause: float = 1.1) -> list[dict]:
    """All citing papers of a DOI (up to max_pages * 100). The API gives no date order,
    so newness is decided by the database (items not seen before)."""
    out, offset = [], 0
    for _ in range(max_pages):
        r = http.get(f"{BASE}/paper/DOI:{doi}/citations",
                     params={"fields": FIELDS, "limit": 100, "offset": offset},
                     headers=_headers(api_key), ok404=True)
        if r is None:
            break
        data = r.json()
        out += [to_record(d["citingPaper"]) for d in data.get("data") or []
                if (d.get("citingPaper") or {}).get("title")]
        if "next" not in data:
            break
        offset = data["next"]
        time.sleep(pause if not api_key else 0.2)
    return out


def author_papers(author_id: str, api_key: str = "", limit: int = 100) -> list[dict]:
    r = http.get(f"{BASE}/author/{author_id}/papers", params={"fields": FIELDS, "limit": limit},
                 headers=_headers(api_key), ok404=True)
    if r is None:
        return []
    return [to_record(p) for p in r.json().get("data") or [] if p.get("title")]
