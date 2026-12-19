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


def test_reputation_wins(monkeypatch,tmp_path):
    path=tmp_path/"cache"
    install(fixture(),path)
    monkeypatch.setattr(reputation,"FEED",path)
    client=TestClient(api.app,base_url="http://127.0.0.1")
    def check(host):
        return client.post("/check-host",headers={"X-PhishVision-Host":host})
    assert check("unseen.example").json()["site"]["title"]=="No list match"
    assert check("x.reported.example").json()["site"]["level"]=="alert"
    assert check("[::1]").json()["hostname"]=="::1"
    assert check("example.org:123").status_code==400
    assert check("example.org?query").status_code==400
    assert check("example.org/").status_code==400
    assert safety.inspect_site("http://unseen.example")["title"]=="Unencrypted connection"


def test_general_screen(monkeypatch):
    monkeypatch.setattr(safety,"page_signal",lambda image:dict(state="elevated"))
    url="https://unseen.example"
    assert safety.inspect_site(url,object(),assess(url,None))["title"]=="Review this page"
    assert safety.inspect_site(url,object(),assess(url,"paypal"))["title"]=="Possible impersonation"
    monkeypatch.setattr(safety,"page_signal",lambda image:dict(state="review"))
    assert safety.inspect_site(url,object(),assess(url,None))["title"]=="Check the address"


def test_real_screen():
    from src.preprocessing import decode_screenshot
    demo=Path("data/processed/demo/uncertain.png")
    if not (demo.exists() and Path("models/screen.keras").exists()):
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
