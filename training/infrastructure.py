"""Learn a limited infrastructure proxy from the local Phish360 hostname cache."""
import json
import subprocess
from pathlib import Path

import numpy as np
import tldextract
from sklearn.neural_network import MLPClassifier
from sklearn.metrics import roc_auc_score
from threadpoolctl import threadpool_limits
from training.compare360 import SEED, load, threshold
from training.phish360 import metrics
from src.paths import METRICS

FEATURES = ["private_suffix", "embedded_domain", "idn", "subdomain_depth",
            "www", "suffix_depth", "tld_length", "registrant_length",
            "digit_fraction", "hyphen", "longest_prefix"]


def train():
    y, tokens, (fit, val, test), _ = load()
    snapshot = Path(tldextract.__file__).with_name(".tld_set_snapshot").read_text(encoding="utf8")
    hosts = [bytes(t).lstrip(bytes(1)).decode("ascii") for t in tokens]
    inputs = subprocess.run(["node", str(Path(__file__).with_name("infra_inputs.mjs"))],
                            input=json.dumps(dict(hosts=hosts, snapshot=snapshot)),
                            text=True, capture_output=True, check=True)
    x = np.array(json.loads(inputs.stdout))
    fit, val, test = (idx[x[idx, 0] == 0] for idx in (fit, val, test))
    x = x[:, 1:]
    model = MLPClassifier(hidden_layer_sizes=(16, 8), alpha=0.5, solver="lbfgs",
                          max_iter=5000, random_state=SEED)
    with threadpool_limits(1):
        model.fit(x[fit], y[fit])
        scores = model.predict_proba(x)[:, 1]
    cutoff = threshold(y[val], scores[val], .05) + 1e-9
    layers = [dict(w=w.tolist(), b=b.tolist()) for w, b in zip(model.coefs_, model.intercepts_)]
    report = dict(features=FEATURES, seed=SEED, architecture=[len(FEATURES), 16, 8, 1],
                  train=len(fit), validation=len(val), test=len(test), cutoff=cutoff,
                  validation_metrics=metrics(y[val], scores[val], cutoff),
                  test_metrics=metrics(y[test], scores[test], cutoff),
                  auc=float(roc_auc_score(y[test], scores[test])))
    print(json.dumps(report))
    report["layers"] = layers
    check = subprocess.run(["node", str(Path(__file__).with_name("infra_inputs.mjs"))],
                           input=json.dumps(dict(hosts=[hosts[i] for i in test],
                                                 snapshot=snapshot, model=report)),
                           text=True, capture_output=True, check=True)
    np.testing.assert_allclose(json.loads(check.stdout), scores[test], atol=1e-10)
    (METRICS / "infrastructure.json").write_text(json.dumps(report, indent=2)+"\n")


if __name__ == "__main__":
    train()
