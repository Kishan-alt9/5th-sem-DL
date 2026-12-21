"""Fit one offline text candidate after the comparison, without updating the extension."""
from collections import Counter
import json
import math

import numpy as np

from src.paths import MODELS
from training.phase33 import fit_linear
from training.content33 import CACHE, WIDTH, BUCKETS


def pack(vec, clf):
    terms = {name: [idf, weight] for name, idf, weight in
             zip(vec.get_feature_names_out(), vec.idf_, clf.coef_[0], strict=True)}
    return dict(terms=terms, intercept=clf.intercept_[0], width=WIDTH, buckets=BUCKETS)


def score(model, seq):
    words = [str(i) for i in seq if i]
    if not words:
        return None
    counts = Counter(words)
    counts.update(a + " " + b for a, b in zip(words, words[1:]))
    norm, dot = 0., 0.
    for key, count in counts.items():
        if key in model["terms"]:
            idf, w = model["terms"][key]
            norm += (count * idf)**2
            dot += count * idf * w
    z = model["intercept"] + (dot / math.sqrt(norm) if norm else 0.)
    return 1 / (1 + math.exp(-z))


def export():
    with np.load(CACHE / "content_train.npz") as p:
        x, y = p["sequence"], p["y"]
    vec, clf, docs = fit_linear(x, y, np.arange(len(y)))
    encoded = json.dumps(pack(vec, clf), separators=(",", ":"), allow_nan=False)
    model = json.loads(encoded)
    use = x.any(1)
    expected = clf.predict_proba(vec.transform(docs[use]))[:, 1]
    actual = np.array([score(model, seq) for seq in x[use]])
    np.testing.assert_allclose(actual, expected, atol=1e-10, rtol=0)
    path = MODELS / "phase33"
    path.mkdir(exist_ok=True)
    (path / "linear.json").write_bytes(encoded.encode())
    print("Verified rows, terms, bytes:", len(actual), len(model["terms"]), len(encoded))


if __name__ == "__main__":
    export()
