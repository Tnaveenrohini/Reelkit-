from fastapi.testclient import TestClient
import wr_seo
from app import app


def test_home_launcher_routes_and_assets():
    client = TestClient(app)
    response = client.get("/")
    assert response.status_code == 200
    assert 'id="wr-launch"' in response.text
    assert 'src="/home-launcher.js?v=2"' in response.text
    assert 'href="/home-launcher.css?v=1"' in response.text
    for path in ("/home-launcher.css", "/home-launcher.js", "/photo-mb-to-kb",
                 "/motion-studio", "/music-studio", "/passport-photo-maker",
                 "/reel-safe-zone", "/photos-to-pdf", "/video-trimmer", "/video-to-mp3"):
        assert client.get(path).status_code == 200, path


def test_motion_seo_respects_site_visibility(monkeypatch):
    client = TestClient(app)
    monkeypatch.setattr(wr_seo, "settings", lambda: {"visibility": True})
    response = client.get("/motion-studio")
    assert 'rel="canonical"' in response.text
    assert '/motion-studio</loc>' in client.get("/sitemap.xml").text
    assert "x-robots-tag" not in response.headers
    monkeypatch.setattr(wr_seo, "settings", lambda: {"visibility": False})
    assert client.get("/motion-studio").headers["x-robots-tag"] == "noindex, nofollow"
    assert '/motion-studio</loc>' not in client.get("/sitemap.xml").text
    assert client.get("/music-studio").headers["x-robots-tag"] == "noindex"
