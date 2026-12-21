"""Compare the offline browser neural networks with the Python API."""
import json
import shutil
import subprocess

import numpy as np
import pytest

from src.fusion import FLAGS, parse_page
from src.paths import MODELS, ROOT
from src.safety import inspect_site
from training.page360 import features


@pytest.mark.skipif(not (MODELS / "browser.json").exists() or not shutil.which("node"),
                    reason="Build the extension with trained models and install Node first")
def test_browser_neural_parity():
    fixtures = []
    for host in ["example.org", "login.yahoo.com.unrelated.example", "account.bank.co.uk.other.com",
                 "www.example.co.uk", "127.0.0.1", "xn--bcher-kva.example", "portal.sample.org"]:
        for step in range(5):
            html = "<h1>Latest news and articles</h1>" + "<a href='#'>a</a>" * 30
            if step >= 2:
                html += "<form><input type=password></form>"
            if step == 4:
                html = "<button>Check</button>"
            counts, tokens = features(html.encode())
            bits = np.zeros(1024, dtype=np.uint8)
            bits[tokens] = 1
            flags = dict.fromkeys(FLAGS, False)
            flags.update(insecurePassword=step == 3, seenPassword=step >= 2)
            page = dict(counts=counts, words=np.packbits(bits, bitorder="little").tobytes().hex(), flags=flags)
            fixtures.append(["https://" + host, page if step else None])
    script = """
    import {localScan} from './extension/inference.mjs';
    import fs from 'node:fs';
    const models = JSON.parse(fs.readFileSync('./models/browser.json'));
    const cases = JSON.parse(fs.readFileSync(0,'utf8'));
    console.log(JSON.stringify(cases.map(([url,page])=>localScan(new URL(url),page,models).site)));
    """
    raw = subprocess.check_output(["node", "--input-type=module", "-e", script], cwd=ROOT,
                                  input=json.dumps(fixtures).encode())
    for (url, page), browser in zip(fixtures, json.loads(raw), strict=True):
        site = inspect_site(url, page=parse_page(json.dumps(page)) if page else None)
        for field in ["domain", "nested", "level", "title", "behavior"]:
            assert browser[field] == site[field]
        for branch in ["address", "dom", "text", "combined"]:
            assert site[branch]["state"] == browser[branch]["state"]
            for key in ("score", "learned", "behavior_floor"):
                if key in site[branch]:
                    assert browser[branch][key] == pytest.approx(site[branch][key], abs=2e-5)
