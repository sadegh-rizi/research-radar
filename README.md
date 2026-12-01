# research-radar

Collects new papers, citing papers, calls for papers, positions and seminars, scores them against the profile in the knowledge-base vault, and writes a daily digest note into the vault. Ticked digest items become Source or Opportunity notes.

Plan and decisions: knowledge-base `doc/decisions/2026-12-01-research-radar-plan.md`. What it looks for: knowledge-base `doc/radar-profile.md` (edit there, not here).

```
Windows Task Scheduler, 06:30 daily ── python -m radar daily
   1. promote   ticked items in recent digests → 10 Sources/ or 80 Opportunities/ (≤ 20 papers a week)
   2. fetch     Europe PMC topic searches · Semantic Scholar citation watch (80 methods) · RSS/iCal feeds
                → radar.db; rescore; Crossref check of candidate DOIs
   3. digest    00 Inbox/Radar/Radar YYYY-MM-DD.md
Claude scheduled task, after it ── CLAUDE_DAILY.md: summaries from abstracts, kb-state, commit on task/radar-YYYY-Www
```

## Setup (Windows, once)

```powershell
cd "D:\#University\#MS-SystemsBio\Master_Thesis\repos\research-radar"
py -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
copy radar.example.yaml radar.yaml      # set contact_email; vault path is already filled in
.\.venv\Scripts\python -m radar check   # no network: validates config, profile, watched methods
```

First real run (takes a few minutes: the first citation pass reads every method's citations once):

```powershell
.\.venv\Scripts\python -m radar fetch --all-methods
.\.venv\Scripts\python -m radar digest
.\.venv\Scripts\python -m radar stats
```

Open `00 Inbox/Radar/Radar <today>.md` in Obsidian. When the digests look right for a few days, schedule it:

```powershell
.\scripts\install-task.ps1            # daily at 06:30; -At "07:15" to change
```

## Commands

| Command | Does |
|---|---|
| `check` | validate config, profile, watched methods (no network) |
| `fetch [--only epmc s2 feeds crossref] [--all-methods]` | collect, score, check DOIs |
| `digest [--date YYYY-MM-DD]` | write the digest (re-running the same day regenerates it with the same items) |
| `promote` | create notes for ticked items |
| `daily` | promote → fetch → digest |
| `stats` | counts by kind and status, last runs |

## How the digest works

- Item line ticked = promote. The nested `- [ ] dismiss` ticked = never show again. Unticked items are not shown again (they stay in the database).
- `r:<id>` at the end of a line is the item's id in `radar.db`; do not edit it.
- "why" lists every scoring reason: topic keyword hits, cited watched methods, position kind. Scores are rules, not judgments.
- Citation watch: priority methods (tag `wren-competitor` or a priority family in the profile) every day; the other methods on one weekday each. Citing papers older than `citation_backfill_days` are stored as `baseline` and never shown, so the first run is not flooded.

## Querying with an LLM

`radar.db` is plain SQLite. To query it from Claude Code, add a SQLite MCP server pointed at it, or ask Claude to run SQL on it. Useful tables: `items` (everything), `cites` (item → watched method), `runs`.

```sql
-- calls with deadlines before the midterm
SELECT title, deadline, location FROM items WHERE kind='cfp' AND deadline <= '2027-02-12' ORDER BY deadline;
-- what cited the WREN competitors this month
SELECT c.method_note, i.title, i.pub_date FROM cites c JOIN items i ON i.id=c.item_id
WHERE c.method_note IN ('Method - STmut','Method - scSNViz','Method - SpaceTracer') AND i.found_at >= date('now','-30 days');
```

## Limits and known gaps

- Built and tested offline against recorded response formats (`tests/`, `pytest`); the first live run on Windows is the real test. API details that may need adjusting: Europe PMC preprint venue field, WikiCFP RSS description format.
- Position feeds are empty until you add RSS URLs of saved searches to the profile; many job boards only offer e-mail alerts.
- Two method notes have no DOI (PID multimodal interactions, Synergistic Information Score) and are not watched.
- Scoring is keyword based. Embeddings (phase 2 of the plan) come after a few weeks of digests show where the keywords miss.

## Tests

```powershell
.\.venv\Scripts\pip install -r requirements-dev.txt
.\.venv\Scripts\python -m pytest -q
```
