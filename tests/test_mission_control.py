import json
import time
from pathlib import Path
from fastapi.testclient import TestClient
import pytest
import app as backend
import wr_mission as M
import wr_continuity as C
import wr_ops as O
import wr_live_health as H
from wr_store import STORE, _Memory
from test_admin_manage import login

@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    monkeypatch.setattr(STORE, "r", _Memory())
    monkeypatch.setattr(STORE, "kind", "memory")
    monkeypatch.setattr(STORE, "_cache", {})
    for k,v in {"SESSION_SECRET":"test-session-secret-"*3,"ADMIN_EMAILS":"owner@example.com","GOOGLE_CLIENT_ID":"test-client","GOOGLE_CLIENT_SECRET":"private-test-secret","CRON_SECRET":"private-cron-secret"}.items():
        monkeypatch.setenv(k,v)

def test_mission_owner_only_no_mutation():
    client=TestClient(backend.app,base_url="https://testserver")
    endpoint="/api/admin/mission-control"
    assert client.get(endpoint).status_code==401
    for role in ("editor","support"):
        assert login(role+"@example.com",role).get(endpoint).status_code==403
    owner=login()
    r=owner.get(endpoint)
    assert r.status_code==200
    assert "no-store" in r.headers["cache-control"]
    assert r.json()["operations"] is None and r.json()["health"] is None
    assert r.json()["continuity"]["state"]=="not-observed"
    assert owner.post(endpoint,json={}).status_code==405
    assert STORE.get_json(O.KEY) is None and STORE.get_json(C.KEY) is None
    assert owner.get("/admin/mission-control.js").status_code==200

def test_mission_uses_recorded_data_and_omits_raw_fields(monkeypatch):
    now=int(time.time())
    row=C.begin(now-75)
    row["finished_at"]=now-65
    row["stages"]={"seo":"passed","operations":"passed","growth":"partial"}
    C.save(row)
    STORE.set_json(O.KEY,{"checked_at":now-50,"support":{"drafts_prepared":0,"needs_review":2,"raw":"PRIVATE_VISITOR"},"repair":{"open_groups":4,"eligible":0},"developer":{"state":"no-eligible-repair","private":"PRIVATE_TOKEN"},"report":"PRIVATE_REPORT"})
    monkeypatch.setattr(H,"_history",lambda:[{"checked_at":now-90,"rows":[{"ok":True},{"ok":False}]}])
    d=M.snapshot(True,now)
    assert d["continuity"]["state"]=="partial"
    assert d["operations"]["drafts_prepared"]==0 and d["operations"]["needs_review"]==2
    assert d["operations"]["open_groups"]==4 and d["operations"]["eligible"]==0
    assert d["health"]["available"]==1 and d["health"]["checked"]==2
    assert "PRIVATE" not in json.dumps(d) and "private-cron-secret" not in json.dumps(d)
    assert M.snapshot(True,now+37*3600)["operations"]["stale"]
    assert M.snapshot(True,now+37*3600)["health"]["stale"]

def test_missing_and_invalid_counts_stay_unknown():
    now=int(time.time())
    STORE.set_json(O.KEY,{"checked_at":now-5,"support":{"drafts_prepared":True},"repair":{"open_groups":-2},"developer":{"state":["bad"]}})
    d=M.snapshot(True,now)
    assert d["operations"]["drafts_prepared"] is None
    assert d["operations"]["open_groups"] is None
    assert d["operations"]["developer_state"]=="unknown"
    assert d["operations"]["eligible"] is None

def test_schedule_matches_real_deployed_workflow_configuration():
    root=Path(__file__).resolve().parents[1]
    schedules=M.snapshot(True)["schedules"]
    assert schedules["daily_maintenance"]==json.loads((root/"vercel.json").read_text())["crons"][0]["schedule"]
    assert "cron: '"+schedules["public_health"]+"'" in (root/".github/workflows/waverise-checks.yml").read_text()
    assert "cron: '"+schedules["safe_repair"]+"'" in (root/".github/workflows/wavi-safe-repair.yml").read_text()
