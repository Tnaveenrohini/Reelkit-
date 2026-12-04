"""The assistant: error notebook, owner chat, reply drafts and visitor chat (Gemini is faked)."""
import json

import httpx
import pytest
from fastapi.testclient import TestClient

import app as backend
import wr_admin as A
import wr_bot as B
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
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)


class FakeGemini:
    def __init__(self, answers):
        self.answers, self.calls = list(answers), []

    def __call__(self, url, headers=None, json=None, timeout=None):
        self.calls.append({"url": url, "body": json})
        code, text = self.answers.pop(0) if self.answers else (200, "ok")
        req = httpx.Request("POST", url)
        if code != 200:
            return httpx.Response(code, text=text, request=req)
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": text}]}}]}, request=req)


def test_notebook_groups_the_same_problem():
    B.note("server", "/api/info", "Boom 123 at https://x.com/a")
    B.note("server", "/api/info", "Boom 456 at https://x.com/b")
    B.note("browser", "/", "TypeError: x is undefined")
    rows = B.errors()
    assert len(rows) == 2
    boom = next(r for r in rows if r["source"] == "server")
    assert boom["count"] == 2
    assert B.day_counts(1)[0]["server"] == 2


def test_browser_errors_are_noted_but_noise_is_ignored():
    c = TestClient(backend.app, base_url="https://testserver")
    h = {"Origin": "https://testserver"}
    assert c.post("/api/err", json={"msg": "TypeError: a.b is null", "src": "/x.js:1:2", "page": "https://testserver/photo-mb-to-kb"}, headers=h).status_code == 200
    c.post("/api/err", json={"msg": "ResizeObserver loop limit exceeded"}, headers=h)
    c.post("/api/err", json={"msg": "from another site"}, headers={"Origin": "https://evil.example"})
    rows = B.errors()
    assert [r["msg"] for r in rows] == ["TypeError: a.b is null"]
    assert rows[0]["where"] == "/photo-mb-to-kb"


def test_server_crash_and_failed_download_are_noted(monkeypatch):
    def crash(*a, **k):
        raise RuntimeError("disk full")
    monkeypatch.setattr(backend, "help_status", crash)
    c = TestClient(backend.app, base_url="https://testserver", raise_server_exceptions=False)
    # a failing download with the reason visitors saw
    c.post("/api/info", json={"url": "not a link"})
    rows = B.errors()
    assert any(r["source"] == "visitor" and r["where"].startswith("/api/info") for r in rows), rows


def test_owner_assistant_and_admin_pages(monkeypatch):
    owner = login()
    assert owner.get("/api/admin/bot").json()["engine"] == "own"
    B.note("browser", "/photo-mb-to-kb", "TypeError: x is null")
    own = owner.post("/api/admin/bot", json={"q": "eeroju site ela undi?"})
    assert own.status_code == 200 and "real bug" in own.json()["answer"] and "/photo-mb-to-kb" in own.json()["answer"]
    owner.post("/api/admin/errors", json={"action": "clear"})
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    B.note("server", "/api/download", "KeyError: 'url'")
    fake = FakeGemini([(404, "gone"), (200, "Site bagundi, oka bug undi.")])
    monkeypatch.setattr(B.httpx, "post", fake)
    r = owner.post("/api/admin/bot", json={"q": "ela undi?", "hist": [{"me": 1, "t": "hello"}, {"t": "hi"}]})
    assert r.status_code == 200 and r.json()["answer"] == "Site bagundi, oka bug undi."
    system = fake.calls[-1]["body"]["systemInstruction"]["parts"][0]["text"]
    assert "KeyError" in system and "SITE DATA" in system
    assert "x-goog-api-key" not in json.dumps(fake.calls[-1]["body"])
    # error log actions
    rid = B.errors()[0]["id"]
    assert owner.post("/api/admin/errors", json={"action": "fixed", "ids": [rid]}).status_code == 200
    assert owner.get("/api/admin/errors").json()["rows"][0]["fixed"]
    B.note("server", "/api/download", "KeyError: 'url'")               # it happened again
    assert not owner.get("/api/admin/errors").json()["rows"][0]["fixed"]
    assert owner.post("/api/admin/errors", json={"action": "clear"}).status_code == 200
    assert B.errors() == []


