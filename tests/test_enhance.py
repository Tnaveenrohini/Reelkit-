import base64
import subprocess

import imageio_ffmpeg
import pytest
from fastapi.testclient import TestClient

import app as backend


POST = "https://www.instagram.com/reel/enhance-test/"


@pytest.mark.parametrize(("metadata", "expected"), [
    ("displaymatrix: rotation of 90.00 degrees", (360, 640)),
    ("Display Matrix: rotation of -90.00 degrees", (360, 640)),
    ("rotate          : +270", (360, 640)),
    ("Display Matrix: rotation of 180.00 degrees", (640, 360)),
])
def test_probe_reads_rotation_across_ffmpeg_log_formats(monkeypatch, metadata, expected):
    log = f"Stream #0:0: Video: h264, yuv420p, 640x360, 12 fps\n  {metadata}\n"
    monkeypatch.setattr(backend, "ffmpeg_path", lambda: "ffmpeg")
    monkeypatch.setattr(backend.subprocess, "run",
                        lambda *a, **kw: subprocess.CompletedProcess(a, 1, b"", log.encode()))
    info = backend._probe("sample.mp4")
    assert (info.width, info.height) == expected


@pytest.fixture
def ffmpeg(monkeypatch):
    binary = imageio_ffmpeg.get_ffmpeg_exe()
    monkeypatch.setattr(backend, "ffmpeg_path", lambda: binary)

    def run(*args):
        return subprocess.run([binary, "-hide_banner", "-loglevel", "error", "-y", *map(str, args)],
                              capture_output=True, timeout=25, check=True)

    return run


def point_to(monkeypatch, source, duration=0.0):
    sources = {"url": str(source), "formats": [{"url": str(source), "ext": "mp4"}], "duration": duration}
    monkeypatch.setattr(backend, "fetch_info", lambda url: sources)


def make_source(ffmpeg, tmp_path, size, seconds=0.8, audio=False):
    src = tmp_path / "source.mp4"
    args = ["-f", "lavfi", "-i", f"testsrc2=s={size}:r=12"]
    if audio:
        args += ["-f", "lavfi", "-i", "sine=f=550:r=48000", "-c:a", "aac"]
    ffmpeg(*args, "-t", seconds, "-c:v", "libx264", "-threads", "2", "-preset", "ultrafast", src)
    return src


@pytest.mark.parametrize(("size", "rotate", "expected"), [
    ("640x360", False, (1920, 1080)),
    ("640x360", True, (1080, 1920)),
    ("2560x1440", False, (1920, 1080)),
])
def test_enhance_api_streams_playable_mp4_at_requested_size(ffmpeg, monkeypatch, tmp_path, size, rotate, expected):
    src = make_source(ffmpeg, tmp_path, size, audio=rotate)
    if rotate:
        rotated = tmp_path / "rotation-tag.mp4"
        ffmpeg("-display_rotation:v:0", 90, "-i", src, "-c", "copy", rotated)
        src = rotated
    point_to(monkeypatch, src)

    with TestClient(backend.app) as client:
        response = client.get("/api/convert", params={"url": POST, "h": 1080, "enhance": 1})
    assert response.status_code == 200, response.text[:250]
    assert response.headers["content-type"] == "video/mp4"
    assert "content-length" not in response.headers
    assert int(response.headers["x-wr-bytes"]) == len(response.content)
    assert response.headers["x-wr-size"] == "x".join(map(str, expected))
    assert ("Even, clearer sound" in response.headers["x-wr-steps"]) == rotate

    file = tmp_path / "received.mp4"
    file.write_bytes(response.content)
    info = backend._probe(file)
    assert (info.width, info.height) == expected
    assert info.audio == rotate
    assert 0.7 < info.duration < 1.1
    ffmpeg("-i", file, "-frames:v", 2, "-f", "null", "-")


