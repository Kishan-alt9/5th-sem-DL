from pathlib import Path

import pytest
from starlette.testclient import TestClient

from src import api

client = TestClient(api.app, base_url="http://127.0.0.1:8000")


def test_frontend_allowlist(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "UI", tmp_path)
    assert client.get("/").status_code == 503
    (tmp_path / "index.html").write_text("<div>React</div>")
    response = client.get("/")
    assert response.status_code == 200
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
    assert client.get("/models/metadata.json").status_code == 404
    assert client.get("/src/api.py").status_code == 404
    assert client.get("/metrics").json()["screen"]["test"] > 0


def test_same_origin_dashboard_only():
    headers = {"X-PhishVision-Host": "example.org"}
    for origin, expected in [("http://127.0.0.1:8000", 200), ("http://127.0.0.1:8501", 403),
                             ("https://example.org", 403), ("null", 403)]:
        response = client.post("/check-host", headers={**headers, "Origin": origin})
        assert response.status_code == expected


def test_optional_explanation():
    path = Path("data/processed/demo/paypal.png")
    if not path.exists() or not Path("models/brand.keras").exists():
        pytest.skip("Requires trained classifier and local demo")
    headers = {"X-PhishVision-Host": "www.paypal.com", "Content-Type": "image/png"}
    data = path.read_bytes()
    assert client.post("/analyze", headers=headers, content=data).json()["overlay"] is None
    headers["X-PhishVision-Explain"] = "1"
    assert client.post("/analyze", headers=headers, content=data).json()["overlay"].startswith("/9j/")