def test_reply_draft_for_contact_message(monkeypatch):
    c = TestClient(backend.app, base_url="https://testserver")
    assert c.post("/api/contact", json={"message": "Photo resize not working on my phone", "reply": "9876543210", "topic": "Bug report"},
                  headers={"Origin": "https://testserver"}).status_code == 200
    owner = login()
    mid = owner.get("/api/admin/messages").json()["rows"][0]["id"]
    own = owner.post(f"/api/admin/messages/{mid}/draft", json={}).json()["draft"]
    assert own.startswith("Hi there,") and "Naveen, WaveRise" in own and "photo-mb-to-kb" in own
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setattr(B.httpx, "post", FakeGemini([(200, "Hi! Thanks for telling us. — Naveen, WaveRise")]))
    r = owner.post(f"/api/admin/messages/{mid}/draft", json={})
    assert r.status_code == 200 and "Naveen" in r.json()["draft"]
    assert owner.post(f"/api/admin/messages/{mid}/reply", json={"draft": "edited", "sent": True}).status_code == 200
    row = owner.get("/api/admin/messages").json()["rows"][0]
    assert row["draft"] == "edited" and row["replied"] and row["read"]


def test_visitor_chat_stays_local_without_consent(monkeypatch):
    c = TestClient(backend.app, base_url="https://testserver")
    monkeypatch.setenv("GEMINI_API_KEY", "admin-only")
    fake = FakeGemini([])
    monkeypatch.setattr(B.httpx, "post", fake)
    own = c.post("/api/help", json={"q": "photo size ela taggali", "lang": "en"}).json()
    assert "/photo-mb-to-kb" in own["answer"] and "andi" in own["answer"] and own["go"] == ["reduce"]
    assert c.get("/api/help").json() == {"ai": True, "cloud": False}
    assert not fake.calls


def test_optional_wavi_ai_only_after_consent_and_uses_separate_history(monkeypatch):
    import wr_wavi

    c = TestClient(backend.app)
    for name, value in {"WAVI_AI_ENABLED": "1", "WAVI_OPENAI_API_KEY": "test-key",
                        "WAVI_OPENAI_MODEL": "test-model", "WAVI_AI_DAILY_LIMIT": "1"}.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(STORE, "kind", "upstash")  # exercise real reservation logic with in-memory Redis stand-in
    calls = []
    def fake(url, **kwargs):
        calls.append((url, kwargs))
        payload = {"status": "completed", "output": [{"type": "message", "content": [
            {"type": "output_text", "text": "Sare! [Contact](/contact) [Not allowed](/admin)"}]}]}
        return httpx.Response(200, json=payload, request=httpx.Request("POST", url))
    monkeypatch.setattr(wr_wavi.httpx, "post", fake)
    assert c.get("/api/help").json()["cloud"] is True
    assert c.post("/api/help", json={"q": "Tell me a secret"}).json()["answer"].endswith("hearts!")
    assert c.post("/api/help", json={"q": "Tell me a secret", "ai_consent": "true"}).status_code == 422
    assert not calls
    q = {"q": "Any tips?", "ai_consent": True, "hist": [{"t": "Do not send this"}],
         "ai_history": [{"t":"Tell me about tea", "me":1},{"t":"Which kind?"}]}
    reply = c.post("/api/help", json=q).json()
    assert reply["cloud"] and reply["answer"] == "Sare! [Contact](/contact) Not allowed"
    url, sent = calls[0]
    assert url == "https://api.openai.com/v1/responses"
    assert sent["headers"] == {"Authorization":"Bearer test-key"} and not sent["follow_redirects"]
    assert sent["json"]["store"] is False and "Do not send this" not in str(sent)
    assert sent["json"]["input"] == [{"role":"user","content":"Tell me about tea"},
                                      {"role":"assistant","content":"Which kind?"},
                                      {"role":"user","content":"Any tips?"}]
    assert "cloud" not in c.post("/api/help", json=q).json()  # strict daily budget
    assert len(calls) == 1


