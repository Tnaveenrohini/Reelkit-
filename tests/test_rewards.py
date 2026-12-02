from concurrent.futures import ThreadPoolExecutor
import time

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

import app as backend
import wr_admin as admin
import wr_comm as community
import wr_rewards as rewards
from test_admin_manage import login
from wr_store import STORE, _Memory


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    monkeypatch.setattr(STORE, "r", _Memory())
    monkeypatch.setattr(STORE, "kind", "memory")
    monkeypatch.setattr(STORE, "_cache", {})
    monkeypatch.setattr(community, "LOCAL_DIR", tmp_path)
    monkeypatch.setattr(community, "hosted", lambda: False)
    monkeypatch.delenv("VERCEL_ENV", raising=False)
    monkeypatch.setenv("SESSION_SECRET", "fixture-secret-" * 4)
    monkeypatch.setenv("ADMIN_EMAILS", "owner@example.com")
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "fixture")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "fixture")


def user(uid, verified=True):
    community.save_user({"id": uid, "username": uid, "display_name": uid})
    if verified:
        STORE.cmd("SET", community.k(f"everified:{uid}"), "1")
    return TestClient(backend.app, base_url="https://testserver",
                      cookies={community.UCOOKIE: admin.sign(f"{uid}|{int(time.time()) + 600}", "user")},
                      headers={"Origin": "https://testserver"})


def upload(client, content, kind="ringtone"):
    ringtone = kind == "ringtone"
    name, mime = ("tone.mp3", "audio/mpeg") if ringtone else ("wallpaper.jpg", "image/jpeg")
    response = client.post("/api/c/upload", data={"kind": kind, "title": "Original test upload", "category": "other"},
                           files={"file": (name, content, mime)})
    assert response.status_code == 200, response.text
    return response.json()


def test_upload_review_and_download_points_use_real_community_paths():
    owner = login()
    assert owner.post("/api/admin/rewards/launch", json={"coupon_count": 5}).status_code == 200
    creator = user("creator")
    downloader = user("listener")
    guest = TestClient(backend.app)
    content = b"ID3" + b"test" * 100
    item = upload(creator, content)
    jpeg = b"\xff\xd8\xff" + b"wallpaper" * 50
    wallpaper = upload(creator, jpeg, "wallpaper")
    assert item["reward_review"] and wallpaper["reward_review"]
    item_id = item["id"]
    review = f"/api/admin/rewards/uploads/{item_id}"
    download = f"/api/c/rewards/items/{item_id}/download"
    assert downloader.post(download).status_code == 409
    assert downloader.post(review, json={"approve": True}).status_code == 401
    assert owner.post(review, json={"approve": True}).json() == {"awarded": True}
    assert owner.post(review, json={"approve": True}).json() == {"awarded": False}
    assert owner.post(f"/api/admin/rewards/uploads/{wallpaper['id']}", json={"approve": True}).json() == {"awarded": True}
    duplicate = upload(creator, content)["id"]
    assert owner.post(f"/api/admin/rewards/uploads/{duplicate}", json={"approve": True}).status_code == 409
    assert creator.post(download).status_code == 409
    assert guest.post(download).status_code == 401
    served = downloader.post(download)
    assert served.content == content and served.headers["x-waverise-points"] == "5"
    assert downloader.post(download).headers["x-waverise-points"] == "0"
    served_wallpaper = downloader.post(f"/api/c/rewards/items/{wallpaper['id']}/download")
    assert served_wallpaper.content == jpeg and served_wallpaper.headers["x-waverise-points"] == "5"
    assert creator.get("/api/c/rewards").json()["member"]["balance"] == 100
    view = downloader.get("/api/c/rewards").json()
    assert view["member"]["balance"] == 10
    assert view["charity_percent"] == 60
    assert view["leaderboard"][0] == {"username": "creator", "points": 100}


def test_claim_stock_reservation_refund_and_private_fulfillment():
    owner = login()
    visitor = TestClient(backend.app, base_url="https://testserver")
    support = login("agent@example.com", "support")
    assert visitor.get("/api/admin/rewards").status_code == 401
    assert support.get("/api/admin/rewards").status_code == 403
    assert owner.post("/api/admin/rewards/launch", json={"coupon_count": 1}, headers={"X-CSRF-Token": "wrong"}).status_code == 403
    assert owner.post("/api/admin/rewards/launch", json={"coupon_count": 1}).status_code == 200
    a, b, c = user("alice"), user("bob"), user("charlie", verified=False)
    for uid in ("alice", "bob", "charlie"):
        STORE.cmd("HSET", rewards.key("balance"), uid, "1000")
    claim = "/api/c/rewards/claim"
    assert c.post(claim).status_code == 403
    first = a.post(claim)
    assert first.status_code == 200 and first.json()["claim"]["status"] == "pending"
    assert a.post(claim).json() == first.json()
    assert b.post(claim).status_code == 409
    assert owner.post("/api/admin/rewards/claims/alice", json={"approve": False}).status_code == 200
    assert a.get("/api/c/rewards").json()["member"]["balance"] == 1000
    assert b.post(claim).status_code == 200
    test_code = "TEST-ONLY-NOT-REAL"
    assert owner.post("/api/admin/rewards/claims/bob", json={"approve": True, "code": test_code}).status_code == 200
    assert test_code not in STORE.cmd("HGET", rewards.key("claims"), "bob")
    assert test_code not in owner.get("/api/admin/rewards").text
    assert test_code not in visitor.get("/api/c/rewards").text
    assert test_code not in a.get("/api/c/rewards").text
    response = b.get("/api/c/rewards")
    assert response.json()["member"]["claim"]["code"] == test_code
    assert "no-store" in response.headers["cache-control"]
    assert a.post(claim).status_code == 409


def test_concurrent_claims_cannot_exceed_funded_first_batch():
    STORE.set_json("rewards:event", rewards.new_event(5))
    users = [f"member{i}" for i in range(12)]
    for uid in users:
        STORE.cmd("SET", community.k(f"everified:{uid}"), "1")
        STORE.cmd("HSET", rewards.key("balance"), uid, "1000")

    def attempt(uid):
        try:
            return rewards.claim_coupon(uid)["status"]
        except HTTPException as exc:
            assert exc.status_code == 409
            return "unavailable"

    with ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(attempt, users))
    assert results.count("pending") == 5
    assert int(STORE.cmd("GET", rewards.key("used"))) == 5
    assert sum(int(STORE.cmd("HGET", rewards.key("balance"), uid)) for uid in users) == 7000


def test_first_event_bootstraps_once_in_ready_production(monkeypatch):
    monkeypatch.setattr(STORE, "kind", "upstash")
    monkeypatch.setenv("VERCEL_ENV", "preview")
    assert rewards.bootstrap() is None
    monkeypatch.setenv("VERCEL_ENV", "production")
    event = rewards.bootstrap()
    assert event["capacity"] == 5
    assert event["ends"] - event["starts"] == 30 * 86400
    assert rewards.bootstrap() == event


def test_rewards_pages_cannot_request_ads_even_when_previously_configured():
    STORE.hset("management", "ads", {"enabled": True, "client": "ca-pub-1234567890123456",
                                     "pages": ["home", "wallpapers", "ringtones"]})
    with TestClient(backend.app) as client:
        assert "pagead/js/adsbygoogle.js?client=" in client.get("/").text
        for path in ("/ringtones", "/wallpapers"):
            html = client.get(path).text
            assert '<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js' not in html
            assert '"pages": ["home"]' in html
