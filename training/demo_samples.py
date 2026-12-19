"""Copy real, selected validation screenshots for an offline classroom demonstration."""
import csv
from pathlib import Path
import sys
import zipfile

import numpy as np

from src.brand_classifier import load_classifier, predict
from src.paths import DATA
from src.preprocessing import decode_screenshot


def export_examples(archive):
    classifier = load_classifier()
    with (DATA / "manifest.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    examples = DATA / "demo"
    examples.mkdir(exist_ok=True)
    with zipfile.ZipFile(archive) as source:
        for split in ("validation", "unknown_val"):
            saved = set()
            for i in np.load(DATA / f"{split}.npz")["ids"]:
                row = rows[i]
                expected = row["label"] if split == "validation" else None
                if expected in saved:
                    continue
                raw = source.read(row["path"])
                result = predict(decode_screenshot(raw), classifier)
                if result.brand == expected:
                    name = (expected or "uncertain") + Path(row["path"]).suffix.lower()
                    (examples / name).write_bytes(raw)
                    print(name, "manifest row", i, "top score", result.confidence)
                    saved.add(expected)
                if len(saved) == (1 if split == "unknown_val" else len(classifier[1])):
                    break


if __name__ == "__main__":
    export_examples(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/raw/phish-iris.zip"))
