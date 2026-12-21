from datetime import datetime, timezone, timedelta
from pathlib import Path

import pytest
from starlette.testclient import TestClient
from src import api, reputation, safety
from src.threat_analyzer import assess
from training.update_threats import install


def fixture(age=0):
    stamp = datetime.now(timezone.utc)-timedelta(hours=age)
    header = ("# Title: HaGeZi's Threat Intelligence Feeds - mini version\n"
              f"# Last modified: {stamp:%d %b %Y %H:%M UTC}\n# Number of entries: 1001\n")
    return (header + "reported.example\n" +
            "".join(f"blocked-{i}.example\n" for i in range(1000))).encode()


def test_feed_validation_and_boundaries(tmp_path):
    path=tmp_path/"cache"
    assert reputation.lookup("reported.example",path)["state"]=="unavailable"
    install(fixture(24),path)
    assert reputation.lookup("reported.example",path)["state"]=="stale"
    install(fixture(),path)
    for raw in [b"bad",fixture(24),fixture()[:-100]]:
        with pytest.raises(ValueError):
            install(raw,path)
    assert reputation.lookup("x.reported.example",path)["matched"]
    assert not reputation.lookup("unreported.example",path)["matched"]
    assert not reputation.lookup("reported.example.net",path)["matched"]


def test_scan_ignores_legacy_list(monkeypatch):
    monkeypatch.setattr(reputation, "lookup", lambda *_: pytest.fail("Lookup on active scan"))
    client = TestClient(api.app, base_url="http://127.0.0.1")
    def check(host):
        return client.post("/check-host", headers={"X-PhishVision-Host":host})
    assert "feed" not in check("unseen.example").json()["site"]
    assert "threat_list" not in client.get("/health").json()
    assert check("[::1]").json()["hostname"] == "::1"
    for host in ["example.org:123", "example.org?query", "example.org/"]:
        assert check(host).status_code == 400
    assert safety.inspect_site("http://unseen.example")["title"] == "Unencrypted connection"


@pytest.mark.parametrize("host,inner", [
    ("login.yahoo.com.unrelated.example", "yahoo.com"),
    ("signin.sample.co.uk.unrelated.example", "sample.co.uk"),
    ("sample.example.org", None), ("portal.bbc.co.uk", None),
    ("login.yahoo.com", None), ("example.org", None), ("127.0.0.1", None)])
def test_nested_domains(host, inner):
    assert safety.domain_parts(host)[1] == inner


def test_general_screen(monkeypatch):
    monkeypatch.setattr(safety, "visual_signal", lambda image:dict(state="elevated"))
    monkeypatch.setattr(safety, "hostname_signal", lambda host:dict(state="unavailable"))
    url = "https://unseen.example"
    assert safety.inspect_site(url,object(),assess(url,None))["title"]=="Review this page"
    assert safety.inspect_site(url,object(),assess(url,"paypal"))["title"]=="Possible impersonation"


def test_real_screen():
    from src.preprocessing import decode_screenshot
    demo=Path("data/processed/demo/uncertain.png")
    if not (demo.exists() and Path("models/screen.keras").exists() and Path("models/phish360/visual.keras").exists()):
        pytest.skip("Requires local artifacts")
    check=safety.inspect_site("https://unseen.example",decode_screenshot(demo.read_bytes()))
    assert 0 <= check["visual"]["score"] <= 1


def test_domain_only_dashboard():
    from streamlit.testing.v1 import AppTest
    page=AppTest.from_file(Path("app.py").resolve(),default_timeout=60).run()
    page.text_input[0].set_value("https://unseen.example").run()
    page.button[0].click().run()
    assert not page.exception
    assert any("Domain only" in c.value for c in page.caption)
