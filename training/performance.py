"""Reproduce the dashboard sensitivity table without changing the trained models."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np

from src.paths import DATA, METRICS, MODELS
from src.preprocessing import decode_screenshot, model_input, resize


def summarize(scores, labels, stats):
    """Count warnings at each 0.1 percentage point. No individual examples leave the machine."""
    labels = np.asarray(labels)
    scores = np.asarray(scores, dtype=float)
    if (scores.shape != (stats["test"],) or scores.shape != labels.shape or
            not np.all(np.isfinite(scores)) or np.any((scores < 0) | (scores > 1))):
        raise ValueError("Invalid test scores")
    positive = labels != "other"
    unseen = np.isin(labels, stats["excluded_brands"])
    if unseen.sum() != stats["unseen_total"]:
        raise ValueError("Withheld brand count changed")
    grid = np.arange(1001) / 1000
    table = []
    for group in [positive, ~positive, unseen]:
        values = np.sort(scores[group])
        table.append((len(values) - np.searchsorted(values, grid, side="left")).tolist())
    for item in (stats, stats["advisory"]):
        reference = item["test_results"] if "test_results" in item else item["test"]
        index = round(item["threshold"] * 1000)
        if [v[index] for v in table] != [reference["tp"], reference["fp"], item["unseen_flagged"]]:
            raise ValueError("Replayed results differ from the saved evaluation")
        if table[0][0] != reference["tp"] + reference["fn"] or table[1][0] != reference["fp"] + reference["tn"]:
            raise ValueError("Test class sizes changed")
    return dict(positive=table[0], comparison=table[1], withheld=table[2])


def export(archive):
    from tensorflow import keras
    stats = json.loads((METRICS / "screen.json").read_text())
    if stats != json.loads((MODELS / "screen.json").read_text()):
        raise ValueError("Use the model corresponding to the saved test results")
    with (DATA / "manifest.csv").open(newline="") as stream:
        rows = [r for r in csv.DictReader(stream) if r["original"] == "val"
                and r["split"] in {"train", "validation", "test", "unknown_val", "unknown_test", "review"}]
    if len(rows) != stats["test"] or len({r["group"] for r in rows}) != len(rows):
        raise ValueError("Test manifest changed")
    model = keras.models.load_model(MODELS / "screen.keras", compile=False, safe_mode=True)
    scores = []
    with ZipFile(archive) as z:
        for offset in range(0, len(rows), 32):
            batch = []
            for row in rows[offset:offset+32]:
                raw = z.read(row["path"])
                if hashlib.sha256(raw).hexdigest() != row["sha256"]:
                    raise ValueError("Source differs from audited manifest")
                batch.append(resize(decode_screenshot(raw)))
            scores.extend(model(model_input(np.stack(batch)), training=False).numpy().ravel())
            if offset % 320 == 0:
                print("Scored", len(scores), flush=True)
    table = summarize(scores, [r["label"] for r in rows], stats)
    (METRICS / "sensitivity.json").write_text(json.dumps(table, separators=(",", ":")) + "\n")
    print("Verified both published cutoffs on", len(scores), "screenshots. Exported 1001 settings.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    export(parser.parse_args().archive)
