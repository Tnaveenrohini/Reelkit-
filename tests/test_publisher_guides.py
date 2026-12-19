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
