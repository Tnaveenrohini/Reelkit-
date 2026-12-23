import pytest
import app as backend
from fastapi.testclient import TestClient
import wr_bot, wr_repair, wr_issue_center as issue
from wr_store import STORE, _Memory
from test_admin_manage import login

@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    monkeypatch.setattr(STORE,"r",_Memory())
    monkeypatch.setattr(STORE,"kind","memory")
    monkeypatch.setattr(STORE,"_cache",{})
    for k,v in {"SESSION_SECRET":"test-only-session-secret-"*3,"ADMIN_EMAILS":"owner@example.com","GOOGLE_CLIENT_ID":"test-client","GOOGLE_CLIENT_SECRET":"test-secret"}.items():
        monkeypatch.setenv(k,v)

def test_review_is_not_fixed_and_recurrence_reopens():
    owner=login()
    wr_bot.note("visitor","/api/info","Instagram didn't share this post with WaveRise",status=422)
    row=owner.get("/api/admin/errors").json()["rows"][0]
    assert row["triage"]["bucket"]=="external"
    args={"action":"reviewed","ids":[row["id"]],"expected_count":row["count"]}
    assert owner.post("/api/admin/errors",json=args,headers={"X-CSRF-Token":"wrong"}).status_code==403
    assert owner.post("/api/admin/errors",json=args).status_code==200
    reviewed=owner.get("/api/admin/errors").json()["rows"][0]
    assert reviewed["reviewed"] and not reviewed["fixed"] and not wr_repair.inspect()["rows"]
    wr_bot.note("visitor","/api/info","Instagram didn't share this post with WaveRise",status=422)
    latest=owner.get("/api/admin/errors").json()["rows"][0]
    assert latest["count"]==2 and not latest["reviewed"] and not latest["fixed"]
    assert owner.post("/api/admin/errors",json=args).status_code==409

def test_owner_history_roles_and_safe_public_links(monkeypatch):
    owner=login()
    support=login("support@example.com","support")
    path="/api/admin/bot/repair/history"
    assert TestClient(backend.app,base_url="https://testserver").get(path).status_code==401
    assert support.get(path).status_code==403
    def get(p):
        if "/jobs?" in p:
            return {"jobs":[{"name":"test-recipe","run_id":123,"status":"completed","conclusion":"success"},{"name":"publish-reviewed-recipe","run_id":123,"status":"completed","conclusion":"skipped"}]}
        return {"workflow_runs":[{"id":123,"path":".github/workflows/wavi-safe-repair.yml","head_branch":"main","created_at":"2026-12-23T00:00:00Z","html_url":"https://evil.example"},{"id":124,"path":".github/workflows/other.yml","head_branch":"main"}]}
    monkeypatch.setattr(issue,"_get",get)
    r=owner.get(path).json()
    assert r["available"] and len(r["runs"])==1
    assert r["runs"][0]["publication"]=="No patch published"
    assert r["runs"][0]["deployment"]=="Check deployment separately"
    assert r["runs"][0]["url"].endswith("/actions/runs/123")
    assert len(r["verified"])==2

def test_review_owner_only_and_reopen():
    owner=login(); support=login("support@example.com","support")
    wr_bot.note("browser","/","Error invoking postMessage: Java object is gone")
    row=owner.get("/api/admin/errors").json()["rows"][0]
    assert row["triage"]["bucket"]=="browser"
    args={"action":"reviewed","ids":[row["id"]],"expected_count":1}
    assert support.post("/api/admin/errors",json=args).status_code==403
    assert owner.post("/api/admin/errors",json=args).status_code==200
    assert owner.post("/api/admin/errors",json={"action":"reopen","ids":[row["id"]]}).status_code==200
    assert not owner.get("/api/admin/errors").json()["rows"][0]["reviewed"]
