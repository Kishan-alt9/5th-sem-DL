"""Domain-held development comparison with offline browser parity and timings."""
import json
from pathlib import Path
import subprocess
import tempfile
import time
import shutil
from contextlib import contextmanager

import numpy as np
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold

from src.paths import MODELS, METRICS
from training.compare360 import threshold
from training.phase32 import source, DEST, KINDS, SEEDS


@contextmanager
def temporary_profile():
    root = MODELS.resolve()
    tmp = Path(tempfile.mkdtemp(prefix="pv-phase32-", dir=root)).resolve()
    if tmp.parent != root or not tmp.name.startswith("pv-phase32-"):
        raise ValueError("Invalid temporary directory")
    try:
        yield tmp
    finally:
        # Windows may keep Edge databases open briefly after the browser exits.
        for attempt in range(12):
            try:
                shutil.rmtree(tmp)
                break
            except OSError:
                if attempt == 11:
                    raise
                time.sleep(1)


def evaluate(y, groups, scores):
    if not np.isfinite(scores).all() or scores.min() < 0 or scores.max() > 1:
        raise ValueError("Invalid scores")
    folds = StratifiedGroupKFold(5, shuffle=True, random_state=42)
    output = {"auc": float(roc_auc_score(y, scores))}
    for name, budget in (("review", .05), ("strong", .01)):
        warn = np.zeros(len(y), dtype=bool)
        for fit, check in folds.split(y, y, groups):
            cutoff = threshold(y[fit], scores[fit], budget)
            warn[check] = scores[check] >= cutoff
        tp, fp = int(warn[y == 1].sum()), int(warn[y == 0].sum())
        output[name] = dict(tp=tp, fp=fp, recall=float(tp / (y == 1).sum()),
                            false_alarm_rate=float(fp / (y == 0).sum()))
    return output


def payload(model, kind):
    w = [v.tolist() for v in model.get_weights()]
    if kind == "cnn":
        data = dict(embedding=w[:1], conv1d=w[1:3], conv1d_1=w[3:5], dense=w[-2:])
    else:
        data = dict(embedding=w[0], forward=w[-8:-5], backward=w[-5:-2], dense=w[-2:])
        if kind == "hybrid":
            data["conv"] = w[1:3]
    return dict(kind=kind, weights=data)


def compare():
    from tensorflow import keras
    x, y, groups = source("development")
    hosts = [row.tobytes().lstrip(b"\0").decode("ascii") for row in x]
    if max(map(len, hosts)) > 96:
        raise ValueError("Need long-host fallback")
    rows, models, predictions = [], [], []
    for key in ["installed"] + [f"{k}_{s}" for s in SEEDS for k in KINDS]:
        if key == "installed":
            path = MODELS / "phish360" / "hostname.keras"
            info = dict(kind="cnn", width=253)
        else:
            path = DEST / f"{key}.keras"
            info = json.loads((DEST / f"{key}.json").read_text())
        model = keras.models.load_model(path, compile=False)
        scores = model.predict(x[:, -info["width"]:], batch_size=128, verbose=0).ravel().astype(float)
        js = payload(model, info["kind"])
        encoded = json.dumps(js, separators=(",", ":"), allow_nan=False)
        info.update(name=key, parameters=model.count_params(), json_bytes=len(encoded),
                    **evaluate(y, groups, scores))
        print(key, info["review"], flush=True)
        rows.append(info)
        models.append(js)
        predictions.append(scores)
    script = Path(__file__).with_name("phase32_browser.cjs")
    with temporary_profile() as tmp:
        result = subprocess.run(["node", str(script), tmp], check=True, timeout=240,
                                stdout=subprocess.PIPE,
                                input=json.dumps(dict(hosts=hosts, models=models)).encode())
    for row, scores, timing in zip(rows, predictions, json.loads(result.stdout), strict=True):
        browser = np.asarray(timing.pop("scores"))
        np.testing.assert_allclose(browser, scores, atol=1e-5, rtol=0)
        row.update(max_abs_error=float(np.max(np.abs(browser - scores))), **timing)
    report = dict(development=len(y), phishing=int(y.sum()), groups=len(set(groups)),
                  max_bytes=max(map(len, hosts)), runs=rows)
    (METRICS / "phase32.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    compare()
