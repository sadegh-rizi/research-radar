# Daily Claude task: summaries and commit

Instructions for the Claude scheduled task that runs each morning **after** the Windows task (`scripts/run-daily.ps1`) has written today's digest. Claude's sandbox cannot reach the scholarly APIs; everything it needs is in `radar.db` and the vault.

Folders: this repository (`repos/research-radar`) and the vault (`repos/knowledge-base`).

## Steps

1. Read the vault's `AGENTS.md`, `CLAUDE.md` and `doc/agent-rules.md` (§7 is the radar's write limits). They win over this file.
2. Check `00 Inbox/Radar/Radar <today>.md` exists. If not, read the newest file in `logs/` and report that the fetch failed; stop.
3. Find notes created today by the radar: `SELECT vault_note, kind, abstract FROM items WHERE status='promoted' AND promoted_on = date('now','localtime')` (sqlite3 on `radar.db`).
4. For each **Source note** among them whose `## Summary` is empty:
   - write a 3–5 sentence summary in your own words from the stored abstract; end the section with `(abstract only, via research-radar)`;
   - fill "Data and methods" only with what the abstract states; link existing `[[Method - …]]` notes by name where the abstract names them;
   - do not paste the abstract, do not change `status: unread`, do not add identifiers.
   - If there is no abstract, leave the summary empty and write `> No abstract in radar.db; summary needs the paper.`
5. For each **Opportunity note**: fill "What it is" in one or two sentences from the stored feed text, with `(source: <url>)`. Dates stay as the feed gave them.
6. Update the counts in the vault's `doc/kb-state.md` (Sources, Opportunities, digests).
7. Write `prompts/radar/<today>.md` in the vault: notes written, what was unverified, model.
8. Git, in the vault:
   - branch `task/radar-<ISO year>-W<ISO week>`: switch to it if it exists, otherwise create it from `main`;
   - stage by name only: today's digest, the notes from step 3, `doc/kb-state.md`, the prompts file;
   - commit `Radar <today>: <n> sources, <m> opportunities` with trailers `Prompt: prompts/radar/<today>.md` and `Model: <model>`;
   - never merge, push, rebase or reset.
9. Report in two or three lines: what is new in the WREN competitor watch, deadlines in the next two weeks, and anything that failed.
