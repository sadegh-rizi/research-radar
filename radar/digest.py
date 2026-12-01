"""Write today's digest note into the vault."""
from __future__ import annotations

import json
from datetime import date, timedelta

from . import db, vault
from .config import Settings, load_methods, load_profile
from .promote import week_start


def _authors_short(a: str | None) -> str:
    if not a:
        return ""
    s = vault.surname(a)
    return f"{s} et al." if "," in a else s


def _check(row) -> str:
    if row["kind"] != "paper":
        return ""
    if not row["doi"]:
        return "no DOI"
    return {"ok": "DOI checked (Crossref)", "mismatch": "DOI: Crossref title differs",
            "not-found": "DOI not on Crossref"}.get(row["doi_check"], "DOI not yet checked")


def render_item(row) -> list[str]:
    done = row["status"] == "promoted"
    box = "x" if done else " "
    title = row["title"].replace("[", "(").replace("]", ")")
    meta = []
    if row["kind"] == "paper":
        bits = [b for b in (_authors_short(row["authors"]), str(row["year"] or "")) if b]
        venue = "" if (row["venue"] or "").lower() == "preprint" else (row["venue"] or "")
        meta.append(" ".join(bits) + (f", *{venue}*" if venue else "") + (" (preprint)" if row["preprint"] else ""))
    else:
        if row["kind"] == "position" and row["venue"]:
            meta.append(row["venue"])
        if row["location"]:
            meta.append(row["location"])
        if row["deadline"]:
            meta.append(f"deadline {row['deadline']}")
        if row["event_date"] and row["event_date"] != row["deadline"]:
            meta.append(f"event {row['event_date']}")
    link = f"[link]({row['url']})" if row["url"] else ""
    head = f"- [{box}] **{title}** — " + " · ".join([m for m in meta if m] + ([link] if link else [])) + f" `r:{row['id']}`"
    if done and row["vault_note"]:
        head += f" → [[{row['vault_note']}]]"
    why = "; ".join(json.loads(row["reasons"] or "[]"))
    extra = "; ".join(x for x in (f"score {row['score']:.1f}", _check(row)) if x)
    lines = [head, f"\t- why: {why} ({extra})" if why else f"\t- {extra}"]
    if not done:
        lines.append("\t- [ ] dismiss" if row["status"] != "dismissed" else "\t- [x] dismiss")
    return lines


def run(cfg: Settings, day: str | None = None) -> str:
    con = db.connect(cfg.db)
    profile = load_profile(cfg.vault)
    methods = load_methods(cfg.vault, profile)
    lim = profile["limits"]
    day = day or db.today()
    horizon = (date.fromisoformat(day) + timedelta(days=int(lim["deadline_horizon_days"]))).isoformat()
    priority = {m.doi for m in methods if m.priority}
    minscore = float(lim["min_score"])

    def pick(sql, args=()):
        # items already in today's digest (re-run) or new ones
        return con.execute(f"SELECT * FROM items WHERE (shown_on = ? OR status = 'new') AND {sql}", (day, *args)).fetchall()

    papers = pick("kind='paper' ORDER BY score DESC")
    comp_ids = {r["item_id"] for r in con.execute(
        f"SELECT item_id FROM cites WHERE method_doi IN ({','.join('?' * len(priority)) or 'NULL'})", tuple(priority))}
    competitors = [r for r in papers if r["id"] in comp_ids]
    others = [r for r in papers if r["id"] not in comp_ids and r["score"] >= minscore][: int(lim["digest_papers"])]
    events = [r for r in pick("kind IN ('cfp','conference','seminar','funding') ORDER BY COALESCE(deadline, event_date, '9999')")
              if (r["deadline"] or r["event_date"] or "9999") <= horizon and r["score"] >= minscore / 2]
    positions = [r for r in pick("kind='position' ORDER BY score DESC") if r["score"] > 0][:20]
    mine = vault.open_opportunities(cfg.vault, int(lim["deadline_horizon_days"]))

    shown = competitors + others + events + positions
    for r in shown:
        if r["status"] == "new":
            con.execute("UPDATE items SET status='shown', shown_on=? WHERE id=?", (day, r["id"]))
    con.commit()
    # re-read so promoted/dismissed states are current
    ids = [r["id"] for r in shown]
    rows = {r["id"]: r for r in con.execute(f"SELECT * FROM items WHERE id IN ({','.join('?' * len(ids)) or 'NULL'})", ids)}

    def block(rs):
        out = []
        for r in rs:
            out += render_item(rows[r["id"]])
        return out or ["Nothing new."]

    cap = int(lim["promote_per_week"])
    used = con.execute("SELECT COUNT(*) FROM items WHERE kind='paper' AND status='promoted' AND promoted_on >= ?",
                       (week_start(),)).fetchone()[0]
    new_counts = {k: v for k, v in con.execute(
        "SELECT kind, COUNT(*) FROM items WHERE date(found_at) = ? AND status != 'baseline' GROUP BY kind", (day,))}
    errors = (db.get_state(con, "last_fetch_errors") or "").strip()
    last_promote = json.loads(db.get_state(con, "last_promote") or "{}")
    if last_promote.get("date") != day:
        last_promote = {}
    problems = [r for r in shown if r["kind"] == "paper" and r["doi_check"] in ("mismatch", "not-found")]

    L = [f"# Radar {day}", "",
         f"Found today: {', '.join(f'{v} {k}' for k, v in new_counts.items()) or 'nothing'} · "
         f"in this digest: {len(shown)} · papers promoted this week: {used}/{cap}", "",
         "Tick an item to promote it (the next run creates a Source or Opportunity note). Tick **dismiss** to hide it for good. "
         "Unticked items are not shown again.", ""]
    L += ["## WREN competitor watch", "New papers citing a priority method (`doc/radar-profile.md`, `citation_watch`).", ""] + block(competitors) + [""]
    L += ["## Papers", ""] + block(others) + [""]
    L += ["## Your opportunities: upcoming dates", ""]
    L += [f"- {o['date']} — [[{o['note']}]] ({o['what']}; {o['status']})" for o in mine] or ["None in the next "
                                                                                             f"{lim['deadline_horizon_days']} days."]
    L += ["", f"## New calls, conferences and seminars (until {horizon})", ""] + block(events) + [""]
    L += ["## Positions", ""] + block(positions) + [""]
    L += ["## Run notes", ""]
    notes = []
    if last_promote.get("created"):
        notes.append("Created at this run: " + ", ".join(f"[[{n}]]" for n in last_promote["created"]))
    if last_promote.get("queued"):
        notes.append(f"Weekly cap reached; {len(last_promote['queued'])} ticked papers wait for next week: "
                     + ", ".join(f"`r:{i}`" for i in last_promote["queued"]))
    if problems:
        notes.append("DOI problems (notes will say needs-check): " + ", ".join(f"`r:{r['id']}` {r['doi_check']}" for r in problems))
    if errors:
        notes += ["Fetch errors:"] + [f"\t- {e}" for e in errors.splitlines()]
    L += [f"- {n}" for n in notes] or ["- No problems."]
    L += ["", f"Generated by research-radar at {db.now()}. Scores and reasons are keyword and citation rules, not judgments of quality."]

    path = vault.digest_path(cfg.vault, day)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"[digest] {path} ({len(competitors)} competitor, {len(others)} papers, {len(events)} events, {len(positions)} positions)")
    return str(path)
