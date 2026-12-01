"""Reading and writing the Obsidian vault: digests, ticks, new notes."""
from __future__ import annotations

import re
from datetime import date, timedelta
from pathlib import Path

import yaml

from .config import normalise_doi, read_frontmatter

RADAR_DIR = Path("00 Inbox") / "Radar"
ITEM_LINE = re.compile(r"^- \[([ xX])\] .*`r:(\d+)`")
DISMISS_LINE = re.compile(r"^\s+- \[([xX])\] dismiss")
BAD_CHARS = re.compile(r'[\\/:*?"<>|#^\[\]]')


def digest_path(vault: Path, d: str) -> Path:
    return vault / RADAR_DIR / f"Radar {d}.md"


def read_ticks(vault: Path, days: int = 21) -> dict[int, str]:
    """{item_id: 'promote' | 'dismiss'} from recent digests. A ticked item line means promote."""
    out: dict[int, str] = {}
    cutoff = (date.today() - timedelta(days=days)).isoformat()
    folder = vault / RADAR_DIR
    if not folder.exists():
        return out
    for f in sorted(folder.glob("Radar *.md")):
        if f.stem[6:16] < cutoff:
            continue
        current = None
        for line in f.read_text(encoding="utf-8").splitlines():
            m = ITEM_LINE.match(line)
            if m:
                current = int(m.group(2))
                if m.group(1) in "xX":
                    out[current] = "promote"
                continue
            if current is not None and DISMISS_LINE.match(line):
                out.setdefault(current, "dismiss")
            elif line.startswith("#") or (line.startswith("- ") and not ITEM_LINE.match(line)):
                current = None
    return out


def surname(authors: str | None) -> str:
    if not authors:
        return "Unknown"
    first = authors.split(",")[0].strip()
    toks = first.split()
    if not toks:
        return "Unknown"
    # Europe PMC style "Chen J" / "van der Berg AB" -> drop trailing initials
    if len(toks) > 1 and re.fullmatch(r"[A-Z]{1,3}", toks[-1]):
        return " ".join(toks[:-1])
    return toks[-1]          # Semantic Scholar style "Jie Chen"


def short_title(title: str, words: int = 8) -> str:
    t = BAD_CHARS.sub("", title).replace("  ", " ").strip()
    w = t.split()
    s = " ".join(w[:words])
    return s.rstrip(".,;- ")


def unique_path(folder: Path, stem: str) -> Path:
    p = folder / f"{stem}.md"
    n = 2
    while p.exists():
        p = folder / f"{stem} ({n}).md"
        n += 1
    return p


def existing_source_with_doi(vault: Path, doi: str) -> str | None:
    doi = normalise_doi(doi)
    if not doi:
        return None
    for f in (vault / "10 Sources").glob("*.md"):
        if normalise_doi(read_frontmatter(f.read_text(encoding="utf-8")).get("doi")) == doi:
            return f.stem
    return None


def write_note(path: Path, frontmatter: dict, body: str) -> None:
    fm = yaml.safe_dump(frontmatter, sort_keys=False, allow_unicode=True, width=1000).strip()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"---\n{fm}\n---\n\n{body.strip()}\n", encoding="utf-8")


def open_opportunities(vault: Path, horizon_days: int) -> list[dict]:
    """Opportunity notes with a deadline or event in the horizon and status not dropped."""
    out = []
    t = date.today().isoformat()
    end = (date.today() + timedelta(days=horizon_days)).isoformat()
    for f in (vault / "80 Opportunities").glob("*.md"):
        fm = read_frontmatter(f.read_text(encoding="utf-8"))
        if fm.get("type") != "opportunity" or fm.get("status") == "dropped":
            continue
        for k in ("deadline", "event_date"):
            d = str(fm.get(k) or "")
            if t <= d <= end:
                out.append({"note": f.stem, "date": d, "what": k.replace("_", " "), "status": fm.get("status")})
    return sorted(out, key=lambda x: x["date"])
