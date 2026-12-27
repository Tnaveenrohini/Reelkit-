from fastapi.testclient import TestClient

from app import app


def test_original_reel_guides_and_diagram_are_discoverable():
    client = TestClient(app)
    home = client.get("/").text
    index = client.get("/guides").text
    sitemap = client.get("/sitemap.xml").text
    for slug, phrase in (("animate-a-reel-title-on-android", "0.80 s"),
                         ("check-reel-caption-placement", "widest line")):
        path = f"/guides/{slug}"
        assert path in home and path in index and path + "</loc>" in sitemap
        page = client.get(path)
        assert page.status_code == 200 and phrase.lower() in page.text.lower()
    diagram = client.get("/reel-caption-layout.svg")
    assert diagram.status_code == 200 and "image/svg+xml" in diagram.headers["content-type"]


def test_long_status_guide_has_accurate_example_and_thumbnail():
    from html import unescape
    import re
    import wr_guides as guides

    slug = "long-video-whatsapp-status"
    guide = guides.get_guide(slug)
    words = re.sub(r"<[^>]+>", " ", guide["lead"] + " " + " ".join(
        section[2] for section in guide["sections"]
    )).split()
    assert len(words) >= 1000
    client = TestClient(app)
    path = f"/guides/{slug}"
    page = client.get(path)
    assert page.status_code == 200
    text = unescape(page.text)
    assert "<title>How to Post a Long Video on WhatsApp Status in Parts – WaveRise Guides</title>" in text
    for phrase in ("0:00 to 0:30", "0:30 to 1:00", "1:00 to 1:15",
                   "it is not the gallery-file trimmer", "does not publish Status items",
                   "2026-12-25", guide["thumbnail_alt"]):
        assert phrase in text
    assert path + "</loc>" in client.get("/sitemap.xml").text
    assert guide["thumbnail"] in client.get("/guides").text
    thumbnail = client.get(guide["thumbnail"])
    assert thumbnail.status_code == 200
    assert "image/svg+xml" in thumbnail.headers["content-type"]


def test_exam_photo_guide_addresses_minimum_dimensions_and_live_capture():
    from html import unescape
    import re
    import wr_guides as guides
    slug = "resize-photo-20-50-kb-exam-forms"
    guide = guides.get_guide(slug)
    words = re.sub(r"<[^>]+>", " ", guide["lead"] + " " + " ".join(
        section[2] for section in guide["sections"]
    )).split()
    assert len(words) >= 1000
    client = TestClient(app)
    path = f"/guides/{slug}"
    page = client.get(path)
    assert page.status_code == 200
    text = unescape(page.text)
    for phrase in ("Type my own", "Smallest size (KB)", "Make it fit", "200 × 230 px",
                   "live camera capture", "32.4 KB", "2026-12-26", guide["thumbnail_alt"]):
        assert phrase in text
    assert path + "</loc>" in client.get("/sitemap.xml").text
    assert guide["thumbnail"] in client.get("/guides").text
    image = client.get(guide["thumbnail"])
    assert image.status_code == 200 and "image/svg+xml" in image.headers["content-type"]


def test_motion_studio_guide_has_a_complete_workflow_and_matching_cover():
    import re
    from html import unescape
    from xml.etree import ElementTree
    import wr_guides as guides

    slug = "animate-a-reel-title-on-android"
    guide = guides.get_guide(slug)
    text = unescape(re.sub(r"<[^>]+>", " ", guide["lead"] + " ".join(x[2] for x in guide["sections"])))
    assert len(text.split()) >= 1000
    client = TestClient(app)
    path = f"/guides/{slug}"
    page = client.get(path)
    assert page.status_code == 200
    for phrase in ("0.00 s", "0.80 s", "Opacity %", "Set keyframe", "Reel Safe Zone", "2026-12-27"):
        assert phrase in page.text
    assert path + "</loc>" in client.get("/sitemap.xml").text
    assert guide["thumbnail"] in client.get("/guides").text
    image = client.get(guide["thumbnail"])
    assert image.status_code == 200 and "image/svg+xml" in image.headers["content-type"]
    assert ElementTree.fromstring(image.content).tag.endswith("svg")
