from fastapi.testclient import TestClient

from app import app
import wr_music

client = TestClient(app)


def test_studio_navigation_and_offline(monkeypatch):
    monkeypatch.delenv("WAVERISE_MUSIC_ENGINE_URL", raising=False)
    assert client.get("/").text.count('href="/music-studio"') == 5  # nav, menus, tools sheet, launcher, home Popular tools
    page = client.get("/music-studio")
    assert page.status_code == 200 and "Create beat" in page.text
    assert "connect-src 'self'" in page.headers["content-security-policy"]
    assert client.head("/music-studio").status_code == 200
    js = client.get("/music-studio.js?v=3")
    assert js.status_code == 200 and "function beat(" in js.text
    assert "Raagam" not in page.text and "Raagam" not in js.text
    assert client.get("/api/music/availability").json() == {"enabled": False}
    body = {"mode":"song", "style":"folk", "language":"te", "seconds":15, "lyrics":"నా పాట"}
    assert client.post("/api/music/jobs", json=body).status_code == 503


def test_song_job_contract(monkeypatch):
    config = ("https://test.invalid", "server-only-key", b"s" * 32)
    monkeypatch.setattr(wr_music, "config", lambda: config)
    monkeypatch.setattr(wr_music, "budget", lambda *args: None)
    async def fake_engine(c, path, payload):
        assert c == config
        if path == "/release_task":
            assert payload["vocal_language"] == "te"
            assert payload["audio_duration"] == 15
            return {"data":{"task_id":"test-music-job"}}
        assert payload == {"task_id_list":["test-music-job"]}
        return {"data":[{"status":1,"result":'[{"file":"/v1/audio?path=test.mp3"}]'}]}
    monkeypatch.setattr(wr_music, "engine", fake_engine)
    r = client.post("/api/music/jobs", json={"mode":"song","style":"folk","language":"te","seconds":15,"lyrics":"నా పాట"})
    assert r.status_code == 202
    assert "server-only-key" not in r.text
    assert client.post("/api/music/status", json=r.json()).json() == {"state":"ready"}
    assert client.post("/api/music/status", json={"token":r.json()["token"]+"x"}).status_code == 404
