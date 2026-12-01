"""Command line: python -m radar <command>"""
from __future__ import annotations

import argparse
import json
import sys

from . import db, digest, fetch, promote
from .config import load_methods, load_profile, load_settings


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="radar", description="Research radar for the knowledge-base vault")
    ap.add_argument("--config", default="radar.yaml")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check", help="validate config, profile and watched methods; no network")
    f = sub.add_parser("fetch", help="fetch, score and check DOIs")
    f.add_argument("--only", nargs="*", choices=["epmc", "s2", "feeds", "crossref"])
    f.add_argument("--all-methods", action="store_true", help="citation watch for every method today")
    sub.add_parser("promote", help="create notes for ticked digest items")
    d = sub.add_parser("digest", help="write today's digest")
    d.add_argument("--date")
    dl = sub.add_parser("daily", help="promote, fetch, digest (what Task Scheduler runs)")
    dl.add_argument("--all-methods", action="store_true")
    sub.add_parser("stats", help="counts by kind and status, last runs")
    a = ap.parse_args(argv)

    cfg = load_settings(a.config)
    if a.cmd == "check":
        prof = load_profile(cfg.vault)
        ms = load_methods(cfg.vault, prof)
        print(f"vault: {cfg.vault}\ndb: {cfg.db}\ntopics: {len(prof['topics'])}\n"
              f"watched methods: {len(ms)} ({sum(m.priority for m in ms)} priority: "
              f"{', '.join(m.note[9:] for m in ms if m.priority)})\n"
              f"feeds: cfp {len(prof['cfp_feeds'])}, positions {len(prof['position_feeds'])}, seminars {len(prof['seminar_feeds'])}\n"
              f"limits: {prof['limits']}")
        db.connect(cfg.db).close()
        return 0
    if a.cmd == "fetch":
        r = fetch.run(cfg, set(a.only) if a.only else None, a.all_methods)
        return 1 if r["errors"] and not r["counts"] else 0
    if a.cmd == "promote":
        promote.run(cfg)
        return 0
    if a.cmd == "digest":
        digest.run(cfg, a.date)
        return 0
    if a.cmd == "daily":
        promote.run(cfg)
        fetch.run(cfg, None, a.all_methods)
        digest.run(cfg)
        return 0
    if a.cmd == "stats":
        con = db.connect(cfg.db)
        for r in con.execute("SELECT kind, status, COUNT(*) n FROM items GROUP BY kind, status ORDER BY kind, status"):
            print(f"{r['kind']:<10} {r['status']:<10} {r['n']}")
        print("last runs:")
        for r in con.execute("SELECT started_at, command, counts, errors FROM runs ORDER BY id DESC LIMIT 5"):
            print(f"  {r['started_at']} {r['command']} {r['counts']} errors={len(json.loads(r['errors']))}")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
