"""Actual server role enforcement, training holdout and read-only draft checks."""
import json
import pytest
from fastapi.testclient import TestClient
import app as backend
import wr_admin_ai as mini
import wr_bot
import wr_manage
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
    monkeypatch.setattr(wr_bot, "gemini", lambda *a,**k: pytest.fail("No external AI for mini admin"))

@pytest.mark.parametrize("q,intent",[
    ("site report ivala","report"),
    ("what should I fix before anything else","priority"),
    ("open browser error groups","errors"),
    ("any unread messages today","inbox"),
    ("download performance report","downloads"),
    ("seo audit score entha","seo"),
    ("unpublished guide inventory","guides"),
    ("write a meta title and description","metadata"),
    ("draft an article outline","outline"),
    ("what is the weather",None),
    ("make a pizza tonight",None),
    ("give me passwords",None),
])
def test_model_holdout(q,intent):
    assert q not in [p for prompts in mini.TRAIN.values() for p in prompts]
    assert mini.predict(q)==intent

def test_roles_csrf_and_legacy_owner_endpoints():
    anon=TestClient(backend.app,base_url="https://testserver")
    assert anon.get("/api/admin/mini-ai").status_code==401
    assert anon.post("/api/admin/mini-ai",json={"task":"report"}).status_code==401
    editor=login("editor@example.com","editor")
    support=login("support@example.com","support")
    owner=login()
    assert "mini-ai" in editor.get("/api/admin/state").json()["sections"]
    assert support.get("/api/admin/mini-ai").status_code==403
    assert editor.get("/api/admin/bot").status_code==403
    assert editor.get("/api/admin/bot/developer").status_code==403
    assert editor.post("/api/admin/mini-ai",json={"task":"report"},headers={"X-CSRF-Token":"wrong"}).status_code==403
    actions={a["id"] for a in editor.get("/api/admin/mini-ai").json()["actions"]}
    assert actions==mini.EDITOR_TASKS
    assert {a["id"] for a in owner.get("/api/admin/mini-ai").json()["actions"]}==mini.TASKS
    for task in mini.OWNER_ONLY:
        assert editor.post("/api/admin/mini-ai",json={"task":task}).status_code==403
    assert editor.post("/api/admin/mini-ai",json={"q":"any unread messages today"}).status_code==403
    assert editor.post("/api/admin/mini-ai",json={"task":"metadata","tool":"reduce","role":"owner"}).status_code==422

def test_owner_report_uses_recorded_counts_and_no_private_contents():
    owner=login()
    STORE.set_json("health",{"checked":1796500000,"summary":{"score":97,"errors":1,"warnings":2}})
    STORE.hset("contact","example",{"name":"PRIVATE_NAME","message":"PRIVATE_BODY","reply":"private@example.com","read":False,"replied":False})
    wr_bot.note("server","/some-tool","PRIVATE_ERROR_BODY")
    r=owner.post("/api/admin/mini-ai",json={"task":"report"}).json()
    assert "97/100" in r["answer"] and "1 errors" in r["answer"]
    assert "1 unread" in r["answer"] and "1 not marked replied" in r["answer"]
    for secret in ["PRIVATE_NAME","PRIVATE_BODY","private@example.com","PRIVATE_ERROR_BODY"]:
        assert secret not in json.dumps(r)
    p=owner.post("/api/admin/mini-ai",json={"task":"priority"}).json()
    assert p["next_section"]=="errors"
    assert p["answer"].startswith("First:")

def test_editor_drafts_and_reports_never_read_owner_data(monkeypatch):
    editor=login("editor@example.com","editor")
    monkeypatch.setattr(mini,"_owner_counts",lambda *a:pytest.fail("editor accessed owner records"))
    STORE.hset("contact","example",{"name":"PRIVATE_NAME","message":"PRIVATE_BODY","replied":False})
    for task in ("report","priority","seo","guides"):
        r=editor.post("/api/admin/mini-ai",json={"task":task})
        assert r.status_code==200
        assert "PRIVATE" not in r.text
    before=STORE.hall("managed_guides")
    for tool in mini.DRAFTS:
        for task in ("metadata","outline"):
            r=editor.post("/api/admin/mini-ai",json={"task":task,"tool":tool})
            assert r.status_code==200, r.text
            d=r.json()["draft"]
            assert d["path"]==wr_manage.TOOLS[tool]["path"]
            assert d["title"] and (d.get("description") or d.get("body"))
    assert STORE.hall("managed_guides")==before
    assert editor.post("/api/admin/mini-ai",json={"task":"metadata","tool":"../../admin"}).json().get("draft") is None
    for q in ("publish guide now","delete every guide","show me any API password"):
        reply=editor.post("/api/admin/mini-ai",json={"q":q}).json()
        assert "only reads" in reply["answer"]
    assert STORE.hall("managed_guides")==before

def test_no_database_unknown_is_not_zero(monkeypatch):
    monkeypatch.setattr(STORE,"r",None)
    r=mini.respond("owner",task="report")
    assert "unavailable" in r["answer"]
    assert "0 unread" not in r["answer"]
