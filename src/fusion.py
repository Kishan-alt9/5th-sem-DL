"""Small offline neural networks for browser features, shared by training and serving."""
from functools import lru_cache
import json

import numpy as np

from src.paths import MODELS

# Training data contains snapshots. Changes after load are browser observations only.
FLAGS = ("latePassword", "targetChanged", "externalPassword", "insecurePassword",
         "seenPassword", "seenHiddenForm", "seenEmbeddedForm")
FEATURES = ("hostname", "dom", "heading", "has_dom", "has_heading",
            "password_input", "form_with_hidden_input", "embedded_form")


@lru_cache(maxsize=2)
def load_networks(path, stamp):
    data = json.loads(path.read_text(encoding="utf-8"))
    for model in data.values():
        for layer in model["layers"]:
            layer["w"] = np.asarray(layer["w"], dtype=float)
            layer["b"] = np.asarray(layer["b"], dtype=float)
    return data


def networks(name):
    path = MODELS / (name + ".json")
    return load_networks(path, path.stat().st_mtime_ns)


def forward(net, x):
    """ReLU hidden layers and one sigmoid. Accept a single vector or a batch."""
    for layer in net["layers"][:-1]:
        x = np.maximum(x @ layer["w"] + layer["b"], 0)
    last = net["layers"][-1]
    z = (x @ last["w"] + last["b"])[..., 0]
    if not np.isfinite(z).all():
        raise ValueError("Invalid neural output")
    return 1 / (1 + np.exp(-np.clip(z, -700, 700)))


def inputs(host, dom, text, counts, has_text):
    form, _, password, hidden, frame = (counts[..., i] > 0 for i in range(5))
    has_dom = counts.any(axis=-1)
    return np.stack([host, np.where(has_dom, dom, 0), np.where(has_text, text, 0),
                     has_dom, has_text, password, form & hidden, form & frame], axis=-1).astype(float)


def parse_page(raw):
    """Accept only ten capped counts, hashed word presence and bounded behavior flags."""
    if not raw:
        return None
    if len(raw) > 640:
        raise ValueError("Oversize page summary")
    data = json.loads(raw)
    if not isinstance(data, dict) or set(data) != {"counts", "words", "flags"}:
        raise ValueError("Invalid page summary")
    counts, words, flags = data["counts"], data["words"], data["flags"]
    if (not isinstance(counts, list) or len(counts) != 10
            or not all(type(v) is int and 0 <= v <= 30 for v in counts)
            or not isinstance(words, str) or len(words) != 256
            or any(c not in "0123456789abcdef" for c in words)
            or not isinstance(flags, dict) or set(flags) != set(FLAGS)
            or not all(type(v) is bool for v in flags.values())):
        raise ValueError("Invalid page features")
    bits = np.unpackbits(np.frombuffer(bytes.fromhex(words), dtype=np.uint8), bitorder="little")
    return np.asarray(counts), bits, flags


def signal(score, threshold, advisory=None):
    if advisory is None:
        advisory = threshold
    if not (0 <= score <= 1 and 0 < advisory <= threshold <= 1):
        raise ValueError("Bad score or threshold")
    state = "elevated" if score >= threshold else "review" if score >= advisory else "below cutoff"
    return dict(state=state, score=float(score), threshold=threshold, advisory=advisory)


def analyze_page(page, host):
    counts, words, flags = page
    result = {"behavior": dict(flags, password=bool(counts[2]), state="observed"),
              "dom": {"state": "unavailable"}, "text": {"state": "unavailable"},
              "combined": {"state": "unavailable"}}
    try:
        models = networks("page360")
        for key, vector in (("dom", np.log1p(counts)), ("text", words)):
            if vector.any():
                net = models[key]
                result[key] = signal(float(forward(net, vector)), net["cutoff"])
            else:
                result[key] = {"state": "no features"}
        if "score" not in host or not (counts.any() or words.any()):
            return result
        net = networks("fusion360")["page"]
        if net["features"] != list(FEATURES):
            raise ValueError("Incompatible fusion model")
        x = inputs(host["score"], result["dom"].get("score", 0), result["text"].get("score", 0),
                   counts, words.any())
        # Temporal max pooling retains interaction cues even if a form disappears.
        x[-3:] = np.maximum(x[-3:], [flags[k] for k in FLAGS[-3:]])
        # The learned head uses interaction cues from snapshots. The final max
        # layer adds observed event floors, with no invented training examples.
        learned = float(forward(net, x))
        high = flags["insecurePassword"] or (flags["externalPassword"] and flags["targetChanged"])
        review = flags["externalPassword"] or flags["targetChanged"]
        floor = net["strong"] if high else net["review"] if review else 0.
        result["combined"] = dict(signal(max(learned, floor), net["strong"], net["review"]),
                                  learned=learned, behavior_floor=floor, model="page")
    except (ValueError, OSError, KeyError, TypeError, IndexError, ArithmeticError):
        pass
    return result
