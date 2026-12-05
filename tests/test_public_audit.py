"""Regression checks for guide semantics, contact labels, and the local-only preview routes."""
import re

from fastapi.testclient import TestClient

import app
from wr_store import STORE, _Memory


def client(monkeypatch):
    monkeypatch.setattr(STORE, "r", _Memory())
    monkeypatch.setattr(STORE, "kind", "memory")
    monkeypatch.setattr(STORE, "_cache", {})
    return TestClient(app.app)


def test_safe_zone_language_alternates_sitemap_and_assets(monkeypatch):
    c = client(monkeypatch)
    paths = {"en": "/reel-safe-zone", "te": "/te/reel-safe-zone"}
    STORE.hset("management", "announcement", {"enabled": True, "text": "Safety notice", "start": 0, "end": 0})
    STORE.hset("management", "notice_theme", {"name": "blue"})
    for lang, path in paths.items():
        r = c.get(path)
        assert r.status_code == 200
        assert f'<html lang="{lang}">' in r.text
        assert f'<link rel="canonical" href="http://testserver{path}">' in r.text
        assert '<aside id="site-notice" class="site-notice" role="status" style=' in r.text
        assert '#eaf3ff' in r.text.lower() and 'Safety notice' in r.text
        for locale, other in paths.items():
            assert f'hreflang="{locale}" href="http://testserver{other}"' in r.text
        assert "{{" not in r.text
        assert re.search(r'<h1[\s>]', r.text)
        assert c.head(path).status_code == 200
        assert c.get(path + "/", follow_redirects=False).headers["location"] == path
        for css_or_js in ("/reel-safe-zone.css", "/reel-safe-zone.js"):
            assert css_or_js in r.text and c.get(css_or_js).status_code == 200
    sitemap = c.get("/sitemap.xml")
    assert all(f"<loc>http://testserver{path}</loc>" in sitemap.text for path in paths.values())


def test_managed_telugu_guide_declares_language_and_section_targets(monkeypatch):
    c = client(monkeypatch)
    slug = "sample-telugu"
    STORE.hset("managed_guides", slug, {"live": {
        "slug": slug, "title": "తెలుగు వార్త", "desc": "తెలుగులో వివరాలు",
        "lead": "ఈ కొత్త టెక్నాలజీ వార్త గురించి తెలుగులో చదవండి.",
        "cat": "photos", "tool": "video",
        "sections": [{"heading": "వివరాలు", "body": "Look <here>."}],
    }})
    body = c.get(f"/guides/{slug}").text
    assert '<article class="page gpage" data-page="guide" lang="te">' in body
    assert '"inLanguage": "te"' in body
    assert '<a href="#section-1">' in body
    assert '<h2 id="section-1" tabindex="-1">' in body
    assert "Look &lt;here&gt;." in body
    assert 'data-page="guide" lang="en"' in c.get("/guides/resize-photo-20-50-kb-exam-forms").text


def test_contact_has_persistent_labels_and_input_instructions(monkeypatch):
    c = client(monkeypatch)
    html = c.get("/contact").text
    assert 'data-page="contact" lang="en"' in html
    for key in ("ctopic", "cmsg", "cname", "creply"):
        assert f'<label for="{key}">' in html and f'id="{key}"' in html
    assert 'aria-describedby="cmsg-help" required' in html


def test_public_favicons_and_install_icons_are_available(monkeypatch):
    c = client(monkeypatch)
    icons = None
    for path in ("/", "/te", "/contact"):
        page = c.get(path)
        assert page.status_code == 200
        paths = set(re.findall(r'<link rel="(?:icon|apple-touch-icon)"[^>]+href="([^"]+)"', page.text))
        assert paths
        if icons is None:
            icons = paths
        assert paths == icons
    manifest = c.get("/manifest.json").json()
    assert {i["sizes"] for i in manifest["icons"] if i["purpose"] == "any"} >= {"192x192", "512x512"}
    icons.update(i["src"] for i in manifest["icons"])
    icons.update(i["src"] for shortcut in manifest["shortcuts"] for i in shortcut["icons"])
    for path in icons:
        r = c.get(path)
        assert r.status_code == 200, path
        assert r.headers["content-type"].startswith("image/"), path


def test_android_ringtone_guide_is_public_and_links_to_the_tool(monkeypatch):
    c = client(monkeypatch)
    path = "/guides/make-ringtone-from-video-android"
    guide = c.get(path)
    assert guide.status_code == 200
    assert f'<link rel="canonical" href="http://testserver{path}">' in guide.text
    assert '<h1>Make a Ringtone From a Video on Android</h1>' in guide.text
    assert 'href="/reel-to-ringtone">Open Reel to Ringtone' in guide.text
    assert 'href="#set-android-ringtone"' in guide.text
    assert 'support.google.com/files/answer/10018943' in guide.text
    assert f'<loc>http://testserver{path}</loc>' in c.get("/sitemap.xml").text
    assert f'href="{path}"' in c.get("/guides").text


def test_ringtone_tool_links_to_android_guide_on_direct_navigation(monkeypatch):
    c = client(monkeypatch)
    guide = "/guides/make-ringtone-from-video-android"
    for prefix in ("", "/te", "/hi", "/ta"):
        page = c.get(prefix + "/reel-to-ringtone")
        assert page.status_code == 200
        assert f'id="ringtone-android-guide"><a href="{guide}"' in page.text
        assert page.text.index('id="ringtone-android-guide"') < page.text.index('id="out"')
    for path in ("/", "/video-to-mp3"):
        assert 'id="ringtone-android-guide" hidden' in c.get(path).text
    assert c.get(guide).status_code == 200
