import json
import time
import pytest
from fastapi.testclient import TestClient
import app as backend
import wr_bot
import wr_repair as repair
import wr_dev_jobs
from wr_store import STORE, _Memory
from test_admin_manage import login

@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    monkeypatch.setattr(STORE,"r",_Memory())
    monkeypatch.setattr(STORE,"kind","memory")
    monkeypatch.setattr(STORE,"_cache",{})
    monkeypatch.setenv("SESSION_SECRET","test-only-session-secret-"*3)
    monkeypatch.setenv("ADMIN_EMAILS","owner@example.com")
    monkeypatch.setenv("GOOGLE_CLIENT_ID","test-client")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET","test-secret")

def row(msg, where, source="browser", last=1000, **kw):
    return {"id":"id1","msg":msg,"where":where,"source":source,"last":last,"count":1,**kw}

@pytest.mark.parametrize("r,expected",[
    (row("HTTP 503","/admin","server",status=503),"Admin configuration"),
    (row("Uncaught ReferenceError: applyLang is not defined","/instagram-video-downloader"),"Startup regression"),
    (row("Uncaught ReferenceError: M is not defined","/batch-downloads"),"Startup regression"),
    (row("Error invoking postMessage: Java object is gone","/"),"Browser/client integration"),
    (row("Permission denied to access property closest","/guides/firefox"),"Browser/client integration"),
    (row("Paste a public Instagram, Facebook or X link","/api/info","visitor"),"Visitor input or media"),
    (row("Instagram did not share this post","/api/info","visitor"),"External source limitation"),
])
def test_actual_error_types_are_not_automatic_source_changes(r,expected):
    result=repair.plan(r,now=1001)
    assert result["category"]==expected
    assert not result["draftable"]

def test_only_fresh_supported_browser_bugs_can_draft():
    msg="Uncaught TypeError cannot read properties of null"
    assert repair.plan(row(msg,"/reel-safe-zone"),now=1001)["draftable"]
    assert repair.plan(row(msg,"/batch-downloads"),now=1001)["draftable"]
    for r,now in [(row(msg,"/admin"),1001),(row(msg,"/guides/news"),1001),
                  (row(msg,"/reel-safe-zone","visitor"),1001),
                  (row(msg,"/reel-safe-zone",fixed=True),1001),
                  (row(msg,"/reel-safe-zone"),1001+repair.FRESH)]:
        assert not repair.plan(r,now=now)["draftable"]

def test_roles_csrf_and_sanitized_proposal(monkeypatch):
    anon=TestClient(backend.app,base_url="https://testserver")
    assert anon.get("/api/admin/bot/repair").status_code==401
    editor=login("editor@example.com","editor")
    support=login("support@example.com","support")
    for client in (editor,support):
        assert client.get("/api/admin/bot/repair").status_code==403
        assert client.post("/api/admin/bot/repair",json={"error_id":"id1","confirm":True}).status_code==403
    owner=login()
    wr_bot.note("browser","/reel-safe-zone","Uncaught TypeError cannot read properties of null",
                "PRIVATE_TOKEN=never-share private@example.com")
    wr_bot.note("server","/admin","HTTP 503",status=503)
    state=owner.get("/api/admin/bot/repair").json()
    assert state["available"] and state["safe_guard"]=="already-present"
    assert "PRIVATE_TOKEN" not in json.dumps(state) and "private@example.com" not in json.dumps(state)
    eligible=next(r for r in state["rows"] if r["draftable"])
    blocked=next(r for r in state["rows"] if not r["draftable"])
    seen=[]
    monkeypatch.setattr(wr_dev_jobs,"start",lambda brief, token:seen.append(brief.model_dump()) or {"id":123,"state":"queued"})
    assert owner.post("/api/admin/bot/repair",json={"error_id":eligible["id"],"confirm":False}).status_code==400
    assert owner.post("/api/admin/bot/repair",json={"error_id":eligible["id"],"confirm":True},headers={"X-CSRF-Token":"wrong"}).status_code==403
    assert owner.post("/api/admin/bot/repair",json={"error_id":blocked["id"],"confirm":True}).status_code==409
    assert not seen
    assert owner.post("/api/admin/bot/repair",json={"error_id":eligible["id"],"confirm":True}).status_code==202
    assert seen==[{"task":repair.BRIEFS["reel-preview"],"area":"reel-preview"}]
    # Diagnostics and drafting never mark an error fixed.
    assert all(not r["fixed"] for r in wr_bot.errors())
