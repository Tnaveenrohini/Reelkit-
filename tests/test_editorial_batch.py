"""The original December editorial batch must stay discoverable and usable."""
import html
import re
from xml.etree import ElementTree
from fastapi.testclient import TestClient
from app import app
from wr_guides_batch import GUIDES

def test_editorial_batch_has_thirty_distinct_complete_guides():
    assert len(GUIDES) == 30
    assert len({g["slug"] for g in GUIDES}) == 30
    assert len({g["thumbnail"] for g in GUIDES}) == 30
    assert len({g["title"] for g in GUIDES}) == 30
    for g in GUIDES:
        content = g["lead"] + " " + " ".join(x[2] for x in g["sections"])
        text = html.unescape(re.sub(r"<[^>]*>", " ", content))
        assert sum(any(ch.isalnum() for ch in word) for word in text.split()) >= 1000, g["slug"]
        assert len(g["sections"]) >= 5
        assert all(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", section[0]) for section in g["sections"])
        assert not re.search(r"<(?:script|iframe|object|embed|style)\b", content, re.I)

def test_editorial_batch_public_pages_and_individual_images():
    client = TestClient(app)
    index = client.get("/guides").text
    sm = client.get("/sitemap.xml").text
    for g in GUIDES:
        path = "/guides/" + g["slug"]
        assert path in index and path + "</loc>" in sm
        response = client.get(path)
        assert response.status_code == 200, path
        assert g["thumbnail"] in response.text and g["thumbnail"] in index
        assert re.search(r'<meta name="robots" content="index, follow',response.text)
        assert f'<link rel="canonical" href="http://testserver{path}">' in response.text
        assert len(re.findall(r"<h1[\s>]", response.text)) == 1
        image = client.get(g["thumbnail"])
        assert image.status_code == 200 and "image/svg+xml" in image.headers["content-type"]
        assert ElementTree.fromstring(image.content).tag.endswith("svg")
        assert client.get(g["tool"][1]).status_code == 200
