"""RSS feeds for calls for papers and positions; iCal for seminars."""
from __future__ import annotations

import re
from datetime import datetime

import feedparser

from .. import http

MONTH_DATE = re.compile(r"([A-Z][a-z]{2,8}\.? \d{1,2},? \d{4})")
ISO_DATE = re.compile(r"(\d{4}-\d{2}-\d{2})")


def parse_date(s: str | None) -> str | None:
    if not s:
        return None
    m = ISO_DATE.search(s)
    if m:
        return m.group(1)
    m = MONTH_DATE.search(s)
    if not m:
        return None
    txt = m.group(1).replace(".", "").replace(",", "")
    for fmt in ("%b %d %Y", "%B %d %Y"):
        try:
            return datetime.strptime(txt, fmt).date().isoformat()
        except ValueError:
            pass
    return None


def _field(text: str, label: str) -> str | None:
    m = re.search(rf"(?:{label})\s*:?\s*([^\n<|]+)", text, re.I)
    return m.group(m.lastindex).strip() if m else None


def _strip(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html or "")).strip()


def fetch(url: str) -> feedparser.FeedParserDict:
    r = http.get(url)
    return feedparser.parse(r.content)


def cfp_items(url: str) -> list[dict]:
    feed = fetch(url)
    out = []
    for e in feed.entries:
        desc = _strip(e.get("summary") or e.get("description") or "")
        title = (e.get("title") or "").strip()
        deadline = parse_date(_field(desc, r"(Submission )?Deadline"))
        when = _field(desc, "When")
        out.append({
            "kind": "cfp",
            "title": title,
            "url": e.get("link"),
            "deadline": deadline,
            "event_date": parse_date(when),
            "location": _field(desc, "Where"),
            "abstract": desc[:2000] or None,
            "feeds": [url],
        })
    return out


KIND_WORDS = [
    ("phd", re.compile(r"\b(ph\.?d|doctoral|doctorate|promotion|doktorand)", re.I)),
    ("postdoc", re.compile(r"\b(post-?doc|postdoctoral)", re.I)),
    ("research assistant", re.compile(r"\bresearch (assistant|associate|technician)|\bscientific (assistant|staff)", re.I)),
    ("industry", re.compile(r"\b(scientist|engineer|analyst)\b", re.I)),
]


def position_kind(text: str) -> str:
    for kind, rx in KIND_WORDS:
        if rx.search(text):
            return kind
    return "other"


def position_items(url: str) -> list[dict]:
    feed = fetch(url)
    out = []
    for e in feed.entries:
        desc = _strip(e.get("summary") or e.get("description") or "")
        title = (e.get("title") or "").strip()
        out.append({
            "kind": "position",
            "title": title,
            "url": e.get("link"),
            "deadline": parse_date(_field(desc, r"(Application )?(Deadline|Closing date|Closes)")),
            "location": _field(desc, r"(Location|Where|City)"),
            "abstract": desc[:3000] or None,
            "venue": position_kind(title + " " + desc),   # stored in venue for positions: the kind
            "feeds": [url],
        })
    return out


def seminar_items(url: str, since: str) -> list[dict]:
    """Minimal iCal reader: VEVENT with SUMMARY, DTSTART, LOCATION, URL. Future events only."""
    txt = http.get(url).text.replace("\r\n ", "").replace("\n ", "")
    out = []
    for block in txt.split("BEGIN:VEVENT")[1:]:
        def g(name):
            m = re.search(rf"^{name}(;[^:]*)?:(.*)$", block, re.M)
            return m.group(2).strip() if m else None
        start = g("DTSTART")
        d = f"{start[:4]}-{start[4:6]}-{start[6:8]}" if start and len(start) >= 8 else None
        if not d or d < since:
            continue
        out.append({"kind": "seminar", "title": (g("SUMMARY") or "Seminar").replace("\\,", ","),
                    "url": g("URL") or url, "event_date": d, "deadline": d,
                    "location": (g("LOCATION") or "").replace("\\,", ",") or None,
                    "abstract": (g("DESCRIPTION") or "").replace("\\n", " ")[:2000] or None,
                    "feeds": [url]})
    return out
