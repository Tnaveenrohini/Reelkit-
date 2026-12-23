"""Mini Wavi Assistant: roles, read-only drafts, tools analyser and trend parsing (no real network)."""
import json

import httpx
import pytest
from fastapi.testclient import TestClient

import app as backend
import wr_assist as assist
import wr_bot
from wr_store import STORE, _Memory
from test_admin_manage import login


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    monkeypatch.setattr(STORE, "r", _Memory())
    monkeypatch.setattr(STORE, "kind", "memory")
    monkeypatch.setattr(STORE, "_cache", {})
    monkeypatch.setenv("SESSION_SECRET", "test-only-session-secret-" * 3)
    monkeypatch.setenv("ADMIN_EMAILS", "owner@example.com")
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-client")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "test-secret")
    monkeypatch.setattr(wr_bot, "gemini", lambda *a, **k: pytest.fail("No external AI for Mini Wavi Assistant"))
    monkeypatch.setattr(assist, "_client", lambda: pytest.fail("real network fetch in test"))


RSS = """<?xml version="1.0"?><rss xmlns:ht="https://trends.google.com/trending/rss"><channel>
<item><title>ai photo editor</title><link>https://trends.google.com/x</link><ht:approx_traffic>20,000+</ht:approx_traffic></item>
<item><title>cricket score</title><link>https://trends.google.com/y</link></item>
<item><title>upsc admit card</title><link>javascript:alert(1)</link></item>
</channel></rss>"""
ATOM = """<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Free PDF compressor that runs offline</title><link href="https://ph.example/p"/></entry>
<entry><title>A newsletter about cooking</title><link href="https://ph.example/c"/></entry></feed>"""
HN = json.dumps({"hits": [{"title": "Show HN: Open-source video subtitle generator", "url": "https://hn.example/v", "points": 220, "objectID": "1"}]})
REDDIT = json.dumps({"data": {"children": [{"data": {"title": "A site that removes image backgrounds", "url": "https://r.example/b", "score": 900}},
                                           {"data": {"title": "nsfw image tool", "url": "https://r.example/n", "score": 5, "over_18": True}}]}})


def test_parse_and_classify_keeps_tool_trends_only():
    rss = assist.parse("rss", RSS)
    assert ("ai photo editor", "https://trends.google.com/x", 20000) in rss
    assert any(t == "upsc admit card" and link == "" for t, link, _ in rss)  # unsafe link dropped
    src = assist.SOURCES[0]
    kept = [assist.classify(src, *i) for i in rss]
    titles = [k["title"] for k in kept if k]
    assert "ai photo editor" in titles and "cricket score" not in titles
    photo = next(k for k in kept if k and k["title"] == "ai photo editor")
    assert photo["existing"] and photo["existing"][0]["path"].startswith("/")
    assert assist.parse("atom", ATOM)[0][1] == "https://ph.example/p"
    assert assist.parse("hn", HN)[0][0] == "Open-source video subtitle generator"
    assert [t for t, _, _ in assist.parse("reddit", REDDIT)] == ["A site that removes image backgrounds"]
    with pytest.raises(ValueError):
        assist.parse("rss", '<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "b">]><rss/>')


def test_real_fetch_with_mock_transport(monkeypatch):
    real = assist
    bodies = {"trends.google.com": (200, RSS), "www.producthunt.com": (200, ATOM), "hn.algolia.com": (200, HN), "www.reddit.com": (403, "blocked")}
    methods = []

    def handler(request):
        methods.append(request.method)
        code, body = bodies[request.url.host]
        return httpx.Response(code, text=body)
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        result = real.fetch_trends(client, now=1_800_000_000)
    assert set(methods) == {"GET"}
    by = {s["source"]: s for s in result["sources"]}
    assert by["Reddit r/InternetIsBeautiful"]["ok"] is False and by["Hacker News (Show HN)"]["ok"] is True
    titles = [i["title"] for i in result["items"]]
    assert "Open-source video subtitle generator" in titles and "Free PDF compressor that runs offline" in titles
    assert "cricket score" not in titles and "A newsletter about cooking" not in titles
    monkeypatch.setattr(real, "fetch_trends", lambda client=None, now=None: pytest.fail("fresh cache must not refetch"))
    STORE.set_json(real.TRENDS_KEY, {**result, "checked": int(__import__("time").time())})
    assert real.daily() is None  # outside production the cron makes no outside requests
    monkeypatch.setenv("VERCEL_ENV", "production")
    assert real.daily()["items"] == result["items"]