def test_optional_wavi_falls_back_without_shared_limits_or_provider(monkeypatch):
    import wr_wavi
    from wr_store import StoreError

    monkeypatch.setenv("WAVI_AI_ENABLED", "1")
    monkeypatch.setenv("WAVI_OPENAI_API_KEY", "test")
    monkeypatch.setenv("WAVI_OPENAI_MODEL", "test-model")
    monkeypatch.setenv("WAVI_AI_DAILY_LIMIT", "100")
    c = TestClient(backend.app)
    body = {"q": "Oka secret cheppu", "ai_consent": True}
    assert c.get("/api/help").json()["cloud"] is False
    assert "moodu gundelu" in c.post("/api/help", json=body).json()["answer"]
    monkeypatch.setattr(STORE, "kind", "upstash")
    def fail_network(*args, **kwargs):
        raise httpx.ReadTimeout("test")
    monkeypatch.setattr(wr_wavi.httpx, "post", fail_network)
    assert "moodu gundelu" in c.post("/api/help", json=body).json()["answer"]
    def fail_db(*args):
        raise StoreError("test")
    monkeypatch.setattr(STORE, "cmd", fail_db)
    monkeypatch.setattr(wr_wavi.httpx, "post", lambda *a, **k: pytest.fail("must not call OpenAI"))
    assert "moodu gundelu" in c.post("/api/help", json=body).json()["answer"]


def test_support_role_sees_errors_but_not_owner_assistant():
    support = login("support@example.com", "support")
    assert support.get("/api/admin/errors").status_code == 200
    assert support.get("/api/admin/bot").status_code == 403


def test_wavi_follows_tanglish_small_talk_without_an_api_key():
    c = TestClient(backend.app, base_url="https://testserver")
    hist = []
    for q, phrase in [
        ("Thinnava?", "emaina tinnaava"),
        ("Chesa", "Em tinnaavu"),
        ("Idli", "chutney"),
        ("Rendu", "idli tiffin complete"),
    ]:
        response = c.post("/api/help", json={"q": q, "hist": hist})
        assert response.status_code == 200
        result = response.json()
        assert phrase in result["answer"] and result["go"] == []
        hist += [{"me": 1, "t": q}, {"t": result["answer"]}]


def test_wavi_identity_and_telugu_assistant_small_talk_are_local(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "optional-configured-key")
    fake = FakeGemini([])
    monkeypatch.setattr(B.httpx, "post", fake)
    c = TestClient(backend.app, base_url="https://testserver")
    identity = c.post("/api/help", json={"q": "నువ్వు మనిషివా?"}).json()
    assert "చాట్ అసిస్టెంట్" in identity["answer"]
    own = login()
    answer = own.post("/api/admin/bot", json={"q": "అలసిపోయాను"}).json()["answer"]
    assert "చెప్పాలనిపిస్తే వింటా" in answer
    assert not fake.calls


def test_casual_reply_does_not_take_over_wave_rise_requests():
    c = TestClient(backend.app, base_url="https://testserver")
    lunch = c.post("/api/help", json={"q": "తిన్నావా?"}).json()["answer"]
    technical = c.post("/api/help", json={"q": "photo size ela taggali",
                                           "hist": [{"t": lunch}]}).json()
    assert "/photo-mb-to-kb" in technical["answer"] and technical["go"] == ["reduce"]
    isolated = c.post("/api/help", json={"q": "Chesa"}).json()
    assert "Em tinnaavu" not in isolated["answer"]


def test_owner_can_publish_only_an_active_notice_theme():
    owner = login()
    c = TestClient(backend.app, base_url="https://testserver")
    path = "/api/admin/bot"
    command = {"q": "publish banner theme blue"}
    assert c.post(path, json=command).status_code == 401
    assert owner.post(path, json=command).status_code == 409
    notice = {"enabled": True, "text": "Keep the warning", "pause_downloads": False, "start": 0, "end": 0}
    assert owner.post("/api/admin/manage/config/announcement", json=notice).status_code == 200
    response = owner.post(path, json=command)
    assert "Published the blue banner theme" in response.json()["answer"]
    assert 'background-color:#eaf3ff;color:#102a56' in c.get("/").text
    assert c.get("/api/site-config").json()["announcement"] == notice
    assert login("support@example.com", "support").post(path, json={"q": "publish banner theme rose"}).status_code == 403
    assert owner.post(path, json={"q": "publish banner theme amber"}).status_code == 200
    assert c.get("/api/site-config").json()["notice_theme"] == "amber"
