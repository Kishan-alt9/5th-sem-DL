"""Train candidate hostname encoders on Phase 3.1 arrays, offline only."""
import json
import os
import time

import numpy as np
from sklearn.model_selection import StratifiedGroupKFold

from src.paths import MODELS
from training.phresh import CACHE

DEST = MODELS / "phase32"
KINDS = ("cnn", "hybrid", "bilstm")
SEEDS = (42, 43, 44)


def source(name):
    if name not in ("combined_train", "development"):
        raise ValueError("Only development inputs are permitted")
    with np.load(CACHE / (name + ".npz")) as p:
        x, y, g = p["tokens"], p["y"], p["groups"]
    if (x.shape != (len(y), 253) or len(g) != len(y) or set(y) != {0, 1}
            or np.any(g == "") or x.max() >= 128 or not x.any(axis=1).all()):
        raise ValueError("Malformed hostname data")
    return x, y, g


def partition(y, g, development):
    if not set(g).isdisjoint(development):
        raise ValueError("Shared development domains")
    folds = StratifiedGroupKFold(8, shuffle=True, random_state=42)
    return next(folds.split(y, y, g))


def network(kind):
    from tensorflow import keras
    L = keras.layers
    width = 253 if kind == "cnn" else 96
    layers = [keras.Input((width,), dtype="int32"), L.Embedding(128, 24)]
    if kind == "cnn":
        layers += [L.Conv1D(48, 4, activation="relu"), L.MaxPooling1D(2),
                   L.Conv1D(48, 3, activation="relu"), L.GlobalMaxPooling1D()]
    elif kind in ("bilstm", "hybrid"):
        if kind == "hybrid":
            layers += [L.Conv1D(32, 5, activation="relu"), L.MaxPooling1D(4)]
        layers += [L.Bidirectional(L.LSTM(16, return_sequences=True)), L.GlobalMaxPooling1D()]
    else:
        raise ValueError(kind)
    model = keras.Sequential(layers + [L.Dropout(.3), L.Dense(1, activation="sigmoid")])
    model.compile(optimizer="adam", loss="binary_crossentropy")
    return model


def train():
    os.environ.setdefault("TF_NUM_INTRAOP_THREADS", "5")
    os.environ.setdefault("TF_NUM_INTEROP_THREADS", "2")
    from tensorflow import keras
    x, y, groups = source("combined_train")
    dev, _, domain = source("development")
    fit, stop = partition(y, groups, domain)
    DEST.mkdir(exist_ok=True)
    print(len(fit), len(stop), len(dev), flush=True)
    for seed in SEEDS:
        for kind in KINDS:
            start = time.perf_counter()
            keras.backend.clear_session()
            keras.utils.set_random_seed(seed)
            model = network(kind)
            width = model.input_shape[1]
            z = x[:, -width:]
            history = model.fit(z[fit], y[fit], validation_data=(z[stop], y[stop]),
                                epochs=15, batch_size=128, verbose=2,
                                callbacks=[keras.callbacks.EarlyStopping(
                                    patience=3, restore_best_weights=True)])
            key = f"{kind}_{seed}"
            model.save(DEST / (key + ".keras"))
            best = int(np.argmin(history.history["val_loss"]))
            info = dict(kind=kind, seed=seed, width=width, parameters=model.count_params(),
                        best_epoch=best + 1, validation_loss=history.history["val_loss"][best],
                        fit=len(fit), stop=len(stop))
            (DEST / (key + ".json")).write_text(json.dumps(info))
            print(key, round(time.perf_counter() - start, 1), info, flush=True)


if __name__ == "__main__":
    train()
