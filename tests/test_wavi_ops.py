import json
import time
import pytest
from fastapi.testclient import TestClient
import app as backend
import wr_admin as admin
import wr_ops as ops
import wr_dev_jobs
import wr_repair
from wr_store import STORE,_Memory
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
    monkeypatch.setattr(wr_dev_jobs,"_config",lambda:"")

def submit(query, topic="General question", reply=""):
    c=TestClient(backend.app,base_url="https://testserver")
    return c.post("/api/contact",json={"message":query,"topic":topic,"reply":reply,"lang":"en"},
        headers={"Origin":"https://testserver"})

def test_contact_page_gets_actual_local_answer_and_human_reply_unchanged():
    r=submit("exam application image below 100 KB")
    assert r.status_code==200
    assert "https://www.waverise.in/photo-mb-to-kb" in r.json()["wavi_reply"]
    row=next(iter(STORE.hall("contact").values()))
    assert row["wavi_page_reply"]==r.json()["wavi_reply"]
    assert not row.get("read") and not row.get("replied") and not row.get("draft")
    for q,topic in [
        ("photo size not working on my phone","Bug report"),
        ("please tell me admin password for photo size","General question"),
        ("this is a copyright issue with audio","Copyright / DMCA"),
        ("today weather new forecast please","General question")]:
        assert "wavi_reply" not in submit(q,topic).json()

def old(mid,msg,**kw):
    return {"id":mid,"topic":"General question","message":msg,"t":int(time.time())-10,
            "reply":"contact@example.com","lang":"en","read":False,**kw}

def test_ops_drafts_only_eligible_unanswered_contacts(monkeypatch):
    rows={
      "1-a1":old("1-a1","exam application image below 100 KB"),
      "2-a2":old("2-a2","video to mp3 converter",draft="Human original"),
      "3-a3":old("3-a3","video to mp3 converter",replied=True),
      "4-a4":old("4-a4","video to mp3 converter",wavi_page_reply="Already returned on page"),
      "5-a5":old("5-a5","help with my password photo resizer"),
      "6-a6":old("6-a6","video to mp3 converter",reply=""),
    }
    for mid,row in rows.items(): STORE.hset("contact",mid,row)
    result=ops.run()
    assert result["support"]["drafts_prepared"]==1
    assert "contact@example.com" not in json.dumps(result)
    out=STORE.hall("contact")
    assert out["1-a1"]["draft"].endswith("Wavi · WaveRise Support")
    for k in ("2-a2","3-a3","4-a4","5-a5","6-a6"):assert out[k]==rows[k]
    assert not out["1-a1"].get("replied") and not out["1-a1"].get("read")
    assert ops.run()["support"]["drafts_prepared"]==0
    assert STORE.get_json(ops.KEY)["version"]==ops.VERSION

def test_draft_cas_respects_concurrent_human_edit(monkeypatch):
    row=old("1-a1","exam application image below 100 KB")
    STORE.hset("contact","1-a1",row)
    original=STORE.compare_write
    def race(checks,writes):
        STORE.hset("contact","1-a1",{**row,"draft":"Human edited"})
        return original(checks,writes)
    monkeypatch.setattr(STORE,"compare_write",race)
    result=ops.prepare_old_drafts(int(time.time()))
    assert result["drafts_prepared"]==0 and result["concurrent_changes_skipped"]==1
    assert STORE.hall("contact")["1-a1"]["draft"]=="Human edited"

def test_developer_auto_dispatch_only_one_sanitized_eligible_candidate(monkeypatch):
    seen=[]
    monkeypatch.setattr(wr_dev_jobs,"_config",lambda:"fake-test-only")
    monkeypatch.setattr(wr_dev_jobs,"start",lambda brief,token:seen.append(brief.model_dump()) or {"id":100,"state":"queued"})
    now=int(time.time())
    assert ops._developer_once([{"draftable":False,"area":"creator-tools","count":20,"last":now}],now)["state"]=="no-eligible-repair"
    rows=[{"draftable":True,"area":"reel-preview","count":2,"last":now,"raw":"ignored private body"},
          {"draftable":True,"area":"creator-tools","count":1,"last":now}]
    first=ops._developer_once(rows,now)
    assert first=={"state":"queued","area":"reel-preview","job_id":100}
    assert seen==[{"area":"reel-preview","task":wr_repair.BRIEFS["reel-preview"]}]
    assert ops._developer_once(rows,now)["state"]=="daily-limit" and len(seen)==1

def test_owner_only_and_csrf():
    anon=TestClient(backend.app,base_url="https://testserver")
    assert anon.get("/api/admin/bot/operations").status_code==401
    editor=login("editor@example.com","editor")
    support=login("support@example.com","support")
    for client in (editor,support):
        assert client.post("/api/admin/bot/operations",json={}).status_code==403
    owner=login()
    assert owner.post("/api/admin/bot/operations",json={},headers={"X-CSRF-Token":"wrong"}).status_code==403
    assert owner.get("/api/admin/bot/operations").json()["last"] is None
    r=owner.post("/api/admin/bot/operations",json={})
    assert r.status_code==200,r.text
    assert r.json()["support"]["drafts_prepared"]==0

def test_existing_cron_runs_mini_ops_without_cloud_ai(monkeypatch):
    monkeypatch.setenv("CRON_SECRET","test-cron-secret")
    monkeypatch.setattr(admin,"run_health",lambda _:{"summary":{"score":100},"site":[],"broken":[]})
    called=[]
    monkeypatch.setattr(ops,"run",lambda:called.append("run"))
    c=TestClient(backend.app,base_url="https://testserver")
    assert c.get("/api/cron/seo-check").status_code==401
    r=c.get("/api/cron/seo-check",headers={"Authorization":"Bearer test-cron-secret"})
    assert r.status_code==200 and called==["run"]


def test_health_sampling_linked_to_wavi_without_blocking_operations(monkeypatch):
    import wr_live_health
    seen = []
    def sample():
        assert STORE.get_json(ops.KEY)["support"]["drafts_prepared"] == 0
        seen.append("sample")
        raise RuntimeError("simulated network failure")
    monkeypatch.setattr(wr_live_health, "run_if_due", sample)
    result = ops.run()
    assert seen == ["sample"]
    assert result == STORE.get_json(ops.KEY)
    assert result["developer"]["state"] == "no-eligible-repair"
