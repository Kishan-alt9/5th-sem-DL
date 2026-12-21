import numpy as np
from src.references import match
from src.threat_analyzer import assess


def test_hint_requires_strong_extra_brand():
    bank = np.eye(3), np.eye(3), np.array(["dhl", "paypal", "other"]), .35
    assert match(np.array([1,0,0]), bank, ["paypal"]) == "dhl"
    for vector in ([0,1,0], [0,0,1], [0,0,0], [-1,0,0], [np.nan,0,0]):
        assert match(np.array(vector), bank, ["paypal"]) is None
    assert assess("https://example.org", "dhl").decision == "Unable to verify"


def test_hint_cannot_trigger_mismatch(monkeypatch):
    from src import api
    from src.brand_classifier import Prediction
    from src import brand_classifier
    import json
    monkeypatch.setattr(api, "decode_screenshot", lambda raw: object())
    monkeypatch.setattr(api, "expanded", lambda: (_ for _ in ()).throw(FileNotFoundError()))
    monkeypatch.setattr(api, "classifier", lambda: (None, ["paypal"], .91))
    monkeypatch.setattr(brand_classifier, "predict", lambda *args: Prediction(None, .4))
    monkeypatch.setattr(api, "suggest", lambda *args: "dhl")
    monkeypatch.setattr(api, "inspect_site", lambda url, image, report, page: report.decision)
    data = json.loads(api.infer(b"", "https://example.org").body)
    assert data["visual_hint"] == "dhl" and data["brand"] is None
    assert data["site"] == "Unable to verify"
