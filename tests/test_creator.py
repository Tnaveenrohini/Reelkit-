"""Verify batch access, removed routes, and upstream media error handling."""
import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

import app as backend


@pytest.fixture
def client():
    return TestClient(backend.app)


def test_batch_page_and_sitemap(client):
    response = client.get("/batch-downloads")
    assert response.status_code == 200
    assert '<script src="/creator.js?v=2">' in response.text
    assert "http://testserver/batch-downloads" in response.text
    assert "batch-downloads" in client.get("/sitemap.xml").text


@pytest.mark.parametrize("slug", ["auto-subtitles", "reel-size-converter", "brand-kit", "download-diagnostics"])
def test_removed_tools_are_not_routed_or_listed(client, slug):
    assert client.get("/" + slug).status_code == 404
    assert slug not in client.get("/sitemap.xml").text
    assert '"s":"' + slug + '"' not in client.get("/").text


def test_removed_api_routes_are_not_registered():
    paths = {getattr(route, "path", "") for route in backend.app.routes}
    assert not any("/creator/" in path or path in ("/diagnose", "/api/diagnose") for path in paths)


@pytest.mark.parametrize("path", ["creator.js", "creator-core.js", "creator.css"])
def test_batch_assets_served(client, path):
    assert client.get("/" + path).status_code == 200


def test_manifest_and_page_icons_are_served(client):
    manifest = client.get("/manifest.json").json()
    for icon in manifest["icons"]:
        response = client.get(icon["src"])
        assert response.status_code == 200
        assert response.headers["content-type"] == icon["type"]
    assert 'href="/favicon-32.png?v=12"' in client.get("/").text


def test_threads_share_metadata_uses_resolved_platform(client, monkeypatch):
    share = "https://www.threads.com/share/example"
    post = "https://www.threads.com/@example/post/ExampleCode"
    monkeypatch.setattr(backend, "SOON", set())
    monkeypatch.setattr(backend, "_th_share", lambda url: post)

    def fetch(url):
        assert url == post
        return {"description": "A public Threads post"}

    monkeypatch.setattr(backend, "fetch_info", fetch)
    response = client.post("/api/info", json={"url": share})
    assert response.status_code == 200
    assert response.json()["site"] == "threads"


def test_coming_soon_threads_share_does_not_resolve(client, monkeypatch):
    monkeypatch.setattr(backend, "SOON", {"threads"})

    def resolve(url):
        pytest.fail("Disabled Threads links must not reach the upstream resolver")

    monkeypatch.setattr(backend, "_th_share", resolve)
    response = client.post("/api/info", json={"url": "https://www.threads.com/share/example"})
    assert response.status_code == 503


@pytest.mark.parametrize("status,mime,expected", [(403, "text/html", 502), (200, "text/html", 502),
                                                  (404, "text/html", 404), (429, "application/json", 429)])
def test_media_errors_are_not_saved_as_videos(monkeypatch, status, mime, expected):
    closed = []
    class MediaClient:
        def __init__(self, **kwargs): pass
        def build_request(self, *args, **kwargs): return None
        def send(self, *args, **kwargs): return httpx.Response(status, headers={"content-type": mime}, content=b"upstream error")
        def close(self): closed.append(True)
    monkeypatch.setattr(backend.httpx, "Client", MediaClient)
    post = "https://www.instagram.com/reel/expired/"
    backend._info_cache[post] = (0, "{}")
    with pytest.raises(HTTPException) as error:
        backend.stream("https://media.example/video.mp4", filename="test.mp4", cache_key=post)
    assert error.value.status_code == expected
    assert closed
    assert post not in backend._info_cache
