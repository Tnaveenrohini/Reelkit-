from fastapi.testclient import TestClient
from app import app


def test_android_asset_links_is_public_and_only_trusts_waverise_apk():
    site = TestClient(app, base_url="https://www.waverise.in", follow_redirects=False)
    response = site.get("/.well-known/assetlinks.json")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/json")
    assert response.json() == [{
        "relation": ["delegate_permission/common.handle_all_urls"],
        "target": {
            "namespace": "android_app",
            "package_name": "in.waverise.android",
            "sha256_cert_fingerprints": [
                "EC:98:0C:35:BB:AB:6C:1B:86:7F:60:9C:19:E4:DF:FF:48:08:0B:A3:0C:25:C1:00:1F:5B:3F:A7:DB:05:7D:0B",
            ],
        },
    }]
