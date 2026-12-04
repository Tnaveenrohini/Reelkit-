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
