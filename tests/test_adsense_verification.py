"""AdSense ownership verification is independent of active ad delivery."""
import json
import re

from fastapi.testclient import TestClient

import app
from wr_store import STORE, _Memory


def test_adsense_meta_does_not_enable_ads_or_resume_adsterra(monkeypatch):
    monkeypatch.setattr(STORE, "r", _Memory())
    monkeypatch.setattr(STORE, "kind", "memory")
    monkeypatch.setattr(STORE, "_cache", {})
    STORE.hset("management", "ads", {"provider": "adsterra", "enabled": False})
    c = TestClient(app.app)
    body = c.get("/").text
    head = body.split("</head>", 1)[0]
    assert head.count('<meta name="google-adsense-account" content="ca-pub-1656777927728387">') == 1
    assert "pagead2.googlesyndication.com" not in head
    assert 'id="wr-desktop-ad"' not in body
    assert json.loads(re.search(r'<script type="application/json" id="wr-ads">(.*?)</script>', body).group(1)) == {}


def test_ads_txt_stays_available_when_delivery_is_off(monkeypatch):
    monkeypatch.setattr(STORE, "r", _Memory())
    monkeypatch.setattr(STORE, "kind", "memory")
    monkeypatch.setattr(STORE, "_cache", {})
    monkeypatch.delenv("ADSENSE_CLIENT", raising=False)
    STORE.hset("management", "ads", {"provider": "adsterra", "enabled": False})
    c = TestClient(app.app)
    result = c.get("/ads.txt")
    assert result.status_code == 200
    assert result.headers["content-type"].startswith("text/plain")
    assert result.text == "google.com, pub-1656777927728387, DIRECT, f08c47fec0942fa0\n"
    assert c.head("/ads.txt").status_code == 200


def test_ads_txt_and_verification_use_same_configured_id(monkeypatch):
    monkeypatch.setattr(STORE, "r", _Memory())
    monkeypatch.setattr(STORE, "kind", "memory")
    monkeypatch.setattr(STORE, "_cache", {})
    monkeypatch.setenv("ADSENSE_CLIENT", "ca-pub-1234567890123456")
    STORE.hset("management", "ads", {"provider": "adsense", "enabled": False})
    c = TestClient(app.app)
    assert 'name="google-adsense-account" content="ca-pub-1234567890123456"' in c.get("/").text
    assert "pub-1234567890123456" in c.get("/ads.txt").text
    assert "pagead2.googlesyndication.com" not in c.get("/").text.split("</head>", 1)[0]
