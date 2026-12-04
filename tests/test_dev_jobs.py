"""Owner-only, review-only Wavi coding dispatch, with a fake GitHub endpoint."""
import time

import httpx
import pytest
from fastapi.testclient import TestClient

import app
import wr_dev_jobs as D
from test_admin_manage import login
from wr_store import STORE, _Memory

URL = "/api/admin/bot/developer"
TOKEN = "github_pat_test_secret"
TASK = "Reel Safe Zone lo Reset button ki mobile spacing improve cheyyi."


@pytest.fixture(autouse=True)
def setup(monkeypatch):
    monkeypatch.setattr(STORE, "r", _Memory())
    monkeypatch.setattr(STORE, "kind", "upstash")
    monkeypatch.setattr(STORE, "_cache", {})
    monkeypatch.setenv("SESSION_SECRET", "test-only-session-secret-" * 3)
    monkeypatch.setenv("ADMIN_EMAILS", "owner@example.com")
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-client")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "test-secret")
    monkeypatch.delenv("WAVI_GITHUB_ACTIONS_TOKEN", raising=False)


def test_unconnected_visitor_other_roles_and_csrf_cannot_dispatch(monkeypatch):
    def no(*args, **kwargs):
        pytest.fail("Do not call GitHub")
    monkeypatch.setattr(D, "github", no)
    public = TestClient(app.app, base_url="https://testserver")
    assert public.get(URL).status_code == 401
    assert public.post(URL, json={"task": TASK}).status_code == 401
    owner = login()
    assert owner.get(URL).json() == {"connected": False, "job": None}
    assert owner.post(URL, json={"task": TASK}).status_code == 409
    monkeypatch.setenv("WAVI_GITHUB_ACTIONS_TOKEN", TOKEN)
    support = login("support@example.com", "support")
    assert support.get(URL).status_code == 403
    assert support.post(URL, json={"task": TASK}).status_code == 403
    assert owner.post(URL, json={"task": TASK}, headers={"X-CSRF-Token": "bad"}).status_code == 403
    assert owner.post(URL, json={"task": TASK}, headers={"Origin": "https://other.example"}).status_code == 403
    assert owner.post(URL, json={"task": TASK + " Contact me at person@example.org"}).status_code == 400
    assert owner.post(URL, json={"task": TASK, "area": "anything-else"}).status_code == 400
    assert owner.post(URL, json={"task": "Please improve some site code now."}).status_code == 400


def test_dispatch_tracks_actual_run_and_filters_untrusted_urls(monkeypatch):
    monkeypatch.setenv("WAVI_GITHUB_ACTIONS_TOKEN", TOKEN)
    calls = []
    def transport(method, url, **kw):
        calls.append((method, url, kw))
        if method == "POST":
            return httpx.Response(200, json={"workflow_run_id": 12345, "html_url": "https://fake.example"})
        return httpx.Response(200, json={"id": 12345, "head_branch": "main",
            "path": ".github/workflows/wavi-developer.yml@main", "status": "completed", "conclusion": "success"})
    monkeypatch.setattr(D.httpx, "request", transport)
    owner = login()
    r = owner.post(URL, json={"task": TASK, "hist": [{"t": "Private owner notes"}]})
    assert r.status_code == 202
    assert r.headers["cache-control"] == "no-store"
    sent = r.json()["job"]
    assert sent["url"] == "https://github.com/Tnaveenrohini/Reelkit-/actions/runs/12345"
    assert sent["state"] == "queued" and sent["area"] == "reel-preview"
    method, url, kw = calls[0]
    assert (method, url) == ("POST", "https://api.github.com/repos/Tnaveenrohini/Reelkit-/actions/workflows/wavi-developer.yml/dispatches")
    assert kw["json"] == {"ref": "main", "inputs": {"area": "reel-preview", "task": TASK}}
    assert kw["headers"]["Authorization"] == "Bearer " + TOKEN and kw["follow_redirects"] is False
    assert owner.get(URL).json()["job"]["state"] == "passed"
    assert TASK not in str(STORE.get_json(D.JOB_KEY))
    assert TOKEN not in owner.get(URL).text
    assert owner.post(URL, json={"task": TASK}).status_code == 409
    assert sum(call[0] == "POST" for call in calls) == 1


def test_uncertain_dispatch_not_retried(monkeypatch):
    monkeypatch.setenv("WAVI_GITHUB_ACTIONS_TOKEN", TOKEN)
    calls = []
    def timeout(*args, **kwargs):
        calls.append(args)
        raise httpx.ReadTimeout("test timeout")
    monkeypatch.setattr(D, "github", timeout)
    owner = login()
    assert owner.post(URL, json={"task": TASK}).json()["job"]["state"] == "unknown"
    STORE.cmd("DEL", STORE.k("wavi:dev:submit-lock"))
    assert owner.post(URL, json={"task": TASK}).status_code == 409
    assert len(calls) == 1


def test_bad_status_not_treated_as_passed(monkeypatch):
    monkeypatch.setenv("WAVI_GITHUB_ACTIONS_TOKEN", TOKEN)
    STORE.set_json(D.JOB_KEY, {"id": 12345, "area": "reel-preview", "at": int(time.time()), "state":"queued"})
    monkeypatch.setattr(D, "github", lambda *args: httpx.Response(200, json={"id":12345,
        "path":".github/workflows/unrelated.yml", "head_branch":"main",
        "status":"completed", "conclusion":"success"}))
    owner = login()
    assert owner.get(URL).json()["job"]["state"] == "status-unavailable"
    assert owner.post(URL, json={"task": TASK}).status_code == 409
