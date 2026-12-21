"""Train the browser fusion head on frozen, out-of-training-sample branch scores."""
import json

import numpy as np
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.neural_network import MLPClassifier
from threadpoolctl import threadpool_limits

from src.fusion import FEATURES, forward, inputs, networks
from src.paths import MODELS, METRICS
from training.compare360 import SEED, load, predict, threshold
from training.features360 import ROOT, stamp
from training.phish360 import metrics


def train():
    y, tokens, (_, dev, test), _ = load()
    with np.load(ROOT / "pages.npz") as pages, np.load(ROOT / "hosts.npz") as hosts:
        if pages["stamp"] != stamp():
            raise ValueError("Refresh the page feature cache")
        counts, words, groups = pages["dom"], pages["text"], hosts["groups"]
    models = networks("page360")
    with threadpool_limits(1):
        dom = forward(models["dom"], np.log1p(counts.astype(float)))
        text = forward(models["text"], words)
    host = predict("hostname", tokens)
    x = inputs(host, dom, text, counts, words.any(axis=1))
    # The base models were fitted on 5,592 other rows. Their early stopping
    # and previous calibration used development data. Keep official test untouched.
    available = (x[:, 3] + x[:, 4]) > 0
    dev, test = dev[available[dev]], test[available[test]]
    split = StratifiedGroupKFold(n_splits=4, shuffle=True, random_state=SEED)
    a, b = next(split.split(dev, y[dev], groups[dev]))
    fit, val = dev[a], dev[b]
    if not set(groups[fit]).isdisjoint(groups[val]):
        raise ValueError("Overlapping domains")
    model = MLPClassifier(hidden_layer_sizes=(12, 6), solver="lbfgs", alpha=1.,
                          random_state=SEED, max_iter=1000)
    with threadpool_limits(1):
        # A legitimate page may have no usable heading. Mask the text branch
        # on a copy of each training example so absence alone is less predictive.
        masked = x[fit].copy()
        masked[:, [2, 4]] = 0
        model.fit(np.vstack((x[fit], masked)), np.tile(y[fit], 2))
        scores = model.predict_proba(x)[:, 1]
    net = dict(features=list(FEATURES), layers=[
        dict(w=w.tolist(), b=bias.tolist()) for w, bias in zip(model.coefs_, model.intercepts_)])
    report = dict(seed=SEED, train=len(fit), validation=len(val), test=len(test),
                  features=list(FEATURES), architecture=[len(FEATURES), 12, 6, 1])
    for name, limit in (("review", .05), ("strong", .01)):
        cutoff = threshold(y[val], scores[val], limit)
        net[name] = cutoff
        report[name] = dict(cutoff=cutoff, validation=metrics(y[val], scores[val], cutoff),
                            test=metrics(y[test], scores[test], cutoff))
    (MODELS / "fusion360.json").write_text(json.dumps({"page": net}, separators=(",", ":")))
    np.testing.assert_allclose(forward(networks("fusion360")["page"], x), scores, atol=1e-10)
    (METRICS / "fusion360.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    train()
