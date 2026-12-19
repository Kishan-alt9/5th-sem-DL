import csv
import json

import numpy as np
import pytest

from src.paths import DATA
from training.prepare_dataset import group_duplicates


def test_similar_templates_prefer_test_and_conflicts_are_excluded():
    rows = [dict(phash=h, original=s, label=b) for h, s, b in [
        ("0000", "train", "a"), ("0001", "val", "a"),
        ("ffff", "train", "a"), ("ffff", "val", "b")]]
    group_duplicates(rows)
    assert [r["split"] for r in rows] == ["duplicate", "test", "conflict", "conflict"]


@pytest.mark.skipif(not (DATA / "manifest.csv").exists(), reason="Needs prepared research data")
def test_saved_splits_and_labels():
    with (DATA / "manifest.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    labels = json.loads((DATA / "classes.json").read_text())
    hashes, groups = set(), set()
    for split in ("train", "validation", "test", "unknown_val", "unknown_test"):
        with np.load(DATA / f"{split}.npz") as dataset:
            assert len(dataset["x"]) == len(dataset["ids"]) == len(dataset["y"])
            for index, label in zip(dataset["ids"], dataset["y"]):
                row = rows[index]
                assert row["split"] == split
                assert row["original"] == ("val" if split.endswith("test") else "train")
                assert row["label"] != "other"
                assert row["sha256"] not in hashes and row["group"] not in groups
                hashes.add(row["sha256"])
                groups.add(row["group"])
                if split.startswith("unknown"):
                    assert label == -1 and row["label"] not in labels
                else:
                    assert row["label"] == labels[label]
