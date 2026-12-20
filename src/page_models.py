"""Local, independent advisory scores. Never infer a clean result from a missing model."""
from functools import lru_cache
import json
import math
from threading import Lock
import numpy as np
from src.paths import MODELS

mutex = Lock()

@lru_cache(maxsize=4)
def _load(folder, name):
    from tensorflow import keras
    meta = json.loads((folder/"comparison360.json").read_text())
    threshold = float(meta[name]["strong"]["cutoff"])
    if not 0 < threshold <= 1:
        raise ValueError("Invalid model threshold")
    return keras.models.load_model(folder/(name+".keras"), compile=False, safe_mode=True), threshold

def score(name, vector):
    try:
        with mutex:
            model, cutoff = _load(MODELS/"phish360", name)
            value = float(model(np.asarray([vector]), training=False).numpy()[0, 0])
        if not math.isfinite(value) or not 0 <= value <= 1:
            raise ValueError("Invalid model output")
        return {"score":value,"threshold":cutoff,"state":"review" if value >= cutoff else "below cutoff"}
    except Exception:
        return {"state":"unavailable"}

def hostname_signal(host):
    return score("hostname", list(host.encode("ascii")[-253:].rjust(253,b"\0")))
