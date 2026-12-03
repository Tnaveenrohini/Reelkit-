from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi import HTTPException, Request
from fastapi.testclient import TestClient

import app as backend
import wr_limits as limits
from wr_store import STORE, _Memory


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    monkeypatch.setattr(STORE, "r", _Memory())
    monkeypatch.setattr(STORE, "kind", "memory")
    monkeypatch.setattr(STORE, "_cache", {})
    monkeypatch.setattr(limits, "_fallback", {})
    monkeypatch.setattr(limits, "_fallback_cleanup", 0)
    monkeypatch.setattr(limits.time, "time", lambda: 1201)
    monkeypatch.delenv("VERCEL", raising=False)


def client(ip="198.51.100.1"):
    return TestClient(backend.app, client=(ip, 1234))


@pytest.mark.parametrize("use_store", [True, False])
def test_rate_limits_reserve_both_budgets_atomically(monkeypatch, use_store):
    if not use_store:
        monkeypatch.setattr(STORE, "r", None)

    def submit(_):
        try:
            limits.check_rate_limits(("test:short", 3, 10), ("test:long", 5, 60))
            return 0
        except HTTPException as exc:
            assert exc.status_code == 429
            return int(exc.headers["Retry-After"])

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(submit, range(12)))
    assert results.count(0) == 3
    assert results.count(9) == 9

    monkeypatch.setattr(limits.time, "time", lambda: 1211)
    assert [submit(i) for i in range(3)] == [0, 0, 49]


def test_vercel_identity_uses_the_ingress_address_and_groups_ipv6(monkeypatch):
    def request(ip):
        return Request({"type": "http", "client": ("198.51.100.1", 1234),
                        "headers": [(b"x-vercel-forwarded-for", ip.encode()), (b"x-real-ip", b"203.0.113.7")]})

    assert limits.client_ip(request("2001:db8:1::1")) == "198.51.100.1"
    monkeypatch.setenv("VERCEL", "1")
    assert limits.client_ip(request("::ffff:198.51.100.8")) == "198.51.100.8"
    assert limits.client_key(request("2001:db8:1::1")) == limits.client_key(request("2001:db8:1::2"))
    assert limits.client_key(request("2001:db8:1::1")) != limits.client_key(request("2001:db8:2::1"))


def test_media_rate_limit_is_shared_by_both_api_paths(monkeypatch):
    STORE.hset("management", "batch", {"requests_per_minute": 10})
    received = []
    monkeypatch.setattr(backend, "fetch_info", lambda url: received.append(url) or {"description": "Test post"})
    url = "https://www.instagram.com/reel/abc123/"
    with client() as public:
        for n in range(10):
            response = public.post("/api/info" if n % 2 else "/info", json={"url": url},
                                   headers={"X-Forwarded-For": f"203.0.113.{n + 1}"})
            assert response.status_code == 200
        rejected = public.post("/api/info", json={"url": url}, headers={"X-Real-IP": "203.0.113.25"})
        assert rejected.status_code == 429
        assert rejected.headers["Retry-After"] == "59"
        assert rejected.headers["Cache-Control"] == "no-store"
        assert public.get("/robots.txt").status_code == 200
        assert public.get("/sitemap.xml").status_code == 200
        assert public.get("/ta").status_code == 200
    assert received == [url] * 10


def test_conversion_slots_release_even_when_processing_fails():
    with client() as public:
        key = limits.client_key(Request({"type": "http", "client": ("198.51.100.1", 1234)}))
        slots = [STORE.k(f"conversion_slot:{key}:{i}") for i in range(3)]
        for slot in slots:
            STORE.cmd("SET", slot, "other-work", "EX", 360)
        response = public.get("/api/crop", params={"url": "not a public post"})
        assert response.status_code == 429
        assert response.headers["Retry-After"] == "5"
        STORE.cmd("DEL", slots[0])
        assert public.get("/crop", params={"url": "not a public post"}).status_code == 400
        assert STORE.cmd("GET", slots[0]) is None
        assert STORE.cmd("GET", slots[1]) == "other-work"


def test_chat_daily_budget_is_shared_across_visitors(monkeypatch):
    monkeypatch.setattr(backend, "HELP_PER_DAY", 2)
    monkeypatch.setattr(backend.wr_bot, "visitor_reply", lambda *args: ("Try the photo tool.", ["reduce"]))
    assert client().post("/api/help", json={"q": "How do I resize a photo?"}).status_code == 200
    assert client("198.51.100.2").post("/help", json={"q": "How does this work?"}).status_code == 200
    another = client("198.51.100.3")
    response = another.post("/api/help", json={"q": "Can you help me?"})
    assert response.status_code == 429
    assert response.json() == {"ai": True, "answer": None, "busy": True}
    assert another.get("/api/help").json() == {"ai": True}


def test_oversized_payloads_are_rejected_with_or_without_content_length():
    with client() as public:
        response = public.post("/api/contact", content=b"x" * 8001)
        assert response.status_code == 413
        streamed = (b"x" * 4096 for _ in range(5))
        response = public.post("/info", content=streamed, headers={"Content-Type": "application/json"})
        assert response.status_code == 413
        assert response.headers["Cache-Control"] == "no-store"
        assert public.post("/api/contact", json={"message": "Can you help with the photo tool?"}).status_code == 200
