from fastapi.testclient import TestClient
from app import app
import wr_seo

def test_creator_routes_and_discovery(monkeypatch):
    client = TestClient(app)
    monkeypatch.setattr(wr_seo, "settings", lambda: {"visibility": True})
    home = client.get("/").text
    sitemap = client.get("/sitemap.xml").text
    for path in ("/thumbnail-maker", "/pdf-splitter"):
        page = client.get(path)
        assert page.status_code == 200
        assert f'href="http://testserver{path}"' in page.text
        assert '<h1' in page.text
        assert "{{CANONICAL}}" not in page.text
        assert "script-src 'self';" in page.headers["content-security-policy"]
        assert client.head(path).status_code == 200
        assert client.get(path + "/", follow_redirects=False).headers["location"] == path
        assert home.count(f'href="{path}"') >= 4
        assert f'{path}</loc>' in sitemap

    monkeypatch.setattr(wr_seo, "settings", lambda: {"visibility": False})
    sitemap = client.get("/sitemap.xml").text
    for path in ("/thumbnail-maker", "/pdf-splitter"):
        assert client.get(path).headers["x-robots-tag"] == "noindex, nofollow"
        assert f'{path}</loc>' not in sitemap
