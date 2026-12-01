"""Transparent scoring: keyword hits per topic, citation of watched methods, position kind.
Every point comes with a reason string shown in the digest."""
from __future__ import annotations

import json
import re
from datetime import date

KIND_BONUS = {"phd": 4.0, "research assistant": 2.0, "postdoc": 1.0, "industry": 1.0}


def _rx(kw: str) -> re.Pattern:
    return re.compile(r"(?<![a-z0-9])" + re.escape(kw.lower()) + r"(?![a-z0-9])")


class Scorer:
    def __init__(self, profile: dict, methods: list):
        self.topics = [(t["name"], t.get("project", ""), [_rx(k) for k in t.get("keywords") or []])
                       for t in profile.get("topics", [])]
        self.event_kw = {k.lower(): _rx(k) for t in profile.get("topics", []) for k in t.get("keywords") or []}
        self.event_kw.update({k.lower(): _rx(k) for k in (profile.get("positions") or {}).get("keywords") or []})
        pos = profile.get("positions") or {}
        self.pos_kinds = [k.lower() for k in pos.get("kinds") or []]
        self.pos_kw = [_rx(k) for k in pos.get("keywords") or []]
        self.pos_loc = [l.lower() for l in pos.get("locations") or []]
        self.priority = {m.doi for m in methods if m.priority}

    def topic_hits(self, text: str) -> list[tuple[str, int]]:
        hits = []
        for name, _, kws in self.topics:
            n = sum(1 for rx in kws if rx.search(text))
            if n:
                hits.append((name, n))
        return sorted(hits, key=lambda x: -x[1])

    def score_paper(self, row, cites: list) -> tuple[float, list[str]]:
        text = f"{row['title']} {row['abstract'] or ''}".lower()
        found_by = set(json.loads(row["topics"] or "[]"))
        score, reasons = 0.0, []
        for i, (name, n) in enumerate(self.topic_hits(text)[:2]):
            if i and n < 2:            # a second topic needs at least two keywords
                break
            score += n + (0.5 if name in found_by else 0)
            reasons.append(f"topic: {name} ({n} keyword{'s' if n > 1 else ''})")
        for name in found_by - {h[0] for h in self.topic_hits(text)}:
            score += 0.5
            reasons.append(f"topic search: {name}")
        pri = [c for c in cites if c["method_doi"] in self.priority]
        oth = [c for c in cites if c["method_doi"] not in self.priority]
        if pri:
            score += 6 * min(len(pri), 2)
        if oth:
            score += 2 * min(len(oth), 3)
        if cites:
            reasons.insert(0, "cites " + ", ".join(f"[[{c['method_note']}]]" for c in (pri + oth)[:4])
                           + (" …" if len(cites) > 4 else ""))
        return score, reasons

    def score_position(self, row) -> tuple[float, list[str]]:
        text = f"{row['title']} {row['abstract'] or ''}".lower()
        kind = (row["venue"] or "other").lower()
        score, reasons = KIND_BONUS.get(kind, 0.0), [f"kind: {kind}"]
        n = sum(1 for rx in self.pos_kw if rx.search(text))
        if n:
            score += n
            reasons.append(f"{n} field keywords")
        if self.pos_loc:
            loc = f"{row['location'] or ''} {text}"
            if not any(l in loc for l in self.pos_loc):
                return 0.0, reasons + ["outside chosen locations"]
        return score, reasons

    def score_event(self, row) -> tuple[float, list[str]]:
        text = f"{row['title']} {row['abstract'] or ''}".lower()
        words = sorted(k for k, rx in self.event_kw.items() if rx.search(text))
        return float(len(words)), ([f"matches: {', '.join(words[:6])}"] if words else ["feed match"])


def rescore(con, profile: dict, methods: list) -> int:
    sc = Scorer(profile, methods)
    today = date.today().isoformat()
    rows = con.execute("SELECT * FROM items WHERE status IN ('new','shown')").fetchall()
    for r in rows:
        if r["kind"] == "paper":
            cites = [dict(c) for c in con.execute("SELECT method_note, method_doi FROM cites WHERE item_id=?", (r["id"],))]
            s, why = sc.score_paper(r, cites)
        elif r["kind"] == "position":
            s, why = sc.score_position(r)
        else:
            s, why = sc.score_event(r)
        status = r["status"]
        if r["kind"] != "paper" and r["deadline"] and r["deadline"] < today and status == "new":
            status = "expired"
        con.execute("UPDATE items SET score=?, reasons=?, status=? WHERE id=?", (s, json.dumps(why), status, r["id"]))
    return len(rows)
