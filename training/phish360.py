"""Offline evaluation of the deployed visual detector on extracted Phish360 test data."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from sklearn.metrics import roc_auc_score

from src.paths import DATA, MODELS
from src.preprocessing import MAX_BYTES, decode_screenshot, model_input, resize


def metrics(y, scores, cutoff):
    y = np.asarray(y, dtype=int)
    scores = np.asarray(scores, dtype=float)
    if (y.ndim != 1 or y.shape != scores.shape or set(y) != {0, 1}
            or not np.all((scores >= 0) & (scores <= 1)) or not 0 < cutoff <= 1):
        raise ValueError("Expected both classes and valid scores")
    pred = scores >= cutoff
    tp = int(pred[y == 1].sum())
    fp = int(pred[y == 0].sum())
    fn = int(y.sum()) - tp
    tn = len(y) - tp - fp - fn
    return dict(tp=tp, fp=fp, tn=tn, fn=fn, accuracy=(tp+tn)/len(y),
                precision=tp/(tp+fp) if tp+fp else None, recall=tp/(tp+fn),
                false_alarm_rate=fp/(fp+tn), f1=2*tp/(2*tp+fp+fn),
                roc_auc=float(roc_auc_score(y, scores)))


def samples(folder):
    for label in sorted(folder.rglob("*")):
        if label.name.lower() != "label.txt" or label.parent.name.lower() != "label":
            continue
        value = label.read_text(encoding="utf-8-sig").strip().lower()
        if value not in ("legitimate", "phish"):
            raise ValueError("Unexpected label")
        image = label.parent.parent / "SCREEN-SHOT" / "screen_shoot.png"
        if not image.resolve().is_relative_to(folder.resolve()) or image.stat().st_size > MAX_BYTES:
            raise ValueError("Invalid screenshot")
        yield int(value == "phish"), image.read_bytes()


def prepared(root):
    """Load only accepted rows from the paired ZIP audit."""
    with (root/"audit.csv").open(newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["split"] == "test"]
    images = np.load(root/"test.npy", mmap_mode="r", allow_pickle=False)
    if len(rows) != len(images) or any(int(r["index"]) != i for i,r in enumerate(rows)):
        raise ValueError("Test audit and array disagree")
    ids = [i for i,r in enumerate(rows) if r["similar_earlier"] == "0"]
    if not ids or any(rows[i]["label"] not in ("legitimate","phish") for i in ids):
        raise ValueError("Missing or invalid labels")
    return images, ids, [int(rows[i]["label"] == "phish") for i in ids]


def evaluate_prepared(root):
    from tensorflow import keras
    images, ids, y = prepared(root)
    if len(images) != 2771:
        raise ValueError("Unexpected test size")
    model = keras.models.load_model(MODELS/"screen.keras", compile=False)
    stats = json.loads((MODELS/"screen.json").read_text())
    scores = []
    for i in range(0,len(ids),16):
        scores.extend(model(model_input(images[ids[i:i+16]]),training=False).numpy().ravel())
    return dict(evaluated=len(ids), excluded=len(images)-len(ids),
                review=metrics(y,scores,stats["advisory"]["threshold"]),
                strong=metrics(y,scores,stats["threshold"]))


def evaluate(root):
    if (root/"audit.csv").is_file():
        return evaluate_prepared(root)
    from tensorflow import keras
    with (DATA/"manifest.csv").open(newline="") as f:
        prior = {r["sha256"] for r in csv.DictReader(f)}
    count = 0
    for _, raw in samples(root/"trainval"):
        prior.add(hashlib.sha256(raw).hexdigest())
        count += 1
    if count != 7977:
        raise ValueError(f"Expected 7977 development examples, found {count}")
    seen = {}
    ids = []
    for target, raw in samples(root/"test"):
        digest = hashlib.sha256(raw).hexdigest()
        if digest in prior or digest in seen:
            raise ValueError("Exact duplicate in test or previous corpus. Audit before scoring.")
        seen[digest] = target
        ids.append(digest)
    if len(ids) != 2771:
        raise ValueError(f"Expected 2771 official test examples, found {len(ids)}")
    model = keras.models.load_model(MODELS/"screen.keras", compile=False)
    stats = json.loads((MODELS/"screen.json").read_text())
    scores, batch = [], []
    for i, (target, raw) in enumerate(samples(root/"test")):
        if hashlib.sha256(raw).hexdigest() != ids[i] or target != seen[ids[i]]:
            raise ValueError("Data changed during evaluation")
        batch.append(resize(decode_screenshot(raw)))
        if len(batch) == 16 or i == len(ids)-1:
            scores.extend(model(model_input(np.stack(batch)), training=False).numpy().ravel())
            batch.clear()
    y = list(seen.values())
    return {name: dict(cutoff=t, **metrics(y, scores, t)) for name, t in
            [("review", stats["advisory"]["threshold"]), ("strong", stats["threshold"])]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path, help="Prepared array directory or extracted binary-label dataset")
    print(json.dumps(evaluate(parser.parse_args().root), indent=2))
