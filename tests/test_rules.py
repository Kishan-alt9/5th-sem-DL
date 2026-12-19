from io import BytesIO
import json
import socket

import numpy as np
from PIL import Image
import pytest

from src.brand_classifier import interpret
from src.domain_verifier import parse_hostname, reviewed_hosts
from src.preprocessing import MAX_BYTES, decode_screenshot, model_input, resize
from src.threat_analyzer import assess


@pytest.mark.parametrize("url", [
    "https://LOGIN.LIVE.COM.:443/path?q=elsewhere.example",
    "http://login.microsoftonline.com", "https://login.live.com/#unrelated.example"
])
def test_exact_match(url, monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a: pytest.fail("Unexpected network lookup"))
    report = assess(url, "microsoft")
    assert report.decision == "No mismatch detected"
    assert report.reason and report.hostname in report.expected


@pytest.mark.parametrize("url", [
    "https://login.live.com.unrelated.example/", "https://unrelated.example/login.live.com",
    "https://unrelated.example?q=login.live.com", "https://notlogin.live.com",
    "https://lоgin.live.com", "https://login-live.example", "https://[::1]:443",
    "https://192.0.2.1", "https://www.paypal.com",
])
def test_unlisted(url):
    assert assess(url, "microsoft").decision == "Possible impersonation"


@pytest.mark.parametrize("url", [
    "", "not a URL", "//example.org", "http:///login", "ftp://example.org",
    "https://user:secret@example.org", "https://@example.org", "https://bad..example",
    "https://a.example:99999", "https://a.example:", "https://bad_host.example",
    "http://[::1", "https://[::1]extra", "https://-example.org", "https://a.example:abc",
    "https://a.example\\@login.live.com", "https://a.example\n", "https://a.example/%xz",
    "https://%65xample.org", "http://127.1", "https://0x7f000001", "https://999.1.2.3",
])
def test_invalid(url):
    result = assess(url, "microsoft")
    assert result.decision == "Invalid input" and result.reason


def test_idna():
    assert parse_hostname("https://bücher.example") == "xn--bcher-kva.example"


def test_missing_or_invalid_configuration(tmp_path):
    path = tmp_path / "config.json"
    assert assess("https://example.org", "paypal", config=path).decision == "Unable to verify"
    for content in ["{", "[]", json.dumps({"paypal": {"hosts": "example.org"}}),
                    json.dumps({"paypal": {"hosts": ["*.example.org"]}})]:
        path.write_text(content)
        assert not reviewed_hosts("paypal", path)
    for brand in (None, "other"):
        assert assess("https://www.paypal.com", brand).decision == "Unable to verify"


@pytest.mark.parametrize("fmt", ["JPEG", "PNG"])
def test_preprocessing(fmt):
    stream = BytesIO()
    Image.new("RGB", (45, 36), "white").save(stream, fmt)
    image = decode_screenshot(stream.getvalue())
    pixels = resize(image)
    assert pixels.shape == (224, 224, 3)
    assert np.allclose(model_input(pixels), 1)
    assert np.allclose(model_input(np.zeros_like(pixels)), -1)


def test_invalid_images(monkeypatch):
    stream = BytesIO()
    Image.new("RGB", (10, 12)).save(stream, "GIF")
    for raw in (b"", b"not an image", stream.getvalue(), b"x" * (MAX_BYTES + 1)):
        with pytest.raises(ValueError):
            decode_screenshot(raw)
    monkeypatch.setattr("src.preprocessing.MAX_PIXELS", 20)
    stream = BytesIO()
    Image.new("RGB", (10, 12)).save(stream, "PNG")
    with pytest.raises(ValueError):
        decode_screenshot(stream.getvalue())


def test_threshold_and_bad_outputs():
    # Handwritten unit-test inputs only. These are never reported as predictions.
    assert interpret([.55, .45], ["a", "b"], .8).brand is None
    assert interpret([.2, .8], ["a", "b"], .8).brand == "b"
    for values in ([float("nan"), 1], [.9], [1, 1]):
        with pytest.raises(ValueError):
            interpret(values, ["a", "b"], .8)
