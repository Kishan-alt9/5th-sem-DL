import json
import subprocess
import numpy as np
import pytest
from src.paths import MODELS
from src import page_models
from training.page360 import features


def test_extraction_ignores_input_and_script():
    raw = b'<form><h1>Verify account</h1><input type=password value="private"><script>bad()</script></form>'
    counts,tokens = features(raw)
    assert counts[:3] == [1,1,1]
    assert tokens == features(raw.replace(b'private', b'other').replace(b'bad',b'else'))[1]
    assert len(tokens)==2


def test_no_model_no_score(monkeypatch):
    def missing(*args):
        raise FileNotFoundError
    monkeypatch.setattr(page_models,"_load",missing)
    assert page_models.hostname_signal("demo.example")=={"state":"unavailable"}


def test_browser_scores_match_numpy():
    import shutil
    path = MODELS/"page360.json"
    if not path.exists() or not shutil.which("node"):
        pytest.skip("Requires fitted weights and Node")
    models = json.loads(path.read_text())
    script = """
    import {pageScores} from './training/page_scores.mjs';
    import fs from 'node:fs';
    const models=JSON.parse(fs.readFileSync('models/page360.json'));
    const counts=[1,3,1,1,0,3,8,1,2,0];
    const scores=pageScores({counts,tokens:[33,1023]},models);
    console.log(JSON.stringify(scores));
    """
    actual = json.loads(subprocess.check_output(["node","--input-type=module","-e",script]))
    for key,model in models.items():
        x = np.log1p([1,3,1,1,0,3,8,1,2,0]) if key=="dom" else np.isin(np.arange(1024),[33,1023])
        for layer in model["layers"]:
            x = x @ np.asarray(layer["w"]) + layer["b"]
            if len(x)>1: x=np.maximum(x,0)
        assert abs(actual[key+"_model"]["score"] - 1/(1+np.exp(-x[0]))) < 1e-10
