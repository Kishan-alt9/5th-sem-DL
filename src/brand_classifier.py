"""Inference with the saved model only. No substitute predictions."""
from dataclasses import dataclass
import json
import math
from pathlib import Path

import numpy as np

from src.paths import MODELS
from src.preprocessing import SIZE, model_input, resize


@dataclass(frozen=True)
class Prediction:
    brand: str | None
    confidence: float
    candidates: tuple = ()


def interpret(scores, labels, threshold):
    scores = np.asarray(scores)
    if (scores.shape != (len(labels),) or not np.isfinite(scores).all()
            or np.any(scores < 0) or np.any(scores > 1) or not np.isclose(scores.sum(), 1)):
        raise ValueError("Invalid model output.")
    winner = int(scores.argmax())
    score = float(scores[winner])
    ranked = tuple((labels[i], float(scores[i])) for i in np.argsort(-scores)[:3])
    return Prediction(labels[winner] if score >= threshold else None, score, ranked)


def load_classifier(folder: Path = MODELS):
    from tensorflow import keras

    metadata = json.loads((folder / "metadata.json").read_text(encoding="utf-8"))
    labels = metadata["labels"]
    threshold = float(metadata["threshold"])
    if (not isinstance(labels, list) or len(labels) < 2
            or not all(isinstance(s, str) and s for s in labels)
            or len(set(labels)) != len(labels) or not math.isfinite(threshold)
            or not 0 < threshold <= 1 or metadata["size"] != SIZE
            or metadata["preprocessing"] != "RGB/127.5-1"):
        raise ValueError("Incompatible model metadata.")
    model = keras.models.load_model(folder / "brand.keras", compile=False, safe_mode=True)
    if model.input_shape[1:] != (SIZE, SIZE, 3) or model.output_shape != (None, len(labels)):
        raise ValueError("Model and labels do not agree.")
    return model, labels, threshold


def predict(image, classifier):
    model, labels, threshold = classifier
    batch = model_input(resize(image)[None])
    return interpret(model(batch, training=False).numpy()[0], labels, threshold)


def identify(image, expanded, classifier):
    """Use the expanded classifier first and allow a corroborated specialist fallback."""
    try:
        model = expanded()
        result = predict(image, model)
    except Exception:
        model = classifier()
        return predict(image, model), model
    if not result.brand:
        # A specialist can support an uncertain top-two result, never overrule an accepted one.
        try:
            old = classifier()
            backup = predict(image, old)
            if backup.brand and backup.brand in [label for label, _ in result.candidates[:2]]:
                return backup, old
        except Exception:
            pass
    return result, model
