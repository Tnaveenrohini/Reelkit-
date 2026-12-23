"""Search opportunities must reflect final, actual Google data and preserve admin roles."""
from datetime import date, timedelta

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
import app as backend
import wr_admin as A
import wr_growth_dashboard as growth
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


@pytest.mark.parametrize("days", growth.PERIODS)
def test_inclusive_windows_nonoverlapping_and_equal(days):
    (a,b),(c,d) = [tuple(map(date.fromisoformat, r)) for r in growth.windows(days, date(2026,12,23))]
    assert (b - a).days + 1 == (d - c).days + 1 == days
    assert d == a - timedelta(days=1)
    assert b == date(2026,12,20)


def row(key=None, clicks=2, impressions=300, ctr=.00667, position=9):
    data = {"clicks":clicks, "impressions":impressions, "ctr":ctr,"position":position}
    if key is not None:
        data["keys"] = [key]
    return data


def test_report_final_data_and_real_prior_totals(monkeypatch):
    calls=[]
    first = True
    def gapi(method, url, json):
        nonlocal first
        calls.append((method, url, json))
        dims = json.get("dimensions")
        if not dims:
            if first:
                first=False
                return {"rows":[row(clicks=25,impressions=2000,ctr=.0125,position=12.0)]}
            return {"rows":[row(clicks=5,impressions=1000,ctr=.005,position=24.0)]}
        if dims==["date"]:
            return {"rows":[row("2026-12-20"),row("2026-12-15"),row("not a date")]}
        if dims==["query"]:
            return {"rows":[row("exam photo 50 kb"),row("too little demand",clicks=1,impressions=10,position=12)]}
        assert dims == ["page"]
        return {"rows":[row("https://www.waverise.in/photo-mb-to-kb", position=14)]}
    monkeypatch.setattr(growth.wr_admin_ai,"respond",lambda role,task:{"answer":"Guide inventory: real test report"})
    report=growth.summary("sc-domain:waverise.in",gapi,"editor",28,date(2026,12,23))
    assert report["totals"]["clicks"] == 25 and report["previous"]["clicks"] == 5
    assert [r["date"] for r in report["series"]] == ["2026-12-15","2026-12-20"]
    assert {o["kind"] for o in report["opportunities"]}=={"query","page"}
    assert all("too little demand" not in o["value"] for o in report["opportunities"])
    assert report["guide_report"]=="Guide inventory: real test report"
    assert len(calls)==5
    assert all(call[0]=="POST" and call[2]["dataState"]=="final" and call[2]["type"]=="web" for call in calls)
    assert "sc-domain%3Awaverise.in" in calls[0][1]
    assert calls[0][2]["startDate"]==report["start"] and calls[1][2]["endDate"]==report["previous_end"]


def test_no_rows_no_synthetic_zeros(monkeypatch):
    monkeypatch.setattr(growth.wr_admin_ai,"respond",lambda role,task:{"answer":"Unavailable"})
    r=growth.summary("sc-domain:waverise.in",lambda *a,**k:{}, "owner",7,date(2026,12,23))
    assert r["totals"] is None and r["previous"] is None
    assert r["series"]==[] and r["opportunities"]==[]


def test_opportunities_capped_ranked_separate_and_untrusted_text():
    queries=[{"query":f"candidate-{i}",**row(impressions=200+i,position=15)} for i in range(9)]
    pages=[{"page":f"https://waverise.in/p{i}",**row(impressions=300+i,position=14)} for i in range(9)]
    queries.append({"query":"<img src=x onerror=alert(1)>",**row(impressions=900)})
    assert len(growth.opportunities(queries,pages))==8
    ranked=growth.opportunities(queries,pages)
    assert len([x for x in ranked if x["kind"]=="query"])==4
    assert ranked[0]["value"]=="<img src=x onerror=alert(1)>"
    assert all(x["value"] and x["impressions"] and "_tier" not in x for x in ranked)


def test_support_cannot_fetch_google():
    def forbidden(*a,**kw): pytest.fail("Support role made external query")
    with pytest.raises(HTTPException) as e:
        growth.summary("anything", forbidden, "support")
    assert e.value.status_code==403


def test_actual_route_permissions_and_no_writes(monkeypatch):
    monkeypatch.setattr(A,"gsc_site",lambda:"sc-domain:waverise.in")
    monkeypatch.setattr(A,"gapi",lambda *a,**kw:{"rows":[row()]})
    monkeypatch.setattr(growth.wr_admin_ai,"respond",lambda role,task:{"answer":"Stored guide report"})
    owner,editor,support=login(),login("editor@example.com","editor"),login("support@example.com","support")
    anon=TestClient(backend.app,base_url="https://testserver")
    path="/api/admin/gsc/growth?days=28"
    before=STORE.hall("managed_guides")
    assert anon.get(path).status_code==401
    assert support.get(path).status_code==403
    for client in (owner,editor):
        resp=client.get(path)
        assert resp.status_code==200, resp.text
        assert resp.json()["totals"]["impressions"]==300
    assert owner.get("/api/admin/gsc/growth?days=10").status_code==400
    assert STORE.hall("managed_guides")==before
    assert "growth-dashboard" in editor.get("/api/admin/state").json()["sections"]
    assert "growth-dashboard" not in support.get("/api/admin/state").json()["sections"]
