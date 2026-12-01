"""Europe PMC topic search (journal articles and preprints, incl. bioRxiv/medRxiv)."""
from __future__ import annotations

from .. import http

URL = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"


def to_record(r: dict, topic: str) -> dict:
    journal = ((r.get("journalInfo") or {}).get("journal") or {}).get("title")
    preprint = r.get("source") == "PPR" or (r.get("pubType") or "").lower().find("preprint") >= 0
    if not journal and preprint:
        journal = ((r.get("bookOrReportDetails") or {}).get("publisher")) or "preprint"
    doi = r.get("doi")
    url = f"https://doi.org/{doi}" if doi else f"https://europepmc.org/article/{r.get('source')}/{r.get('id')}"
    year = r.get("pubYear")
    return {
        "kind": "paper",
        "title": (r.get("title") or "").rstrip("."),
        "doi": doi,
        "pmid": r.get("pmid"),
        "url": url,
        "venue": journal,
        "preprint": 1 if preprint else 0,
        "year": int(year) if str(year or "").isdigit() else None,
        "pub_date": r.get("firstPublicationDate"),
        "authors": r.get("authorString"),
        "abstract": r.get("abstractText"),
        "topics": [topic],
        "feeds": ["europepmc"],
    }


def search(query: str, since: str, until: str, topic: str, max_results: int = 300) -> list[dict]:
    q = f"({query}) AND FIRST_PDATE:[{since} TO {until}]"
    params = {"query": q, "format": "json", "resultType": "core", "pageSize": 100, "cursorMark": "*",
              "sort": "FIRST_PDATE desc"}
    out: list[dict] = []
    while len(out) < max_results:
        r = http.get(URL, params=params)
        data = r.json()
        results = (data.get("resultList") or {}).get("result") or []
        out += [to_record(x, topic) for x in results if x.get("title")]
        nxt = data.get("nextCursorMark")
        if not results or not nxt or nxt == params["cursorMark"]:
            break
        params["cursorMark"] = nxt
    return out[:max_results]