def test_roles_and_csrf():
    anon = TestClient(backend.app, base_url="https://testserver")
    assert anon.get("/api/admin/assist").status_code == 401
    owner, editor, support = login(), login("editor@example.com", "editor"), login("support@example.com", "support")
    assert "assist" in editor.get("/api/admin/state").json()["sections"]
    assert support.get("/api/admin/assist").status_code == 403
    st = editor.get("/api/admin/assist").json()
    assert st["can"] == {"watch": False, "analyser": False, "writer": True, "trends": True} and "watch" not in st
    assert editor.get("/api/admin/assist/tools").status_code == 403
    assert owner.get("/api/admin/assist").json()["can"]["analyser"] is True
    assert editor.post("/api/admin/assist/write", json={"tool": "reduce", "kind": "faq"}, headers={"X-CSRF-Token": "wrong"}).status_code == 403
    assert editor.post("/api/admin/assist/write", json={"tool": "reduce", "kind": "faq", "publish": True}).status_code == 422
    assert owner.get("/api/admin/assist/trends").json() == {"last": None}


def test_writer_is_draft_only_and_grounded():
    owner = login()
    for kind in assist.KINDS:
        for lang in assist.LANGS:
            r = owner.post("/api/admin/assist/write", json={"tool": "reduce", "kind": kind, "lang": lang, "variant": 2}).json()
            assert r["ok"] and "/photo-mb-to-kb" in r["draft"]["path"]
            assert "Nothing was saved" in r["answer"]
    assert "waverise.in/photo-mb-to-kb" in owner.post("/api/admin/assist/write", json={"tool": "reduce", "kind": "instagram"}).json()["draft"]["body"]
    assert len(owner.post("/api/admin/assist/write", json={"tool": "reduce", "kind": "notice"}).json()["draft"]["body"]) <= 160
    assert owner.post("/api/admin/assist/write", json={"tool": "nope", "kind": "faq"}).status_code == 422
    no_faq = owner.post("/api/admin/assist/write", json={"tool": "chat", "kind": "faq"}).json()
    assert no_faq["ok"] is False
    # Drafts are never saved into guides, meta tags, announcements or the audit log.
    assert STORE.hall("managed_guides") == {} and STORE.hall("meta") == {}
    assert "announcement" not in STORE.hall("management")


def test_analyser_and_watch_use_counts_without_private_text():
    owner = login()
    wr_bot.note("server", "/photo-mb-to-kb", "PRIVATE_ERROR_BODY", "secret detail")
    wr_bot.note("browser", "/photo-mb-to-kb", "another error")
    STORE.set_json("health", {"checked": 1796500000, "summary": {"score": 90, "errors": 1, "warnings": 1},
                              "pages": [{"url": "https://www.waverise.in/photo-mb-to-kb", "issues": [{"level": "error", "text": "Missing title"}]}]})
    data = owner.get("/api/admin/assist/tools").json()
    row = next(r for r in data["rows"] if r["id"] == "reduce")
    assert row["errors"] == 2 and row["seo_errors"] == 1 and row["score"] < 80
    assert data["rows"][0]["score"] <= data["rows"][-1]["score"]
    watch = owner.get("/api/admin/assist").json()["watch"]
    assert watch["open_24h"] == 2 and watch["by_source"] == {"server": 1, "browser": 1}
    dump = json.dumps(data) + json.dumps(watch)
    assert "PRIVATE_ERROR_BODY" not in dump and "secret detail" not in dump
