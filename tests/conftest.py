import json, shutil, sys
from datetime import date, timedelta
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
FIX = Path(__file__).parent / "fixtures"
TODAY = date.today()
D = lambda n: (TODAY - timedelta(days=n)).isoformat()


class FakeResp:
    def __init__(self, data=None, content=b"", status=200):
        self._d, self.content, self.status_code = data, content, status
        self.text = content.decode() if content else json.dumps(data)
    def json(self):
        return self._d


def fake_get(url, params=None, headers=None, ok404=False, **kw):
    if "europepmc" in url:
        q = params["query"]
        if "melanoma" in q:
            return FakeResp(json.loads((FIX / "epmc.json").read_text()))
        return FakeResp({"hitCount": 0, "resultList": {"result": []}})
    if "semanticscholar" in url and "/citations" in url:
        if "s13059-023-03121-6" in url:   # STmut
            data = json.loads((FIX / "s2_citations.json").read_text())
            for i, d in enumerate(data["data"]):
                d["citingPaper"]["publicationDate"] = D(3) if i == 0 else D(400)
            return FakeResp(data)
        return None if ok404 else FakeResp({"data": []})
    if "crossref" in url:
        doi = url.split("/works/")[1]
        if doi == "10.1101/2026.11.20.000001":
            return FakeResp({"message": {"title": ["Spatial genotyping of germline variants across Visium sections"]}})
        if doi == "10.1000/notreal":
            return None
        return FakeResp({"message": {"title": ["Something entirely different"]}})
    if "wikicfp" in url:
        return FakeResp(content=(FIX / "wikicfp.xml").read_bytes())
    raise AssertionError("unexpected url " + url)


@pytest.fixture
def env(tmp_path, monkeypatch):
    vault = tmp_path / "vault"
    shutil.copytree(FIX / "vault", vault)
    (tmp_path / "radar.yaml").write_text(f"vault: '{vault}'\ndb: radar.db\ncontact_email: test@example.org\n")
    from radar import http
    monkeypatch.setattr(http, "get", fake_get)
    import radar.crossref, radar.sources.europepmc as e, radar.sources.semanticscholar as s, radar.sources.feeds as f
    for m in (radar.crossref, e, s, f):
        monkeypatch.setattr(m.http, "get", fake_get)
    monkeypatch.setattr("time.sleep", lambda *_: None)
    from radar.config import load_settings
    return load_settings(tmp_path / "radar.yaml")
