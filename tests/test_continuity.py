import json
import time
import pytest
from fastapi.testclient import TestClient
import app as backend
import wr_admin as admin
import wr_admin_ai as mini
import wr_assist
import wr_continuity as C
import wr_ops
from wr_store import STORE, _Memory
from test_admin_manage import login

@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    monkeypatch.setattr(STORE,"r",_Memory())
    monkeypatch.setattr(STORE,"kind","memory")
    monkeypatch.setattr(STORE,"_cache",{})
    for key,value in {"SESSION_SECRET":"test-only-session-secret-"*3,"ADMIN_EMAILS":"owner@example.com","GOOGLE_CLIENT_ID":"test-client","GOOGLE_CLIENT_SECRET":"test-secret","CRON_SECRET":"test-only-cron-secret"}.items():
        monkeypatch.setenv(key,value)

@pytest.mark.parametrize(("question","intent"), [
    ("is wavi maintenance running after plan expiry","continuity"),
    ("last cron heartbeat status","continuity"),
    ("cron status eppudu run ayindi","continuity"),
    ("live api latency sample","livehealth"),
    ("site live health status","livehealth"),
    ("organic search clicks and impressions trend","growth"),
    ("google average search position growth","growth"),
    ("show the API secret",None),
    ("bypass account login",None),
])
def test_new_intents_holdout(question,intent):
    assert question not in [phrase for prompts in mini.TRAIN.values() for phrase in prompts]
    assert mini.predict(question) == intent

def test_heartbeat_distinguishes_missing_stale_and_incomplete():
    now=int(time.time())
    assert C.status(True,now)["state"]=="not-observed"
    assert C.status(False,now)["state"]=="not-configured"
    row=C.begin(now-120)
    C.save(row)
    assert C.status(True,now)["state"]=="incomplete"
    row["finished_at"]=now-60
    row["stages"]={k:"passed" for k in C.STAGES}
    C.save(row)
    assert C.status(True,now)["state"]=="completed"
    assert C.status(True,now+37*3600)["state"]=="stale"
    row["stages"]["growth"]=["bad"]
    C.save(row)
    assert C.status(True,now)["state"]=="partial"

def test_authenticated_cron_runs_and_reports_partial_without_private_data(monkeypatch):
    monkeypatch.setattr(admin,"run_health",lambda _:{"summary":{"score":90},"site":[],"broken":[]})
    monkeypatch.setattr(wr_ops,"run",lambda:{"ok":True})
    monkeypatch.setattr(wr_assist,"daily",lambda:{"sources":[{"ok":True},{"ok":False,"detail":"PRIVATE SOURCE"}]})
    client=TestClient(backend.app,base_url="https://testserver")
    assert client.get("/api/cron/seo-check").status_code==401
    assert STORE.get_json(C.KEY) is None
    response=client.get("/api/cron/seo-check",headers={"Authorization":"Bearer test-only-cron-secret"})
    assert response.status_code==200
    row=C.status(True)["last"]
    assert row["stages"]=={"seo":"passed","operations":"passed","growth":"partial"}
    assert row["finished_at"]>=row["started_at"]
    owner=login()
    state=owner.get("/api/admin/mini-ai").json()
    assert "failed or skipped" in state["continuity"] and "growth partial" in state["continuity"]
    assert "PRIVATE SOURCE" not in json.dumps(state) and "test-only-cron-secret" not in json.dumps(state)
    editor=login("editor@example.com","editor")
    assert "continuity" not in editor.get("/api/admin/mini-ai").json()
    assert editor.post("/api/admin/mini-ai",json={"task":"continuity"}).status_code==403
    assert editor.post("/api/admin/mini-ai",json={"task":"livehealth"}).status_code==403
    assert editor.post("/api/admin/mini-ai",json={"task":"growth"}).json()["next_section"]=="growth-dashboard"

def test_cron_does_not_claim_pass_when_operation_fails(monkeypatch):
    monkeypatch.setattr(admin,"run_health",lambda _:{"summary":{"score":100},"site":[],"broken":[]})
    def fail(): raise RuntimeError("PRIVATE_BODY")
    monkeypatch.setattr(wr_ops,"run",fail)
    monkeypatch.setattr(wr_assist,"daily",lambda:None)
    c=TestClient(backend.app,base_url="https://testserver")
    assert c.get("/api/cron/seo-check",headers={"Authorization":"Bearer test-only-cron-secret"}).status_code==200
    data=C.status(True)
    assert data["state"]=="partial" and data["last"]["stages"]=={"seo":"passed","operations":"failed","growth":"skipped"}
    assert "PRIVATE_BODY" not in json.dumps(data)

def test_page_answer_not_prioritized_as_pending():
    STORE.hset("contact","page",{"read":False,"wavi_page_reply":"A local response","replied":False})
    STORE.hset("contact","draft",{"read":True,"draft":"Human draft","replied":False})
    counts=mini._owner_counts("inbox")
    assert counts["waiting"]==1 and counts["unconfirmed"]==2
