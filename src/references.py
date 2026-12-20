"""Optional visual hints never participate in hostname or risk decisions."""
from functools import lru_cache

import numpy as np

from src.paths import MODELS
from src.preprocessing import model_input, resize


@lru_cache(maxsize=1)
def load(path, stamp):
    with np.load(path, allow_pickle=False) as data:
        return data["vectors"], data["weights"], data["labels"], float(data["threshold"])


def match(vector, bank, reviewed):
    vectors, weights, labels, threshold = bank
    norm = np.linalg.norm(vector)
    if not np.isfinite(norm) or norm <= 0 or not 0 < threshold <= 1:
        return None
    distances = np.sum((vectors - vector / norm)**2, axis=1)
    scores = np.exp(-2 * distances) @ weights
    i = int(np.argmax(scores))
    if not np.isfinite(scores).all() or scores[i] < threshold or labels[i] in (*reviewed, "other"):
        return None
    return str(labels[i])


def suggest(image, classifier):
    path = MODELS / "references.npz"
    try:
        bank = load(path, path.stat().st_mtime_ns)
        model, labels, _ = classifier
        vector = model.layers[0](model_input(resize(image)[None]), training=False).numpy()[0]
        return match(vector, bank, labels)
    except (OSError, KeyError, ValueError, IndexError, TypeError):
        return None
