"""Crossref check of DOIs before they can reach the vault (vault rule: identifiers are checked)."""
from __future__ import annotations

from difflib import SequenceMatcher

from . import http
from .db import norm_title, today

URL = "https://api.crossref.org/works/"


def check(doi: str, title: str, mailto: str = "") -> tuple[str, str | None]:
    """Returns (result, crossref_title). result: ok | mismatch | not-found | error:<msg>."""
    try:
        r = http.get(URL + doi, params={"mailto": mailto} if mailto else None, ok404=True)
    except Exception as e:  # network, 5xx after retries
        return f"error:{type(e).__name__}", None
    if r is None:
        return "not-found", None
    msg = r.json().get("message") or {}
    ct = " ".join(msg.get("title") or [])
    if not ct:
        return "ok", None
    sim = SequenceMatcher(None, norm_title(ct), norm_title(title)).ratio()
    return ("ok" if sim >= 0.8 else "mismatch"), ct


def check_pending(con, mailto: str = "", min_score: float = 0.0, limit: int = 200) -> dict:
    """Check DOIs of candidate papers that have not been checked yet."""
    rows = con.execute(
        "SELECT id, doi, title FROM items WHERE kind='paper' AND doi IS NOT NULL AND doi_checked_on IS NULL "
        "AND status IN ('new','shown') AND score >= ? ORDER BY score DESC LIMIT ?", (min_score, limit)).fetchall()
    counts = {"checked": 0, "ok": 0, "problem": 0}
    for r in rows:
        res, _ = check(r["doi"], r["title"], mailto)
        if res.startswith("error"):
            counts["problem"] += 1
            continue        # retry next run
        con.execute("UPDATE items SET doi_checked_on = ?, doi_check = ? WHERE id = ?", (today(), res, r["id"]))
        counts["checked"] += 1
        counts["ok" if res == "ok" else "problem"] += 1
    return counts
