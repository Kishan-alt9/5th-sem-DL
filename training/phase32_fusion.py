"""Check a direct hostname substitution on the original calibration rows only."""
import json

import numpy as np
from sklearn.model_selection import StratifiedGroupKFold

from src.fusion import forward, inputs, networks
from src.paths import MODELS, METRICS
from training.phase32 import DEST, SEEDS
from training.phresh import CACHE


def impact():
    from tensorflow import keras
    with np.load(CACHE / "development.npz") as p:
        use = p["dom"].any(axis=1) | p["text"].any(axis=1)
        y, g, x, counts, words = [p[k][use] for k in ("y", "groups", "tokens", "dom", "text")]
    # Reproduce training.fusion360's group split. Discard all fitting rows.
    split = StratifiedGroupKFold(4, shuffle=True, random_state=42)
    _, val = next(split.split(y, y, g))
    counts, words, x, y = counts[val], words[val], x[val], y[val]
    page, net = networks("page360"), networks("fusion360")["page"]
    dom = forward(page["dom"], np.log1p(counts.astype(float)))
    text = forward(page["text"], words)
    candidate = min((f"hybrid_{s}" for s in SEEDS),
                    key=lambda k: json.loads((DEST / (k + ".json")).read_text())["validation_loss"])
    report = dict(rows=len(y), phishing=int(y.sum()), candidate=candidate)
    for name, path in (("installed", MODELS / "phish360" / "hostname.keras"),
                       ("candidate_swap", DEST / (candidate + ".keras"))):
        model = keras.models.load_model(path, compile=False)
        host = model.predict(x[:, -model.input_shape[1]:], verbose=0).ravel().astype(float)
        score = forward(net, inputs(host, dom, text, counts, words.any(axis=1)))
        report[name] = {}
        for key in ("review", "strong"):
            warn = score >= net[key]
            report[name][key] = dict(misses=int((~warn & (y == 1)).sum()),
                                     false_alarms=int((warn & (y == 0)).sum()))
    original = json.loads((METRICS / "fusion360.json").read_text())
    for key in ("review", "strong"):
        ref = original[key]["validation"]
        if report["installed"][key] != dict(misses=ref["fn"], false_alarms=ref["fp"]):
            raise ValueError("Original calibration did not replay")
    (METRICS / "phase32_fusion.json").write_text(json.dumps(report, indent=2) + "\n")
    print(report)


if __name__ == "__main__":
    impact()
