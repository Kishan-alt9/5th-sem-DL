import json
from pathlib import Path

import numpy as np
import pytest
from starlette.testclient import TestClient
from src import api, fusion, safety
from training.page360 import features
from training.brands360 import vocabulary, evaluate

client = TestClient(api.app, base_url="http://127.0.0.1")
trained = pytest.mark.skipif(not all(Path("models", f).is_file() for f in (
    "fusion360.json", "page360.json", "phish360/hostname.keras")), reason="Local neural weights required")


def summary(html=b"<h1>Account access</h1><form><input type=password></form>", **flags):
    counts, tokens = features(html)
    bits = np.zeros(1024, dtype=np.uint8)
    bits[tokens] = 1
    return dict(counts=counts, words=np.packbits(bits, bitorder="little").tobytes().hex(),
                flags={**dict.fromkeys(fusion.FLAGS, False), **flags})


def post(data, host="portal.sample.org"):
    return client.post("/check-host", headers={"X-PhishVision-Host":host,
                       "X-PhishVision-Page":json.dumps(data)})


@pytest.mark.parametrize("bad", [dict(counts=[0]*9), dict(counts=[31]*10), dict(counts=[False]*10),
                                 dict(words="x"*256), dict(words="14"), dict(flags={}), dict(raw="text")])
def test_invalid_features(bad):
    assert post({**summary(), **bad}).status_code == 400


def test_missing_weights_abstain(monkeypatch, tmp_path):
    monkeypatch.setattr(fusion, "MODELS", tmp_path)
    site = post(summary()).json()["site"]
    assert site["combined"]["state"] == "unavailable" and site["level"] != "neutral"
    assert post(summary(insecurePassword=True)).json()["site"]["level"] == "alert"


@trained
def test_real_networks_and_missing_inputs(monkeypatch):
    monkeypatch.setattr(api, "classifier", lambda: pytest.fail("No image expected"))
    page = post(summary()).json()
    assert "brand" not in page
    site = page["site"]
    for key in ("address", "dom", "text", "combined"):
        assert 0 <= site[key]["score"] <= 1
    assert site["combined"]["model"] == "page"
    assert str(summary()["words"]) not in json.dumps(site)
    links = post(summary(b"<a href='#'>link</a>" * 30)).json()["site"]
    assert links["text"]["state"] == "no features"
    assert links["combined"]["score"] != site["combined"]["score"]
    empty = post(summary(b"")).json()["site"]
    assert empty["combined"]["state"] == "unavailable" and empty["level"] != "neutral"


@trained
def test_behavior_can_raise_verdict():
    data = summary(b"<h1>Reports</h1>" + b"<a href='#'>link</a>"*30)
    base = post(data).json()["site"]
    data["flags"]["seenPassword"] = True
    observed = post(data).json()["site"]
    assert observed["combined"]["learned"] != base["combined"]["learned"]
    data["flags"].update(externalPassword=True, targetChanged=True)
    site = post(data).json()["site"]
    assert site["level"] == "alert"
    assert site["combined"]["score"] >= site["combined"]["threshold"]
    assert site["combined"]["learned"] == observed["combined"]["learned"]


def test_domain_warning_needs_no_brand_or_models(monkeypatch):
    monkeypatch.setattr(safety, "hostname_signal", lambda h: {"state":"unavailable"})
    site = safety.inspect_site("https://login.sample.org.unrelated.example")
    assert site["title"] == "Misleading address" and site["nested"] == "sample.org"


def test_vocabulary_and_abstention():
    names = np.array(["google"]*15 + ["phish"]*30 + ["apple"]*16)
    assert vocabulary(names, np.arange(46)) == ["google"]
    result = evaluate(np.array([[.97,.03],[.55,.45],[.11,.89]]), np.array(["apple","google",""]),
                      ["apple","google"], .9)
    assert result["shown"] == result["correct"] == 1 and result["other_shown"] == 0
