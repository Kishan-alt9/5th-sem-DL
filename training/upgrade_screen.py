"""Compare a nonlinear screen on the same frozen features and original splits."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.svm import SVC
from tensorflow import keras

from src.paths import DATA, MODELS, METRICS
from src.preprocessing import decode_screenshot, resize
from training.train_model import features
from training.train_screen import SEED, UNSEEN, evaluate
from training.performance import summarize


def extract(archive):
    with (DATA / "manifest.csv").open(newline="") as stream:
        rows = [r for r in csv.DictReader(stream) if r["split"] in
                {"train", "validation", "test", "unknown_val", "unknown_test", "review"}
                and (r["original"] == "val" or r["label"] not in UNSEEN)]
    if len({r["group"] for r in rows}) != len(rows):
        raise ValueError("Duplicate groups")
    base = keras.models.load_model(MODELS/"brand.keras", compile=False).layers[0]
    chunks = []
    with ZipFile(archive) as z:
        for pos in range(0, len(rows), 32):
            batch = []
            for row in rows[pos:pos+32]:
                raw = z.read(row["path"])
                if hashlib.sha256(raw).hexdigest() != row["sha256"]:
                    raise ValueError("Archive changed")
                batch.append(resize(decode_screenshot(raw)))
            chunks.append(features(base, np.stack(batch)))
            if pos % 320 == 0:
                print(pos)
    np.savez(DATA/"screen_features.npz", x=np.concatenate(chunks),
             labels=[r["label"] for r in rows], test=[r["original"] == "val" for r in rows])



def fit():
    from sklearn.preprocessing import normalize
    from sklearn.metrics import roc_auc_score
    with np.load(DATA/"screen_features.npz") as data:
        x, labels, test = data["x"], data["labels"], data["test"]
    pool = np.flatnonzero(~test)
    train, val = train_test_split(pool, test_size=.22, stratify=labels[pool], random_state=SEED)
    y = (labels != "other").astype(int)
    unit = normalize(x)
    candidates = []
    for gamma in (0.5, 2, 5):
        for c in (1, 5, 20):
            clf = SVC(C=c, gamma=gamma).fit(unit[train], y[train])
            auc = roc_auc_score(y[val], clf.decision_function(unit[val]))
            candidates.append((auc, clf))
    _, best = max(candidates, key=lambda item: item[0])
    # For unit vectors the RBF kernel is exp(2*gamma*(dot-1)).
    basis = keras.layers.Dense(len(best.support_), activation="exponential")
    output = keras.layers.Dense(1, activation="sigmoid")
    head = keras.Sequential([keras.Input((1280,)), keras.layers.UnitNormalization(), basis, output])
    basis.set_weights([2*best.gamma*best.support_vectors_.T, np.full(len(best.support_), -2*best.gamma)])
    output.set_weights([best.dual_coef_.T, best.intercept_])
    scores = head(x).numpy().ravel()
    np.testing.assert_allclose(scores, 1/(1+np.exp(-best.decision_function(unit))), atol=2e-5)
    def cutoff(limit):
        return next(t/1000 for t in range(1,1001) if np.mean(scores[val][y[val]==0]>=t/1000)<=limit)
    strict, review = cutoff(.05), cutoff(.20)
    unseen = test & np.isin(labels, list(UNSEEN))
    stats = dict(source="Phish-IRIS v1 (2018). Named folders vs other. Visual proxy only.",
                 method="MobileNetV2 + normalized RBF SVM", gamma=best.gamma, C=best.C,
                 train=len(train),validation=len(val),test=int(test.sum()),threshold=strict,
                 validation_results=evaluate(y[val],scores[val],strict),
                 test_results=evaluate(y[test],scores[test],strict),
                 excluded_brands=sorted(UNSEEN),unseen_flagged=int(sum(scores[unseen]>=strict)),
                 unseen_total=int(unseen.sum()),seed=SEED,
                 advisory=dict(threshold=review,validation=evaluate(y[val],scores[val],review),
                               test=evaluate(y[test],scores[test],review),
                               unseen_flagged=int(sum(scores[unseen]>=review))))
    print(json.dumps(stats,indent=2))
    base = keras.models.load_model(MODELS/"brand.keras", compile=False).layers[0]
    model = keras.Sequential([keras.Input((224,224,3)),base,head])
    dest = MODELS/"candidate"
    dest.mkdir(exist_ok=True)
    model.save(dest/"screen.keras")
    (dest/"screen.json").write_text(json.dumps(stats,indent=2))
    table = summarize(scores[test], labels[test], stats)
    (dest/"sensitivity.json").write_text(json.dumps(table, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("--reuse", action="store_true", help="Only reuse a cache from this exact archive and backbone")
    args = parser.parse_args()
    if not args.reuse:
        extract(args.archive)
    fit()
