from fastapi.testclient import TestClient

from app import app


def test_editor_and_assets():
    client = TestClient(app)
    editor = client.get("/motion-studio")
    assert editor.status_code == 200
    assert "Motion Studio" in editor.text
    assert 'id="motion-preset"' in editor.text
    assert 'id="motion-add"' in editor.text
    assert 'id="duplicate"' in editor.text
    assert 'id="playhead-time"' in editor.text
    assert 'id="nudge-back"' in editor.text
    assert 'id="nudge-forward"' in editor.text
    assert 'media-src blob:' in editor.headers["content-security-policy"]
    assert 'img-src blob:' in editor.headers["content-security-policy"]
    assert client.head("/motion-studio").status_code == 200
    assert client.get("/motion-studio.js").status_code == 200
    assert client.get("/motion-studio.css").status_code == 200
    home = client.get("/")
    assert home.status_code == 200
    assert home.text.count('href="/motion-studio"') == 4
