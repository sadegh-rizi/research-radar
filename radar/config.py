"""Configuration: local settings (radar.yaml), the vault's radar profile, and watched methods."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

FRONTMATTER = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.S)
YAML_BLOCK = re.compile(r"```yaml\s*\n(.*?)\n```", re.S)


@dataclass
class Settings:
    vault: Path
    db: Path
    contact_email: str = ""
    s2_api_key: str = ""
    first_run_days: int = 7
    citation_backfill_days: int = 30
    s2_max_pages: int = 10


@dataclass
class Method:
    note: str            # note name without .md, e.g. "Method - STmut"
    doi: str
    family: str = ""
    tags: list[str] = field(default_factory=list)
    priority: bool = False


def load_settings(path: str | os.PathLike = "radar.yaml") -> Settings:
    path = Path(path)
    if not path.exists():
        raise SystemExit(f"{path} not found. Copy radar.example.yaml to radar.yaml and set the vault path.")
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    base = path.resolve().parent
    vault = Path(raw["vault"]).expanduser()
    db = Path(raw.get("db", "radar.db")).expanduser()
    if not db.is_absolute():
        db = base / db
    return Settings(
        vault=vault,
        db=db,
        contact_email=raw.get("contact_email", ""),
        s2_api_key=os.environ.get("S2_API_KEY", raw.get("s2_api_key", "")) or "",
        first_run_days=int(raw.get("first_run_days", 7)),
        citation_backfill_days=int(raw.get("citation_backfill_days", 30)),
        s2_max_pages=int(raw.get("s2_max_pages", 10)),
    )


def read_frontmatter(text: str) -> dict:
    m = FRONTMATTER.match(text)
    if not m:
        return {}
    try:
        return yaml.safe_load(m.group(1)) or {}
    except yaml.YAMLError:
        return {}


def load_profile(vault: Path) -> dict:
    p = vault / "doc" / "radar-profile.md"
    if not p.exists():
        raise SystemExit(f"Profile not found: {p}")
    m = YAML_BLOCK.search(p.read_text(encoding="utf-8"))
    if not m:
        raise SystemExit(f"No ```yaml block in {p}")
    prof = yaml.safe_load(m.group(1)) or {}
    prof.setdefault("topics", [])
    prof.setdefault("citation_watch", {})
    prof.setdefault("authors", [])
    prof.setdefault("positions", {})
    for k in ("cfp_feeds", "position_feeds", "seminar_feeds"):
        prof[k] = prof.get(k) or []
    lim = {"digest_papers": 15, "promote_per_week": 20, "deadline_horizon_days": 56, "min_score": 2.0}
    lim.update(prof.get("limits") or {})
    prof["limits"] = lim
    return prof


def normalise_doi(doi: str | None) -> str:
    if not doi:
        return ""
    d = str(doi).strip().lower()
    d = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:)", "", d)
    return d


def load_methods(vault: Path, profile: dict) -> list[Method]:
    cw = profile.get("citation_watch", {})
    folder = vault / cw.get("methods_folder", "60 Methods")
    ptags = set(cw.get("priority_tags") or [])
    pfams = set(cw.get("priority_families") or [])
    out = []
    for f in sorted(folder.glob("Method - *.md")):
        fm = read_frontmatter(f.read_text(encoding="utf-8"))
        doi = normalise_doi(fm.get("doi"))
        if not doi.startswith("10."):
            continue
        tags = [str(t) for t in (fm.get("tags") or [])]
        fam = str(fm.get("family") or "")
        out.append(Method(note=f.stem, doi=doi, family=fam, tags=tags,
                          priority=bool(ptags & set(tags)) or fam in pfams))
    return out
