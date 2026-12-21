"""Compare training sets on Phish360 development domains only. No model export."""
import json

import numpy as np
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.neural_network import MLPClassifier
from threadpoolctl import threadpool_limits

from src.paths import METRICS
from training.compare360 import threshold
from training.phish360 import metrics
from training.phresh import CACHE


def weights(y, password):
    # Temper within-class imbalance without changing total class weight.
    result = np.ones(len(y))
    for c in (0, 1):
        target = (y == c) & (password == (c == 0))
        other = (y == c) & ~target
        result[target] = np.clip(np.sqrt(other.sum() / max(1, target.sum())), 1, 3)
        result[y == c] /= result[y == c].mean()
    return result


def run():
    base = json.loads((METRICS / "phase31.json").read_text())["original_train"]["rows"]
    with np.load(CACHE / "combined_train.npz") as p, np.load(CACHE / "development.npz") as d:
        use = d["dom"].any(axis=1)
        x, y, groups = np.log1p(d["dom"][use].astype(float)), d["y"][use], d["groups"][use]
        dom, labels = p["dom"], p["y"]
        if set(groups) & set(p["groups"]):
            raise ValueError("Overlapping domains")
    folds = list(StratifiedGroupKFold(5, shuffle=True, random_state=42).split(x, y, groups))
    report = {}
    for name in ("original", "expanded", "weighted"):
        mask = dom.any(axis=1)
        if name == "original":
            mask[base:] = False
        a, b = np.log1p(dom[mask].astype(float)), labels[mask]
        w = weights(b, a[:, 2] > 0) if name == "weighted" else None
        trials = []
        for seed in (42, 43, 44):
            model = MLPClassifier(hidden_layer_sizes=(32, 12), random_state=seed,
                                  early_stopping=True, max_iter=60, alpha=.1, batch_size=64)
            model.fit(a, b, sample_weight=w)
            score = model.predict_proba(x)[:, 1]
            pred = np.zeros(len(y), dtype=bool)
            for calibration, evaluation in folds:
                t = threshold(y[calibration], score[calibration], .05)
                pred[evaluation] = score[evaluation] >= t
            result = metrics(y, pred.astype(float), .5)
            trials.append(dict(seed=seed, misses=result["fn"], false_alarms=result["fp"],
                               login_fp=int((pred & (y == 0) & (x[:, 2] > 0)).sum()),
                               no_password_fn=int((~pred & (y == 1) & (x[:, 2] == 0)).sum())))
        report[name] = trials
    report["development"] = dict(legitimate=int((y == 0).sum()), phishing=int(y.sum()),
                                 legitimate_password=int(((y == 0) & (x[:, 2] > 0)).sum()),
                                 phishing_no_password=int(((y == 1) & (x[:, 2] == 0)).sum()))
    (METRICS / "phase31_probe.json").write_text(json.dumps(report, indent=2) + "\n")
    print(report)


if __name__ == "__main__":
    with threadpool_limits(1):
        run()
