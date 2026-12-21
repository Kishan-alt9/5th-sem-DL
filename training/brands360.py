"""Fit a broader visual classifier. Only use audited, named targets for training."""
from collections import Counter
import csv
import json
from zipfile import ZipFile

import numpy as np

from src.paths import DATA, METRICS, MODELS
from src.preprocessing import SIZE, model_input
from training.compare360 import SEED, load
from training.features360 import ROOT, rows, stamp
from training.prepare_phish360 import pairs

DEST = MODELS / "brands360"
# These two product labels identify the same provider. Leave ambiguous names out.
ALIASES = {"office": "microsoft", "outlook": "microsoft"}
EXCLUDE = {"", "phish", "mic", "navy", "alllegro"}
MIN_TRAIN = 15


def targets(archive, audit):
    # The preparation audit already checked the publisher labels against folder suffixes.
    # Read only the directory here, never the encrypted pages, URLs or screenshots.
    folders = {}
    with ZipFile(archive) as z:
        for split, label, _ in pairs(z):
            folder = label.filename.split("/")[2].lower()
            folders.setdefault(split, []).append(folder)
    names = []
    for row in audit:
        folder = folders[row["split"]][int(row["index"])]
        if not folder.startswith("p" if row["label"] == "phish" else "l"):
            raise ValueError("Archive and audit disagree")
        suffix = folder.partition("_")[2] if row["label"] == "phish" else ""
        names.append(ALIASES.get(suffix, suffix))
    return np.array(names)


def vocabulary(names, train):
    counts = Counter(names[train])
    return sorted(str(name) for name, n in counts.items() if name not in EXCLUDE and n >= MIN_TRAIN)


def evaluate(scores, names, labels, cutoff):
    winners = np.asarray(labels)[scores.argmax(1)]
    shown = scores.max(1) >= cutoff
    known = np.isin(names, labels)
    correct = winners == names
    return dict(known=int(known.sum()), top_correct=int(correct.sum()),
                shown=int((shown & known).sum()), correct=int((shown & correct).sum()),
                other=int((~known).sum()), other_shown=int((shown & ~known).sum()))


def select(scores, names, labels):
    # Treat all non-target pages as unlabelled, including genuine sites showing logos.
    # Bound the rate of guesses on them rather than assuming every guess is wrong.
    for i in range(50, 100):
        row = evaluate(scores, names, labels, i / 100)
        if (row["shown"] >= 20 and row["correct"] >= .9 * row["shown"]
                and row["other"] and row["other_shown"] <= .05 * row["other"]):
            return i / 100, row
    raise ValueError("Too little validation evidence for reliable brand suggestions")


def train():
    from tensorflow import keras
    from src.brand_classifier import load_classifier

    keras.utils.set_random_seed(SEED)
    _, _, (train, val, _), _ = load()
    audit = rows()
    names = targets(DATA.parent / "raw" / "phish360.zip", audit)
    labels = vocabulary(names, train)
    with np.load(ROOT / "features.npz", allow_pickle=False) as cache:
        if cache["stamp"] != stamp():
            raise ValueError("Refresh frozen features")
        x = cache["x"]
    y = np.array([labels.index(label) if label in labels else -1 for label in names])
    fit = train[y[train] >= 0]
    tune = val[y[val] >= 0]
    print("Targets", len(labels), "train", len(fit), "validation", len(tune), flush=True)
    base = keras.models.load_model(MODELS / "screen.keras", compile=False).layers[0]
    base.trainable = False
    layers = keras.layers
    head = keras.Sequential([keras.Input((1280,)), layers.Dropout(.2),
                             layers.Dense(256, activation="relu"), layers.Dropout(.35),
                             layers.Dense(len(labels), activation="softmax")], name="brand_head")
    head.compile(optimizer="adam", loss="sparse_categorical_crossentropy", metrics=["accuracy"])
    counts = np.bincount(y[fit])
    weights = {i: float(np.sqrt(len(fit) / (len(labels) * n))) for i, n in enumerate(counts)}
    history = head.fit(x[fit], y[fit], batch_size=32, epochs=55, verbose=0, class_weight=weights,
                       validation_data=(x[tune], y[tune]), callbacks=[
                           keras.callbacks.EarlyStopping(patience=7, restore_best_weights=True)]).history
    cutoff, validation = select(head(x[val], training=False).numpy(), names[val], labels)
    print("Validation", cutoff, validation, flush=True)
    model = keras.Sequential([keras.Input((SIZE, SIZE, 3)), base, head])
    metadata = dict(labels=labels, threshold=cutoff, size=SIZE, preprocessing="RGB/127.5-1",
                    seed=SEED, train=len(fit), best_epoch=int(np.argmin(history["val_loss"])) + 1,
                    source="Phish360", validation=validation)
    DEST.mkdir(exist_ok=True)
    model.save(DEST / "brand.keras")
    (DEST / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    rebuilt, order, saved = load_classifier(DEST)
    pixels = np.load(ROOT / "trainval.npy", mmap_mode="r")[[int(audit[i]["index"]) for i in tune[:4]]]
    np.testing.assert_allclose(rebuilt(model_input(pixels), training=False).numpy(),
                               head(x[tune[:4]], training=False).numpy(), atol=2e-5)
    assert order == labels and cutoff == saved
    evaluate_external()


def evaluate_external():
    """The Phish360 test set has binary labels only. Use the named IRIS test images."""
    from src.brand_classifier import load_classifier
    model, labels, cutoff = load_classifier(DEST)
    metadata = json.loads((DEST / "metadata.json").read_text())
    with (DATA / "manifest.csv").open(newline="") as f:
        audit = list(csv.DictReader(f))
    names, batches = [], []
    for split in ("test", "unknown_test"):
        with np.load(DATA / (split + ".npz")) as batch:
            for i in batch["ids"]:
                if audit[i]["original"] != "val" or audit[i]["split"] != split:
                    raise ValueError("Wrong IRIS partition")
                names.append(audit[i]["label"])
            batches.append(batch["x"])
    names = np.array(names)
    scores = model.predict(model_input(np.concatenate(batches)), batch_size=32, verbose=0)
    report = evaluate(scores, names, labels, cutoff)
    winners = np.array(labels)[scores.argmax(1)]
    shown = scores.max(1) >= cutoff
    by_brand = {name: dict(total=int((names == name).sum()),
                           shown=int(((winners == name) & shown).sum()),
                           correct=int(((winners == name) & (names == name) & shown).sum()))
                for name in labels}
    (METRICS / "brands360.json").write_text(json.dumps(dict(
        **metadata, test_source="Phish-IRIS named test images", test=report, by_brand=by_brand), indent=2) + "\n")
    print("External test", report, flush=True)


if __name__ == "__main__":
    train()
