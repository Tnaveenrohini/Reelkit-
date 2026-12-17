from fastapi.testclient import TestClient

from app import app
import wr_music

client = TestClient(app)


def test_studio_navigation_and_offline(monkeypatch):
    monkeypatch.delenv("WAVERISE_MUSIC_ENGINE_URL", raising=False)
    assert client.get("/").text.count('href="/music-studio"') == 3
    page = client.get("/music-studio")
    assert page.status_code == 200 and "Create beat" in page.text
    assert 'value="indian-synth-folk" hidden disabled' in page.text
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
            assert "bamboo flute replies" in payload["prompt"]
            assert "subtle tabla groove" in payload["prompt"]
            assert "clear Telugu vocals" in payload["prompt"]
            assert "rise in pitch and energy" in payload["prompt"]
            assert "మౌనమూ తర్వాత చిన్న విరామం" in payload["prompt"]
            assert payload["lyrics"] == "నా పాట"
            assert payload["audio_duration"] == 15
            return {"data":{"task_id":"test-music-job"}}
        assert payload == {"task_id_list":["test-music-job"]}
        return {"data":[{"status":1,"result":'[{"file":"/v1/audio?path=test.mp3"}]'}]}
    monkeypatch.setattr(wr_music, "engine", fake_engine)
    r = client.post("/api/music/jobs", json={"mode":"song","style":"indian-synth-folk","language":"te","seconds":15,"lyrics":"నా పాట","pronunciation_hint":"మౌనమూ తర్వాత చిన్న విరామం","melody_direction":"rising"})
    assert r.status_code == 202
    assert "server-only-key" not in r.text
    assert client.post("/api/music/status", json=r.json()).json() == {"state":"ready"}
    assert client.post("/api/music/status", json={"token":r.json()["token"]+"x"}).status_code == 404


def test_pronunciation_is_not_sent_for_instrumentals_or_tamil(monkeypatch):
    monkeypatch.setattr(wr_music, "config", lambda: ("https://test.invalid", "test-key", b"s" * 32))
    monkeypatch.setattr(wr_music, "budget", lambda *args: None)
    payloads = []
    async def fake_engine(config, path, payload):
        payloads.append(payload)
        return {"data": {"task_id": "test-music-job"}}
    monkeypatch.setattr(wr_music, "engine", fake_engine)
    for mode, lang in (("instrumental", "te"), ("song", "ta")):
        response = client.post("/api/music/jobs", json={"mode": mode, "style": "folk", "language": lang, "seconds": 15, "lyrics": "line", "pronunciation_hint": "do not send this hint", "melody_direction": "soft"})
        assert response.status_code == 202
        assert "do not send this hint" not in payloads[-1]["prompt"]
    assert "narrow-range" not in payloads[0]["prompt"]
    assert "narrow-range" in payloads[1]["prompt"]
    assert payloads[0]["lyrics"] == "[Instrumental]"
    assert payloads[1]["lyrics"] == "line"
    assert client.post("/api/music/jobs", json={"mode":"song","style":"folk","language":"te","seconds":15,"lyrics":"నా పాట","pronunciation_hint":"x"*181}).status_code == 422
    assert client.post("/api/music/jobs", json={"mode":"song","style":"folk","language":"te","seconds":15,"lyrics":"నా పాట","melody_direction":"invalid"}).status_code == 422


def test_dappu_keeps_words_and_rejects_unsupported_modes(monkeypatch):
    monkeypatch.setattr(wr_music, "config", lambda: ("https://test.invalid", "test-key", b"s" * 32))
    monkeypatch.setattr(wr_music, "budget", lambda *args: None)
    payloads = []

    async def fake_engine(config, path, payload):
        assert path == "/release_task"
        payloads.append(payload)
        return {"data": {"task_id": "test-music-job"}}

    monkeypatch.setattr(wr_music, "engine", fake_engine)
    lyrics = "[Chorus]\nఊరువాడ ఊగాలె\nహోయ్!"
    body = {"mode": "song", "style": "telangana-dappu", "language": "te",
            "seconds": 30, "lyrics": lyrics, "pronunciation_hint": "ఊరువాడ తర్వాత విరామం"}
    assert client.post("/api/music/jobs", json=body).status_code == 202
    payload, = payloads
    assert payload["lyrics"] == lyrics
    assert payload["audio_duration"] == 30
    assert "Keep the dappu fast" in payload["prompt"]
    assert "relaxed half-time pace" in payload["prompt"]
    assert "ఊరువాడ తర్వాత విరామం" in payload["prompt"]
    for override in ({"language": "ta"}, {"mode": "instrumental"}):
        assert client.post("/api/music/jobs", json={**body, **override}).status_code == 422
    assert len(payloads) == 1
