"""Turn ticked digest items into vault notes (Source / Opportunity), within the weekly cap."""
from __future__ import annotations

import json
from datetime import date, timedelta

from . import db, vault
from .config import Settings, load_profile

KIND_LABEL = {"cfp": "CFP", "conference": "Conference", "position": "Position",
              "seminar": "Seminar", "funding": "Funding"}


def week_start() -> str:
    t = date.today()
    return (t - timedelta(days=t.weekday())).isoformat()


def _id_verified(row) -> str:
    c, d = row["doi_check"], row["doi_checked_on"]
    if not row["doi"]:
        return "needs-check: no DOI found by research-radar"
    if c == "ok":
        return f"Crossref, {d} (research-radar)"
    if c == "mismatch":
        return f"needs-check: Crossref title differs from the feed's title ({d}, research-radar)"
    if c == "not-found":
        return f"needs-check: DOI not found on Crossref ({d}, research-radar)"
    return "needs-check: DOI not yet checked on Crossref"


def _projects(row, profile) -> list[str]:
    names = json.loads(row["topics"] or "[]")
    reasons = json.loads(row["reasons"] or "[]")
    for t in profile["topics"]:
        if any(t["name"] in r for r in reasons) and t["name"] not in names:
            names.append(t["name"])
    out = []
    for t in profile["topics"]:
        if t["name"] in names and t.get("project") and t["project"] not in out:
            out.append(t["project"])
    return out


def source_note(cfg: Settings, con, row, profile, digest_day: str) -> str:
    cites = [c["method_note"] for c in con.execute("SELECT method_note FROM cites WHERE item_id=?", (row["id"],))]
    projects = _projects(row, profile)
    year = row["year"] or (row["pub_date"] or "")[:4] or "n.d."
    stem = f"Source - {vault.surname(row['authors'])} {year} - {vault.short_title(row['title'])}"
    path = vault.unique_path(cfg.vault / "10 Sources", stem)
    fm = {
        "type": "source", "status": "unread",
        "first_author": vault.surname(row["authors"]), "year": int(year) if str(year).isdigit() else None,
        "title": row["title"], "venue": row["venue"] or "", "doi": row["doi"] or "",
        "url": row["url"], "preprint": bool(row["preprint"]),
        "id_verified": _id_verified(row), "tags": ["source", "radar"],
    }
    rel = [f"- Project: [[{p}]] (radar topic match; reasoning)" for p in projects] or ["- Project: "]
    if cites:
        rel.append("- Cites: " + ", ".join(f"[[{c}]]" for c in cites) + " (source: Semantic Scholar citation data)")
    body = f"""# {row['title']}

> Created {db.today()} by research-radar from [[Radar {digest_day}]] (item `r:{row['id']}`). Summary not yet written; the daily Claude task writes it from the abstract stored in `radar.db` and labels it "abstract only". Set `status: read` once checked against the full text.

## Summary

## Key findings (with location)
-

## Data and methods
- Data:
- Methods:

## Limitations and doubts
-

## Relation to my work
{chr(10).join(rel)}

## Extracted
- Concepts:
- Claims (add to [[Claim ledger]]):

## Related
-
"""
    vault.write_note(path, fm, body)
    return path.stem


def opportunity_note(cfg: Settings, row, profile, digest_day: str) -> str:
    kind = row["kind"]
    label = KIND_LABEL.get(kind, "Opportunity")
    stem = f"{label} - {vault.short_title(row['title'], 10)}"
    path = vault.unique_path(cfg.vault / "80 Opportunities", stem)
    projects = _projects(row, profile)
    fm = {
        "type": "opportunity", "kind": kind, "status": "watching",
        "deadline": row["deadline"], "event_date": row["event_date"],
        "location": row["location"] or "", "url": row["url"],
        "project": f"[[{projects[0]}]]" if projects else "", "found": db.today(),
        "tags": ["opportunity", "radar"],
    }
    pos_kind = f" Position type (from the listing text): {row['venue']}." if kind == "position" else ""
    body = f"""# {row['title']}

> Created {db.today()} by research-radar from [[Radar {digest_day}]] (item `r:{row['id']}`). Dates come from the feed; check them on the official page.{pos_kind}

## What it is
(source: {row['url']})

## Fit
-

## Requirements and deadlines
- Deadline (feed): {row['deadline'] or 'not given'}

## Next step
- [ ] Check the official page
"""
    vault.write_note(path, fm, body)
    return path.stem


def run(cfg: Settings) -> dict:
    con = db.connect(cfg.db)
    profile = load_profile(cfg.vault)
    cap = int(profile["limits"]["promote_per_week"])
    ticks = vault.read_ticks(cfg.vault)
    used = con.execute("SELECT COUNT(*) FROM items WHERE kind='paper' AND status='promoted' AND promoted_on >= ?",
                       (week_start(),)).fetchone()[0]
    created, dismissed, queued, linked = [], 0, [], []
    for item_id, action in sorted(ticks.items()):
        row = con.execute("SELECT * FROM items WHERE id=?", (item_id,)).fetchone()
        if row is None or row["status"] in ("promoted", "dismissed"):
            continue
        if action == "dismiss":
            con.execute("UPDATE items SET status='dismissed' WHERE id=?", (item_id,))
            dismissed += 1
            continue
        day = row["shown_on"] or db.today()
        if row["kind"] == "paper":
            existing = vault.existing_source_with_doi(cfg.vault, row["doi"])
            if existing:
                note = existing
                linked.append(note)
            elif used >= cap:
                queued.append(item_id)
                continue
            else:
                note = source_note(cfg, con, row, profile, day)
                used += 1
                created.append(note)
        else:
            note = opportunity_note(cfg, row, profile, day)
            created.append(note)
        con.execute("UPDATE items SET status='promoted', promoted_on=?, vault_note=? WHERE id=?",
                    (db.today(), note, item_id))
    db.set_state(con, "last_promote", json.dumps({"date": db.today(), "created": created, "linked": linked,
                                                  "queued": queued, "dismissed": dismissed}))
    con.commit()
    print(f"[promote] created {len(created)}, linked to existing {len(linked)}, dismissed {dismissed}, "
          f"queued (weekly cap {cap}) {len(queued)}; papers promoted this week: {used}/{cap}")
    for n in created:
        print(f"[promote]   + {n}")
    return {"created": created, "linked": linked, "queued": queued, "dismissed": dismissed, "used": used, "cap": cap}
