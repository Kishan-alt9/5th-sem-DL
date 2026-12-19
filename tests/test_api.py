from pathlib import Path
import pytest
from starlette.testclient import TestClient
from src import api

client = TestClient(api.app, base_url="http://127.0.0.1")
def scan(data, host="www.paypal.com", **headers):
    return client.post("/analyze", content=data, headers={
        "Content-Type":"image/png", "X-PhishVision-Host":host, **headers})

def test_input():
    assert client.get("/health").status_code == 200
    assert scan(b"bad").status_code == 400
    assert scan(b"", "x.example/path").status_code == 400
    assert scan(b"", Origin="https://other.example").status_code == 403
    assert scan(b"x"*(api.MAX_BYTES+1)).status_code == 413

def test_real_model():
    demo = Path("data/processed/demo")
    if not (demo/"paypal.png").exists() or not Path("models/brand.keras").exists():
        pytest.skip("Requires local model and demos")
    data = (demo/"paypal.png").read_bytes()
    assert scan(data).json()["decision"] == "No mismatch detected"
    assert scan(data,"unrelated.example").json()["decision"] == "Possible impersonation"
    assert scan((demo/"uncertain.png").read_bytes()).json()["decision"] == "Unable to verify"

def test_abstention_keeps_hostname_separate():
    sample = Path("data/processed/demo/uncertain.png")
    if not sample.exists() or not Path("models/brand.keras").exists():
        pytest.skip("Local demo required")
    data = sample.read_bytes()
    for host, match in [("login.live.com",True),("login.live.com.example",False)]:
        r = scan(data,host).json()
        assert r["brand"] is None and r["confidence"] < r["threshold"]
        assert len(r["candidates"]) == 3
        assert r["host_checks"]["microsoft"]["match"] is match
