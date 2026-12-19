"""An independent small CNN baseline with the same data and epoch budget."""
import json
import time
import numpy as np
import tensorflow as tf
from tensorflow import keras
from sklearn.metrics import classification_report

from src.paths import DATA, METRICS
from src.preprocessing import model_input, SIZE
from training.train_model import SEED, BATCH, features


def compare():
    keras.utils.set_random_seed(SEED)
    tf.config.experimental.enable_op_determinism()
    start = time.perf_counter()
    labels = json.loads((DATA / "classes.json").read_text())
    train = np.load(DATA / "train.npz")
    val = np.load(DATA / "validation.npz")
    x, y = train["x"], train["y"]
    factors = np.random.default_rng(SEED).uniform(.85, 1.15, (len(x), 1, 1, 1)).astype(np.float32)
    augmented = np.clip(x * factors, 0, 255).astype(np.uint8)
    weights = {i: len(y) / (len(labels) * int(count)) for i, count in enumerate(np.bincount(y))}
    model = keras.Sequential([keras.Input((SIZE, SIZE, 3))])
    for filters in (12, 24, 48):
        model.add(keras.layers.Conv2D(filters, 3, strides=2, activation="relu"))
        model.add(keras.layers.MaxPooling2D())
    model.add(keras.layers.Flatten())
    model.add(keras.layers.Dense(64, activation="relu"))
    model.add(keras.layers.Dropout(0.35))
    model.add(keras.layers.Dense(len(labels), activation="softmax"))
    model.compile(optimizer="adam", loss="sparse_categorical_crossentropy", metrics=["accuracy"])
    history = model.fit(model_input(np.concatenate([x, augmented])), np.tile(y, 2),
                        validation_data=(model_input(val["x"]), val["y"]), class_weight=weights,
                        epochs=35, batch_size=BATCH, verbose=2,
                        callbacks=[keras.callbacks.EarlyStopping(
                            monitor="val_loss", patience=6, restore_best_weights=True)]).history
    elapsed = time.perf_counter() - start
    test = np.load(DATA / "test.npz")
    prediction = features(model, test["x"]).argmax(1)
    report = classification_report(test["y"], prediction, target_names=labels,
                                   output_dict=True, zero_division=0)
    stats = dict(history=history, report=report, n=len(prediction),
                 correct=int((prediction == test["y"]).sum()), seconds=round(elapsed, 2))
    (METRICS / "baseline.json").write_text(json.dumps(stats, indent=2))
    print(stats["correct"], stats["n"], report["macro avg"], stats["seconds"])


if __name__ == "__main__":
    compare()
