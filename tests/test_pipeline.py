import json
from radar import db, digest, fetch, promote, vault
from radar.config import load_methods, load_profile


def test_profile_and_methods(env):
    prof = load_profile(env.vault)
    assert len(prof["topics"]) == 7 and prof["limits"]["promote_per_week"] == 20
    ms = {m.note: m for m in load_methods(env.vault, prof)}
    assert set(ms) == {"Method - STmut", "Method - MOFA"}          # no-DOI method skipped
    assert ms["Method - STmut"].priority and not ms["Method - MOFA"].priority


def test_fetch_score_check(env):
    r = fetch.run(env, all_methods=True)
    assert not r["errors"], r["errors"]
    con = db.connect(env.db)
    rows = {x["title"]: x for x in con.execute("SELECT * FROM items")}
    comp = rows["Spatial genotyping of germline variants across Visium sections"]
    assert comp["status"] == "new" and comp["score"] >= 6 and comp["doi_check"] == "ok"
    assert "cites [[Method - STmut]]" in comp["reasons"]
    assert rows["An older citing paper"]["status"] == "baseline"          # old citation hidden
    assert rows["Spatial proteomics of melanoma metastases"]["doi_check"] == "not-found"
    assert rows["Spatial proteomics of melanoma metastases"]["preprint"] == 1
    cfp = rows["BIOSPATIAL 2027 : Workshop on Spatial Omics and Single-Cell Bioinformatics"]
    assert cfp["deadline"] == "2027-01-15" and cfp["event_date"] == "2027-03-10" and cfp["location"].startswith("Berlin")
    assert rows["OLDCONF 2026 : Old conference on bioinformatics"]["status"] == "expired"


def test_rerun_dedupes(env):
    fetch.run(env, all_methods=True)
    n1 = db.connect(env.db).execute("SELECT COUNT(*) FROM items").fetchone()[0]
    fetch.run(env, all_methods=True)
    n2 = db.connect(env.db).execute("SELECT COUNT(*) FROM items").fetchone()[0]
    assert n1 == n2


def test_digest_ticks_promote(env):
    fetch.run(env, all_methods=True)
    path = digest.run(env)
    text = open(path, encoding="utf-8").read()
    assert "## WREN competitor watch" in text and "Spatial genotyping" in text.split("## Papers")[0]
    assert "BIOSPATIAL 2027" in text and "OLDCONF" not in text
    assert "A cookbook" not in text                                      # below min score
    # rerun the digest the same day: same items, file regenerated
    assert open(digest.run(env), encoding="utf-8").read().count("`r:") == text.count("`r:")
    # user ticks the competitor paper, the CFP, and dismisses the melanoma preprint
    con = db.connect(env.db)
    ids = {x["title"][:20]: x["id"] for x in con.execute("SELECT id, title FROM items")}
    lines = text.splitlines()
    out, current = [], None
    for ln in lines:
        m = vault.ITEM_LINE.match(ln)
        if m:
            current = int(m.group(2))
            if current in (ids["Spatial genotyping o"], ids["BIOSPATIAL 2027 : Wo"]):
                ln = ln.replace("- [ ]", "- [x]", 1)
        if ln.strip() == "- [ ] dismiss" and current == ids["Spatial proteomics o"]:
            ln = ln.replace("[ ]", "[x]")
        out.append(ln)
    open(path, "w", encoding="utf-8").write("\n".join(out))
    ticks = vault.read_ticks(env.vault)
    assert ticks == {ids["Spatial genotyping o"]: "promote", ids["BIOSPATIAL 2027 : Wo"]: "promote",
                     ids["Spatial proteomics o"]: "dismiss"}
    res = promote.run(env)
    assert len(res["created"]) == 2 and res["dismissed"] == 1
    src = env.vault / "10 Sources" / "Source - Lopez 2026 - Spatial genotyping of germline variants across Visium sections.md"
    s = src.read_text(encoding="utf-8")
    assert "status: unread" in s and "id_verified: Crossref," in s and "[[Method - STmut]]" in s
    assert "[[Project - WREN]]" in s and "We genotype" not in s           # abstract not pasted
    opp = list((env.vault / "80 Opportunities").glob("CFP - *.md"))
    assert len(opp) == 1 and "deadline: '2027-01-15'" in opp[0].read_text(encoding="utf-8")
    assert vault.open_opportunities(env.vault, 400)[0]["date"] == "2027-01-15"
    # promoting again does nothing; regenerated digest shows the link
    assert promote.run(env)["created"] == []
    assert "→ [[Source - Lopez 2026" in open(digest.run(env), encoding="utf-8").read()


def test_weekly_cap(env):
    fetch.run(env, all_methods=True)
    con = db.connect(env.db)
    pid = con.execute("SELECT id FROM items WHERE title LIKE 'Spatial genotyping%'").fetchone()[0]
    for i in range(20):   # 20 already promoted this week
        con.execute("INSERT INTO items (key, kind, title, status, promoted_on, found_at) VALUES (?,?,?,?,?,?)",
                    (f"x{i}", "paper", f"p{i}", "promoted", db.today(), db.now()))
    con.commit()
    digest.run(env)
    p = vault.digest_path(env.vault, db.today())
    p.write_text(p.read_text(encoding="utf-8").replace(f"- [ ] **Spatial genotyping", "- [x] **Spatial genotyping"), encoding="utf-8")
    res = promote.run(env)
    assert res["queued"] == [pid] and res["created"] == []


def test_names():
    assert vault.surname("Muller AB, Rossi C") == "Muller"
    assert vault.surname("Ana Lopez, Wei Zhang") == "Lopez"
    assert vault.surname("van der Berg AB") == "van der Berg"
    assert vault.short_title('STmut: a framework [for] "visualizing" somatic/alterations') == "STmut a framework for visualizing somaticalterations"
