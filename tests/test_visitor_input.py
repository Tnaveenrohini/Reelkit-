import subprocess

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

import app as backend


def test_missing_scheme_and_incomplete_link():
    assert backend.clean("instagram.com/reel/Abcdef123/") == "https://instagram.com/reel/Abcdef123/"
    for bad in ["https://instagram.com/reel/", "https://instagram.com.example/p/ABCDEF", "https://instagram.com/profile", "https://facebook.com/watch/?foo=1", "https://facebook.com/share/v/", ""]:
        with pytest.raises(HTTPException) as exc:
            backend.clean(bad)
        assert exc.value.status_code == 400


def test_platform_specific_explanations():
    assert "Facebook" in backend.explain("no video", "https://www.facebook.com/reel/123")
    assert "For X" not in backend.explain("no video", "https://www.facebook.com/reel/123")
    assert "retry once" in backend.explain("login required", "https://instagram.com/p/ABCDEF")
    assert "private, deleted" in backend.explain("private post", "https://instagram.com/p/ABCDEF")


def test_clip_window_respects_item_duration():
    assert backend._clip_window({"entries": [{"duration": 4}, {"duration": 30}]}, 0, 2, 20, 3) == (2, 2)
    assert backend._clip_window({"duration": 2}, 0, 0, 30, 3) == (0, 2)
    assert backend._clip_window({}, 0, 0, 30, 3) == (0, 30)
    for start, length in [(5, 30), (-1, 5), (float("nan"), 5), (0, 0)]:
        with pytest.raises(HTTPException):
            backend._clip_window({"duration": 5}, 0, start, length, 3)


def test_real_api_invalid_seek_and_silent_ringtone(monkeypatch, tmp_path):
    path = tmp_path / "silent.mp4"
    subprocess.run([backend.ffmpeg_path(), "-hide_banner", "-loglevel", "error", "-y",
                    "-f", "lavfi", "-i", "color=s=160x120:r=12", "-t", "2",
                    "-c:v", "libx264", str(path)], check=True, timeout=20)
    monkeypatch.setattr(backend, "fetch_info", lambda url: {"url": str(path), "formats": [{"url": str(path)}], "duration": 2})
    client = TestClient(backend.app)
    params = {"url":"https://instagram.com/reel/Synthetic123/", "start": 3, "length": 5}
    response = client.get("/api/clip", params=params)
    assert response.status_code == 400 and "outside" in response.json()["detail"]
    params["start"] = 0
    response = client.get("/api/ringtone", params=params)
    assert response.status_code == 422 and "no available audio" in response.json()["detail"]
    response = client.get("/api/clip", params=params)
    assert response.status_code == 200 and len(response.content) > 1024
