"""SQLite storage. One row per item (paper, cfp, position, seminar...), deduplicated by key."""
from __future__ import annotations

import json
import re
import sqlite3
from datetime import date, datetime
from pathlib import Path

from .config import normalise_doi

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
  id INTEGER PRIMARY KEY,
  key TEXT UNIQUE NOT NULL,
  kind TEXT NOT NULL,                 -- paper | cfp | conference | position | seminar | funding
  title TEXT NOT NULL,
  url TEXT,
  doi TEXT,
  pmid TEXT,
  preprint INTEGER DEFAULT 0,
  venue TEXT,
  year INTEGER,
  pub_date TEXT,
  authors TEXT,                       -- "Last F, Last F, ..."
  abstract TEXT,
  deadline TEXT,
  event_date TEXT,
  location TEXT,
  topics TEXT DEFAULT '[]',           -- json list of topic names
  feeds TEXT DEFAULT '[]',            -- json list of feeds that found it
  score REAL DEFAULT 0,
  reasons TEXT DEFAULT '[]',          -- json list of short strings
  status TEXT DEFAULT 'new',          -- new | baseline | shown | promoted | dismissed
  found_at TEXT NOT NULL,
  shown_on TEXT,
  promoted_on TEXT,
  vault_note TEXT,
  doi_checked_on TEXT,
  doi_check TEXT                      -- ok | not-found | mismatch | error:<msg>
);
CREATE TABLE IF NOT EXISTS cites (
  item_id INTEGER REFERENCES items(id),
  method_note TEXT NOT NULL,
  method_doi TEXT NOT NULL,
  PRIMARY KEY (item_id, method_doi)
);
CREATE TABLE IF NOT EXISTS runs (
  id INTEGER PRIMARY KEY,
  started_at TEXT, finished_at TEXT, command TEXT,
  counts TEXT, errors TEXT
);
CREATE TABLE IF NOT EXISTS state (k TEXT PRIMARY KEY, v TEXT);
CREATE INDEX IF NOT EXISTS items_status ON items(status);
CREATE INDEX IF NOT EXISTS items_kind ON items(kind);
"""


def connect(path: Path) -> sqlite3.Connection:
    con = sqlite3.connect(str(path))
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript(SCHEMA)
    return con


def today() -> str:
    return date.today().isoformat()


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def norm_title(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (t or "").lower()).strip()


def make_key(rec: dict) -> str:
    doi = normalise_doi(rec.get("doi"))
    if doi:
        return "doi:" + doi
    if rec.get("pmid"):
        return "pmid:" + str(rec["pmid"])
    if rec.get("url"):
        return "url:" + rec["url"].strip()
    return "title:" + norm_title(rec["title"])


def _merge_list(old: str | None, new) -> str:
    vals = json.loads(old or "[]")
    for v in new or []:
        if v not in vals:
            vals.append(v)
    return json.dumps(vals)


FIELDS = ("kind", "title", "url", "doi", "pmid", "preprint", "venue", "year", "pub_date",
          "authors", "abstract", "deadline", "event_date", "location")


def upsert(con: sqlite3.Connection, rec: dict, status: str = "new") -> tuple[int, bool]:
    """Insert or merge an item. Returns (id, created). Existing non-empty fields are kept."""
    rec = dict(rec)
    rec["doi"] = normalise_doi(rec.get("doi")) or None
    key = make_key(rec)
    row = con.execute("SELECT * FROM items WHERE key = ?", (key,)).fetchone()
    if row is None and rec.get("title"):
        # same paper found once with and once without DOI
        nt = norm_title(rec["title"])
        if len(nt) > 30:
            for r in con.execute("SELECT * FROM items WHERE kind = ?", (rec.get("kind", "paper"),)):
                if norm_title(r["title"]) == nt:
                    row = r
                    break
    if row is None:
        cols = ["key", "status", "found_at", "topics", "feeds"] + [f for f in FIELDS if rec.get(f) is not None]
        vals = [key, status, now(), json.dumps(rec.get("topics") or []), json.dumps(rec.get("feeds") or [])]
        vals += [rec[f] for f in FIELDS if rec.get(f) is not None]
        cur = con.execute(f"INSERT INTO items ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})", vals)
        item_id, created = cur.lastrowid, True
    else:
        item_id, created = row["id"], False
        sets, vals = [], []
        for f in FIELDS:
            if rec.get(f) not in (None, "") and row[f] in (None, ""):
                sets.append(f"{f} = ?")
                vals.append(rec[f])
        sets += ["topics = ?", "feeds = ?"]
        vals += [_merge_list(row["topics"], rec.get("topics")), _merge_list(row["feeds"], rec.get("feeds"))]
        con.execute(f"UPDATE items SET {', '.join(sets)} WHERE id = ?", vals + [item_id])
    for m in rec.get("cites") or []:
        con.execute("INSERT OR IGNORE INTO cites (item_id, method_note, method_doi) VALUES (?,?,?)",
                    (item_id, m["note"], m["doi"]))
    return item_id, created


def get_state(con, k, default=None):
    r = con.execute("SELECT v FROM state WHERE k = ?", (k,)).fetchone()
    return r["v"] if r else default


def set_state(con, k, v):
    con.execute("INSERT INTO state (k, v) VALUES (?, ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v", (k, str(v)))


def log_run(con, command, started, counts, errors):
    con.execute("INSERT INTO runs (started_at, finished_at, command, counts, errors) VALUES (?,?,?,?,?)",
                (started, now(), command, json.dumps(counts), json.dumps(errors)))
