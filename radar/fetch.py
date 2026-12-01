"""Fetch from all sources into radar.db, then rescore and check DOIs on Crossref."""
from __future__ import annotations

from datetime import date, timedelta

from . import crossref, db, http
from .config import Settings, load_methods, load_profile
from .score import rescore
from .sources import europepmc, feeds, semanticscholar


def log(msg: str) -> None:
    print(f"[fetch] {msg}", flush=True)


def _old(rec: dict, cutoff: str) -> bool:
    d = rec.get("pub_date")
    if d:
        return d[:10] < cutoff
    y = rec.get("year")
    return bool(y) and int(y) < date.today().year


def run(cfg: Settings, only: set[str] | None = None, all_methods: bool = False) -> dict:
    http.configure(cfg.contact_email)
    con = db.connect(cfg.db)
    profile = load_profile(cfg.vault)
    methods = load_methods(cfg.vault, profile)
    started = db.now()
    t = date.today()
    since = db.get_state(con, "last_fetch_date") or (t - timedelta(days=cfg.first_run_days)).isoformat()
    until = t.isoformat()
    counts: dict[str, int] = {}
    errors: list[str] = []

    def want(name):
        return not only or name in only

    def add(recs, feed, status="new"):
        n = 0
        for rec in recs:
            _, created = db.upsert(con, rec, status=status)
            n += created
        counts[feed] = counts.get(feed, 0) + n
        con.commit()

    # 1. topic searches
    if want("epmc"):
        for topic in profile["topics"]:
            try:
                add(europepmc.search(topic["query"], since, until, topic["name"]), "europepmc")
            except Exception as e:
                errors.append(f"Europe PMC, topic '{topic['name']}': {e}")
        log(f"Europe PMC: {counts.get('europepmc', 0)} new since {since}")

    # 2. citation watch: priority methods daily, the rest spread over the week
    if want("s2"):
        cutoff = (t - timedelta(days=cfg.citation_backfill_days)).isoformat()
        rest = [m for m in methods if not m.priority]
        todays = [m for m in methods if m.priority] + (rest if all_methods else
                                                       [m for i, m in enumerate(rest) if i % 7 == t.weekday()])
        for m in todays:
            try:
                recs = semanticscholar.citations(m.doi, cfg.s2_api_key, cfg.s2_max_pages)
            except Exception as e:
                errors.append(f"Semantic Scholar, citations of {m.note}: {e}")
                continue
            first = db.get_state(con, f"baselined:{m.doi}") is None
            for r in recs:
                r["cites"] = [{"note": m.note, "doi": m.doi}]
            new = [r for r in recs if not _old(r, cutoff)]
            old = [r for r in recs if _old(r, cutoff)]
            add(new, "citations")
            add(old, "citations-old", status="baseline")   # never shown; kept for the graph
            if first:
                db.set_state(con, f"baselined:{m.doi}", until)
        log(f"Citation watch: {len(todays)} methods, {counts.get('citations', 0)} new citing papers")
        for a in profile.get("authors") or []:
            try:
                recs = [r for r in semanticscholar.author_papers(str(a), cfg.s2_api_key)
                        if (r.get("pub_date") or "") >= since]
                add(recs, "authors")
            except Exception as e:
                errors.append(f"Semantic Scholar, author {a}: {e}")

    # 3. feeds
    if want("feeds"):
        for url in profile["cfp_feeds"]:
            try:
                add(feeds.cfp_items(url), "cfp")
            except Exception as e:
                errors.append(f"CFP feed {url}: {e}")
        for url in profile["position_feeds"]:
            try:
                add(feeds.position_items(url), "positions")
            except Exception as e:
                errors.append(f"Position feed {url}: {e}")
        for url in profile["seminar_feeds"]:
            try:
                add(feeds.seminar_items(url, until), "seminars")
            except Exception as e:
                errors.append(f"Seminar feed {url}: {e}")

    rescore(con, profile, methods)
    con.commit()
    if want("crossref"):
        cc = crossref.check_pending(con, cfg.contact_email, profile["limits"]["min_score"])
        counts.update({f"crossref_{k}": v for k, v in cc.items()})
        log(f"Crossref: {cc}")
    if not only:
        db.set_state(con, "last_fetch_date", until)
    db.set_state(con, "last_fetch_errors", "\n".join(errors))
    db.log_run(con, "fetch", started, counts, errors)
    con.commit()
    for e in errors:
        log("ERROR " + e)
    return {"counts": counts, "errors": errors}
