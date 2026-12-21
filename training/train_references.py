"""Train supplemental visual references. No address rules are inferred."""
import csv
import json
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import normalize
from sklearn.kernel_ridge import KernelRidge

from src.brand_classifier import load_classifier
from src.paths import DATA, METRICS, MODELS
from training.train_model import features
from training.train_screen import SEED, UNSEEN


def train():
    model, known, primary_cutoff = load_classifier()
    with np.load(DATA/"screen_features.npz") as data:
        x, labels, test = data["x"], data["labels"], data["test"]
    with (DATA/"manifest.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    with np.load(DATA/"unknown_val.npz") as extra:
        additional = np.array([rows[i]["label"] for i in extra["ids"]])
        mask = np.isin(additional, list(UNSEEN))
        if not all(rows[i]["original"] == "train" for i in extra["ids"][mask]):
            raise ValueError("Wrong source partition")
        x = np.vstack([x, features(model.layers[0], extra["x"][mask])])
        labels = np.concatenate([labels, additional[mask]])
        test = np.concatenate([test, np.zeros(mask.sum(), dtype=bool)])
    classes = np.unique(labels[~test])
    primary = model.layers[1](x, training=False).numpy().max(axis=1)
    eligible = primary < primary_cutoff
    refs, val = train_test_split(np.flatnonzero(~test), test_size=.22,
                                 stratify=labels[~test], random_state=SEED)
    unit = normalize(x).astype("float64")
    targets = (labels[refs,None] == classes).astype(float)
    clf = KernelRidge(alpha=.1,kernel="rbf",gamma=2).fit(unit[refs], targets)
    scores = clf.predict(unit)
    guess = classes[scores.argmax(axis=1)]
    show = eligible & ~np.isin(guess, [*known,"other"])
    correct = guess == labels
    def counts(ids, threshold):
        selected = ids[show[ids] & (scores.max(axis=1)[ids] >= threshold)]
        return int(correct[selected].sum()), len(selected)
    # Require at least 90% precision on validation among new suggestions.
    choices = []
    for t in range(20,101):
        hits, n = counts(val, t/100)
        if n >= 5 and hits >= .90*n:
            choices.append((hits, -n, t/100))
    if not choices:
        raise ValueError("Insufficient validation evidence")
    hits, neg_n, threshold = max(choices)
    ids = np.flatnonzero(test)
    good, shown = counts(ids, threshold)
    accepted = show & test & (scores.max(axis=1) >= threshold)
    stats = dict(train=len(refs), validation=len(val), threshold=threshold,
                 validation_correct=hits, validation_shown=-neg_n, test=len(ids),
                 correct=good, shown=shown, comparison_matches=int(sum(accepted & (labels=="other"))),
                 by_brand={str(b): dict(correct=int(sum(accepted & correct & (labels==b))),
                                        shown=int(sum(accepted & (guess==b))),
                                        total=int(sum(test & (labels==b))))
                           for b in classes if b not in [*known,"other"]})
    print(json.dumps(stats,indent=2))
    np.savez(MODELS/"references.npz", vectors=unit[refs], weights=clf.dual_coef_,
             labels=classes, threshold=threshold)
    (METRICS/"references.json").write_text(json.dumps(stats,indent=2)+"\n")


if __name__ == "__main__":
    train()
