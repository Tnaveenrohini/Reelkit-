from pathlib import Path
import re
from fastapi.testclient import TestClient
from app import app


def test_featured_promo_uses_supported_tools_and_lazy_images():
    client = TestClient(app)
    page = client.get("/").text
    assert '<section id="home2" class="h2" aria-labelledby="h2t">' in page
    section = re.search(r'<section class="wr-featured-promo".*?</section>', page, re.S).group()
    for name in ("reels", "photos", "videos"):
        response = client.get(f"/promo/{name}.webp")
        assert response.status_code == 200
        assert response.content[:4] == b"RIFF" and response.content[8:12] == b"WEBP"
        assert len(response.content) < 250_000
    for path in ("instagram-reels-downloader", "instagram-photo-downloader", "instagram-video-downloader"):
        assert f'href="/{path}"' in section
        assert client.get(f"/{path}").status_code == 200
    assert section.count('loading="lazy"') == 3
    assert "Instagram Stories are not supported" in section
    assert 'href="/instagram-story' not in section
    assert '<section id="home2" class="h2" hidden' in client.get("/instagram-reels-downloader").text
    assert client.get("/featured-promo.css").status_code == 200
