"""Train a small head on frozen, reusable MobileNetV2 features."""
import json
import time

import numpy as np
import tensorflow as tf
from tensorflow import keras

from src.paths import DATA, MODELS, METRICS
from src.preprocessing import SIZE, model_input
from src.brand_classifier import load_classifier

SEED = 42
BATCH = 16


def features(base, images):
    return np.concatenate([base(model_input(images[i:i+BATCH]), training=False).numpy()
                           for i in range(0, len(images), BATCH)])


def new_head(classes):
    head = keras.Sequential([
        keras.Input((1280,)),
        keras.layers.Dense(128, activation="relu"),
        keras.layers.Dropout(0.35),
        keras.layers.Dense(classes, activation="softmax"),
    ], name="brand_head")
    head.compile(optimizer=keras.optimizers.Adam(0.001),
                 loss="sparse_categorical_crossentropy", metrics=["accuracy"])
    return head


def select_threshold(known, y, unknown):
    # Reward correct retained predictions and rejection of unsupported brands equally.
    correct = known.argmax(1) == y
    trials = []
    for percent in range(50, 100):
        threshold = percent / 100
        retained = np.mean(correct & (known.max(1) >= threshold))
        rejected = np.mean(unknown.max(1) < threshold)
        trials.append((float((retained + rejected) / 2), threshold, float(retained), float(rejected)))
    return max(trials)


def train():
    start = time.perf_counter()
    keras.utils.set_random_seed(SEED)
    tf.config.experimental.enable_op_determinism()
    MODELS.mkdir(exist_ok=True, parents=True)
    METRICS.mkdir(exist_ok=True, parents=True)
    labels = json.loads((DATA / "classes.json").read_text())
    train_set = np.load(DATA / "train.npz")
    val = np.load(DATA / "validation.npz")
    x, y = train_set["x"], train_set["y"]
    vx, vy = val["x"], val["y"]
    assert sorted(set(y)) == list(range(len(labels)))
    base = keras.applications.MobileNetV2(weights="imagenet", include_top=False,
                                         input_shape=(SIZE, SIZE, 3), pooling="avg")
    base.trainable = False
    # Check a real training batch, then discard its head before the full experiment.
    smoke = new_head(len(labels))
    smoke_result = smoke.train_on_batch(features(base, x[:BATCH]), y[:BATCH], return_dict=True)
    if not np.isfinite(smoke_result["loss"]):
        raise ValueError("Smoke loss is invalid.")
    print("Smoke batch", smoke_result, "labels", labels, flush=True)
    # Brightness changes preserve readable logos. Only training images are augmented.
    rng = np.random.default_rng(SEED)
    factors = rng.uniform(.85, 1.15, (len(x), 1, 1, 1)).astype(np.float32)
    augmented = np.clip(x * factors, 0, 255).astype(np.uint8)
    train_features = np.concatenate([features(base, x), features(base, augmented)])
    val_features = features(base, vx)
    counts = np.bincount(y)
    weights = {i: len(y) / (len(labels) * int(n)) for i, n in enumerate(counts)}
    head = new_head(len(labels))
    checkpoint = MODELS / "best_head.weights.h5"
    history = head.fit(train_features, np.tile(y, 2), batch_size=BATCH, epochs=35,
                       validation_data=(val_features, vy), class_weight=weights, verbose=2,
                       callbacks=[
                           keras.callbacks.ModelCheckpoint(checkpoint, monitor="val_loss",
                               save_weights_only=True, save_best_only=True),
                           keras.callbacks.EarlyStopping(monitor="val_loss", patience=6,
                               restore_best_weights=True),
                       ]).history
    head.load_weights(checkpoint)
    unknown = np.load(DATA / "unknown_val.npz")["x"]
    objective, threshold, retained, rejected = select_threshold(
        head(val_features, training=False).numpy(), vy,
        head(features(base, unknown), training=False).numpy())
    model = keras.Sequential([keras.Input((SIZE, SIZE, 3)), base, head])
    model.save(MODELS / "brand.keras")
    metadata = dict(labels=labels, size=SIZE, preprocessing="RGB/127.5-1", threshold=threshold,
                    seed=SEED, batch=BATCH, backbone="MobileNetV2 ImageNet frozen",
                    objective=objective, validation_correct_retained=retained,
                    validation_unknown_rejected=rejected, validation_known=len(vy),
                    validation_unknown=len(unknown), best_epoch=int(np.argmin(history["val_loss"]))+1,
                    smoke={k: float(v) for k,v in smoke_result.items()},
                    tensorflow=tf.__version__, training_seconds=round(time.perf_counter()-start, 2))
    (MODELS / "metadata.json").write_text(json.dumps(metadata, indent=2))
    reloaded, ordered, cutoff = load_classifier()
    sample = model_input(vx[:2])
    np.testing.assert_allclose(model(sample, training=False).numpy(),
                               reloaded(sample, training=False).numpy(), atol=1e-5)
    assert ordered == labels and cutoff == threshold
    (METRICS / "training.json").write_text(json.dumps(metadata, indent=2))
    (METRICS / "history.json").write_text(json.dumps(history, indent=2))
    print("Reload verified.", metadata)


if __name__ == "__main__":
    train()
