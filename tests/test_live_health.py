"""Bounded HTTP observations, actual admin auth, retention and aggregate privacy."""
import time

import httpx
import pytest
from fastapi.testclient import TestClient

import app as backend
import wr_bot
import wr_live_health as L
import wr_manage
from test_admin_manage import login
from wr_store import STORE, _Memory


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    monkeypatch.setattr(STORE, "r", _Memory())
    monkeypatch.setattr(STORE, "kind", "memory")
    monkeypatch.setattr(STORE, "_cache", {})
    for k, v in {"SESSION_SECRET": "test-only-session-secret-"*3, "ADMIN_EMAILS": "owner@example.com",
                 "GOOGLE_CLIENT_ID": "test-client", "GOOGLE_CLIENT_SECRET": "test-secret"}.items():
        monkeypatch.setenv(k, v)


def sample(at, fails=()):
    return {"checked_at": at, "rows": [
        {"id": k, "ok": k not in fails, "status": 503 if k in fails else 200,
         "latency_ms": 123, "reason":"HTTP error" if k in fails else ""} for k, *_ in L.TARGETS
    ]}


def test_origin_fixed_contract_and_timeouts(monkeypatch):
    seen = []
    factory = httpx.Client

    def respond(request):
        seen.append(str(request.url))
        assert request.headers.get("cookie") is None
        if request.url.path == "/api/health":
            return httpx.Response(200, json={"ok": False, "private": "secret"})
        if request.url.path == "/motion-studio":
            raise httpx.ReadTimeout("sensitive private URL")
        if request.url.path == "/photo-mb-to-kb":
            return httpx.Response(302, headers={"Location": "http://169.254.169.254/private"})
        return httpx.Response(200, text="secret response body")

    def client(**kwargs):
        assert kwargs["follow_redirects"] is False and kwargs["trust_env"] is False
        assert kwargs["timeout"].read == L.TIMEOUT
        return factory(transport=httpx.MockTransport(respond), **kwargs)

    monkeypatch.setattr(L.httpx, "Client", client)
    result = L.collect()
    assert sorted(seen) == sorted(L.ORIGIN+path for _, _, path in L.TARGETS)
    rows = {r["id"]:r for r in result["rows"]}
    assert rows["api"]["ok"] is False and rows["api"]["reason"] == "API health invalid"
    assert rows["motion"]["status"] is None and rows["motion"]["reason"] == "Timed out"
    assert rows["photo"]["status"] == 302 and rows["photo"]["ok"] is False
    assert rows["home"]["ok"] is True and rows["home"]["latency_ms"] >= 0
    assert "secret" not in str(result) and "private" not in str(result)


def test_api_health_requires_true_and_bounds_response():
    with httpx.Client(transport=httpx.MockTransport(lambda _:httpx.Response(200,json={"ok":True}))) as c:
        assert L.probe(L.TARGETS[1],c)["ok"] is True
    with httpx.Client(transport=httpx.MockTransport(lambda _:httpx.Response(200,content=b"x"*8200))) as c:
        assert L.probe(L.TARGETS[1],c)["ok"] is False


def test_real_admin_routes_require_owner_csrf_and_keep_sampled_history(monkeypatch):
    now=int(time.time())
    calls=[]
    def collect():
        calls.append(1)
        return sample(now, ("motion",))
    monkeypatch.setattr(L,"collect",collect)
    endpoint="/api/admin/live-health"
    assert TestClient(backend.app,base_url="https://testserver").get(endpoint).status_code == 401
    for role in ("editor","support"):
        client=login(f"{role}@example.com",role)
        assert client.get(endpoint).status_code == 403
        assert client.post(endpoint+"/run",json={}).status_code == 403
    owner=login()
    assert owner.get("/admin/live-health.js").status_code==200
    assert "Live Health Monitor" in owner.get("/admin").text
    assert owner.get(endpoint).json()["samples"]==0
    assert calls==[]
    assert owner.post(endpoint+"/run",json={},headers={"X-CSRF-Token":"wrong"}).status_code==403
    assert owner.post(endpoint+"/run",json={},headers={"Origin":"https://wrong.example"}).status_code==403
    result=owner.post(endpoint+"/run",json={"url":"http://169.254.169.254"}).json()
    assert result["ran"] is True and result["samples"]==1 and result["checked_at"]==now
    assert next(r for r in result["checks"] if r["id"]=="motion")["passed"]==0
    assert result["history"][0]["passed"]==len(L.TARGETS)-1
    repeated=owner.post(endpoint+"/run",json={}).json()
    assert repeated["ran"] is False and len(calls)==1
    assert owner.get(endpoint).json()["samples"]==1


def test_sample_history_not_continuous_and_stale_window():
    now=int(time.time())
    STORE.push(L.HISTORY,sample(now-8*86400))
    STORE.push(L.HISTORY,sample(now-3*3600,("api",)))
    STORE.push(L.HISTORY,sample(now-2*3600))
    result=L.status(now)
    assert result["stale"] is True
    assert result["samples"]==2
    api=next(r for r in result["checks"] if r["id"]=="api")
    assert api["latest"]["ok"] is True
    assert api["passed"]==1 and api["samples"]==2
    older=L.status(now+9*86400)
    assert older["checked_at"] and older["samples"]==0 and older["checks"][0]["samples"]==0


def test_current_metrics_only_aggregates_and_wavi_report_privacy():
    owner=login()
    wr_manage.record("instagram","ringtone",200,0.2,123)
    wr_manage.record("instagram","ringtone",422,0.6,0)
    wr_manage.record("facebook","download",500,0.4,0)
    wr_bot.note("server","/api/download","Private visitor request","https://example.com/secret")
    STORE.set_json("wavi:ops:last",{"checked_at":int(time.time()),"repair":{"open_groups":2,"eligible":1},"report":"do not expose this report"})
    data=owner.get("/api/admin/live-health").json()
    rows={r["id"]:r for r in data["tool_metrics"]["rows"]}
    assert rows["ringtone"]["failures"]==1 and rows["ringtone"]["requests"]==2
    assert rows["ringtone"]["average_ms"]==400 and rows["download"]["failures"]==1
    assert data["reports"]["counts"]["server"]==1
    assert data["wavi"]["open_groups"]==2 and data["wavi"]["eligible"]==1
    assert "Private visitor request" not in str(data) and "https://example.com/secret" not in str(data)
    assert "do not expose" not in str(data)


def test_only_production_routine_samples_at_bounded_interval(monkeypatch):
    calls=[]
    now=int(time.time())
    monkeypatch.setattr(L,"collect",lambda:(calls.append(1),sample(now))[1])
    assert L.run_if_due() is None and not calls
    monkeypatch.setattr(STORE,"kind","upstash")
    monkeypatch.setenv("VERCEL_ENV","preview")
    assert L.run_if_due() is None and not calls
    monkeypatch.setenv("VERCEL_ENV","production")
    assert L.run_if_due() and len(calls)==1
    assert L.run_if_due() is None and len(calls)==1
    STORE.cmd("SET",STORE.k(L.LEASE),"other","NX","EX",90)
    assert L._run(0,now+L.ROUTINE_INTERVAL+1) is None and len(calls)==1