def test_preview_renders_same_frame_shape_at_bounded_size(ffmpeg, monkeypatch, tmp_path):
    src = make_source(ffmpeg, tmp_path, "384x512")
    point_to(monkeypatch, src)
    with TestClient(backend.app) as client:
        response = client.get("/api/enhance-preview", params={"url": POST, "h": 1080, "look": "lowlight"})
    assert response.status_code == 200, response.text[:300]
    payload = response.json()
    assert payload["size"] == [1080, 1440]
    assert payload["from"] == [384, 512]
    assert payload["before"] != payload["after"]
    assert "Brightened dark parts" in payload["steps"]
    assert "Even, clearer sound" not in payload["steps"]
    sizes = []
    for field in ("before", "after"):
        file = tmp_path / (field + ".jpg")
        file.write_bytes(base64.b64decode(payload[field].split(",", 1)[1]))
        info = backend._probe(file)
        sizes.append((info.width, info.height))
    assert sizes == [(720, 960), (720, 960)]


def test_long_video_without_reported_duration_is_rejected(ffmpeg, monkeypatch, tmp_path):
    source = tmp_path / "long.mp4"
    ffmpeg("-f", "lavfi", "-i", "color=black:size=64x64:rate=2", "-t", 65, "-c:v", "libx264", "-threads", 1, source)
    point_to(monkeypatch, source)
    with TestClient(backend.app) as client:
        response = client.get("/api/convert", params={"url": POST, "enhance": 1, "h": 1080})
    assert response.status_code == 413


def test_lighter_retry_keeps_1080p_if_a_quality_filter_fails(ffmpeg, monkeypatch, tmp_path):
    point_to(monkeypatch, make_source(ffmpeg, tmp_path, "640x360"))
    plan = backend._enh_plan

    def failed_full_pass(stats, source, target, look, lite=False):
        filters, steps, size = plan(stats, source, target, look, lite)
        return (filters if lite else "unknown_filter_for_regression_test"), steps, size

    monkeypatch.setattr(backend, "_enh_plan", failed_full_pass)
    with TestClient(backend.app) as client:
        response = client.get("/api/convert", params={"url": POST, "enhance": 1, "h": 1080})
    assert response.status_code == 200
    assert response.headers["x-wr-size"] == "1920x1080"


def test_hdr_is_tone_mapped_for_standard_display(ffmpeg, monkeypatch, tmp_path):
    source = tmp_path / "hdr.mp4"
    ffmpeg("-f", "lavfi", "-i", "testsrc2=s=384x216:r=12", "-t", "0.75",
           "-c:v", "libx264", "-threads", 2, "-pix_fmt", "yuv420p10le", "-color_primaries", "bt2020",
           "-color_trc", "smpte2084", "-colorspace", "bt2020nc", source)
    assert backend._probe(source).hdr
    point_to(monkeypatch, source)
    with TestClient(backend.app) as client:
        response = client.get("/api/convert", params={"url": POST, "enhance": 1, "h": 1080})
    assert response.status_code == 200, response.text[:200]
    assert "Converted HDR for standard displays" in response.headers["x-wr-steps"]
    result = tmp_path / "sdr.mp4"
    result.write_bytes(response.content)
    assert not backend._probe(result).hdr
    ffmpeg("-i", result, "-frames:v", 1, "-f", "null", "-")


def test_streams_several_chunks_and_removes_the_temp_file(tmp_path):
    size = 5 * 1024 * 1024
    file = tmp_path / "enhanced.mp4"
    file.write_bytes(b"x" * size)
    wrapper = backend.FastAPI()

    @wrapper.get("/")
    def download():
        return backend.EnhancedDownload(file, "video.mp4", 1, [], (1920, 1080))

    with TestClient(wrapper) as client:
        response = client.get("/")
    assert int(response.headers["x-wr-bytes"]) == len(response.content) == size
    assert "content-length" not in response.headers
    assert not file.exists()
