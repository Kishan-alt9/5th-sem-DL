"""Local Phish360 models. Host-only, visual-only and paired scores have distinct cutoffs."""
from functools import lru_cache
import json
from threading import Lock

import numpy as np

from src.fusion import signal
from src.paths import MODELS
from src.preprocessing import model_input, resize

mutex = Lock()


@lru_cache(maxsize=1)
def metadata(folder):
    return json.loads((folder / "comparison360.json").read_text())


def classify(name, value):
    settings = metadata(MODELS / "phish360")[name]
    return signal(value, settings["strong"]["cutoff"], settings["review"]["cutoff"])


@lru_cache(maxsize=2)
def _load(folder, name):
    from tensorflow import keras
    net = keras.models.load_model(folder / (name + ".keras"), compile=False, safe_mode=True)
    if name == "visual":
        base = keras.models.load_model(folder.parent / "screen.keras", compile=False, safe_mode=True)
        net = keras.Sequential([base.layers[0], net])
    return net


def score(name, vector):
    try:
        with mutex:
            model = _load(MODELS / "phish360", name)
            value = float(model(np.asarray([vector]), training=False).numpy()[0, 0])
        return classify(name, value)
    except Exception:
        return {"state": "unavailable"}


def hostname_signal(host):
    return score("hostname", list(host.encode("ascii")[-253:].rjust(253, b"\0")))


def visual_signal(image):
    if image is None:
        return {"state": "not requested"}
    return score("visual", model_input(resize(image)))


def paired(host, visual):
    if "score" in host and "score" in visual:
        try:
            return dict(classify("hybrid", (host["score"] + visual["score"]) / 2), model="pair")
        except (KeyError, ValueError, TypeError, OSError):
            return {"state": "unavailable"}
    return {"state": "not requested" if visual["state"] == "not requested" else "unavailable"}
