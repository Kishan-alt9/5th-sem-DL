from io import BytesIO

import numpy as np
from PIL import Image
import pytest
from streamlit.testing.v1 import AppTest

from src import paths
from src.brand_classifier import load_classifier, predict
from src.domain_verifier import reviewed_hosts


def screenshot(image):
    stream = BytesIO()
    image.save(stream, "PNG")
    return stream.getvalue()


def app():
    page = AppTest.from_file(str(paths.ROOT / "app.py"), default_timeout=90).run()
    assert not page.exception
    return page


def submit(page, raw, url):
    page.get("file_uploader")[0].upload("sample.png", raw, "image/png")
    page.text_input[0].set_value(url)
    page.button[0].click().run()
    assert not page.exception


def test_tabs_missing_and_invalid():
    page = app()
    assert [tab.label for tab in page.tabs] == ["Website Scanner", "Model Performance", "About Project"]
    page.button[0].click().run()
    assert any("Insufficient information" in m.value for m in page.warning)
    submit(page, b"broken", "https://unrelated.example")
    assert any("Invalid input" in m.value for m in page.error)
    submit(page, screenshot(Image.new("RGB", (60, 30))), "not a URL")
    assert any("Invalid input" in m.value for m in page.error)


def test_missing_and_corrupt_model(monkeypatch, tmp_path):
    monkeypatch.setattr(paths, "MODELS", tmp_path)
    image = screenshot(Image.new("RGB", (60, 30)))
    page = app()
    submit(page, image, "https://unrelated.example")
    assert any("model not trained" in m.value for m in page.warning)
    (tmp_path / "brand.keras").write_bytes(b"invalid")
    (tmp_path / "metadata.json").write_text("not json")
    page = app()
    submit(page, image, "https://unrelated.example")
    assert any("could not run" in m.value for m in page.warning)


@pytest.mark.skipif(not (paths.MODELS / "brand.keras").exists() or
                    not (paths.DATA / "validation.npz").exists(), reason="Needs trained artifacts")
def test_real_upload_and_model_reload():
    classifier = load_classifier()
    with np.load(paths.DATA / "validation.npz") as validation:
        for pixels in validation["x"]:
            image = Image.fromarray(pixels)
            prediction = predict(image, classifier)
            if prediction.brand:
                break
        else:
            pytest.fail("No validation image accepted by the saved classifier")
    page = app()
    page.checkbox[0].check()
    host = reviewed_hosts(prediction.brand)[0]
    submit(page, screenshot(image), "https://" + host)
    assert any("No mismatch detected" in m.value for m in page.info)
    assert any("Warm regions" in c.value for c in page.caption)
    page.text_input[0].set_value("https://unrelated.example").run()
    assert not any("No mismatch detected" in m.value for m in page.info)
    page.button[0].click().run()
    assert not page.exception
    assert any("Possible impersonation" in m.value for m in page.error)


@pytest.mark.skipif(not (paths.DATA / "demo" / "uncertain.png").exists(),
                    reason="Requires exported validation examples")
def test_demo_abstention_and_labeled_example():
    page = app()
    samples = paths.DATA / "demo"
    submit(page, (samples / "uncertain.png").read_bytes(), "https://unrelated.example")
    assert any("Unable to verify" in m.value for m in page.warning)
    assert page.metric[0].value == "Unknown"
    submit(page, (samples / "paypal.png").read_bytes(), "https://www.paypal.com/")
    assert page.metric[0].value == "PayPal"
    assert any("No mismatch detected" in m.value for m in page.info)
    page.text_input[0].set_value("https://www.paypal.com.unrelated.example/").run()
    page.button[0].click().run()
    assert any("Possible impersonation" in m.value for m in page.error)
    assert not page.exception
