"""Inspect Phish-IRIS locally. Do not extract paths or visit any embedded links."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import random
import zipfile

import imagehash
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from src.paths import DATA, GRAPHS, METRICS
from src.preprocessing import MAX_BYTES, decode_screenshot, resize

SEED = 42
DEFAULT_BRANDS = ["dropbox", "microsoft", "paypal", "yahoo"]


def read_archive(path):
    rows, pixels = [], {}
    with zipfile.ZipFile(path) as archive:
        for info in sorted(archive.infolist(), key=lambda item: item.filename):
            parts = info.filename.split("/")
            if info.is_dir() or len(parts) < 3 or parts[-3] not in ("train", "val"):
                continue
            row = dict(path=info.filename, source="Phish-IRIS v1", original=parts[-3],
                       label=parts[-2].lower(), split="invalid", sha256="", phash="", group="")
            rows.append(row)
            try:
                if info.file_size > MAX_BYTES:
                    continue
                raw = archive.read(info)
                image = decode_screenshot(raw)
            except (ValueError, OSError, zipfile.BadZipFile):
                continue
            idx = len(rows) - 1
            pixels[idx] = resize(image)
            row.update(sha256=hashlib.sha256(raw).hexdigest(),
                       phash=str(imagehash.phash(image)), split="pending")
            if len(rows) % 400 == 0:
                print("Inspected", len(rows), flush=True)
    if not pixels:
        raise ValueError("No readable Phish-IRIS train/val screenshots found.")
    return rows, pixels


def group_duplicates(rows):
    """Join similar screenshots transitively. Keep one representative, preferring test."""
    valid = [i for i, row in enumerate(rows) if row["phash"]]
    parent = {i: i for i in valid}
    hashes = {i: int(rows[i]["phash"], 16) for i in valid}

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for pos, i in enumerate(valid):
        for j in valid[:pos]:
            if (hashes[i] ^ hashes[j]).bit_count() <= 4:
                parent[root(i)] = root(j)
    groups = defaultdict(list)
    for i in valid:
        rows[i]["group"] = root(i)
        groups[root(i)].append(i)
    for members in groups.values():
        ambiguous = len({rows[i]["label"] for i in members}) > 1
        for i in members:
            rows[i]["split"] = "conflict" if ambiguous else "duplicate"
        if not ambiguous:
            keep = min(members, key=lambda i: rows[i]["original"] != "val")
            row = rows[keep]
            row["split"] = "test" if row["original"] == "val" else "train"


def assign_splits(rows, brands):
    rng = random.Random(SEED)
    by_brand = defaultdict(list)
    for i, row in enumerate(rows):
        if row["split"] not in {"train", "test"}:
            continue
        if row["label"] == "other":
            # Legitimate pages may show one of our brands. Never label these as unknown.
            row["split"] = "review"
        elif row["label"] not in brands:
            row["split"] = "unknown_val" if row["original"] == "train" else "unknown_test"
        elif row["split"] == "train":
            by_brand[row["label"]].append(i)
    for brand in brands:
        indices = by_brand[brand]
        if len(indices) < 3 or not any(r["label"] == brand and r["split"] == "test" for r in rows):
            raise ValueError(f"Insufficient independent examples for {brand}. Review the inventory.")
        for i in rng.sample(indices, max(1, round(0.2 * len(indices)))):
            rows[i]["split"] = "validation"


def prepare(archive, brands):
    rows, pixels = read_archive(archive)
    group_duplicates(rows)
    print("Independent train images:", Counter(r["label"] for r in rows if r["split"] == "train"))
    print("Independent test images:", Counter(r["label"] for r in rows if r["split"] == "test"))
    assign_splits(rows, brands)
    for folder in (DATA, METRICS, GRAPHS):
        folder.mkdir(exist_ok=True, parents=True)
    with (DATA / "manifest.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    counts = {}
    for split in ("train", "validation", "test", "unknown_val", "unknown_test"):
        indices = [i for i, row in enumerate(rows) if row["split"] == split]
        if not indices:
            raise ValueError(f"Required split is empty: {split}")
        labels = [rows[i]["label"] for i in indices]
        counts[split] = dict(Counter(labels))
        np.savez(DATA / f"{split}.npz", x=np.stack([pixels[i] for i in indices]),
                 y=np.array([brands.index(b) if b in brands else -1 for b in labels]),
                 ids=np.array(indices))
    (DATA / "classes.json").write_text(json.dumps(brands), encoding="utf-8")
    summary = dict(source="Phish-IRIS v1", seed=SEED, brands=brands, counts=counts,
                   total=len(rows), original={s: dict(Counter(r["label"] for r in rows
                   if r["original"] == s)) for s in ("train", "val")},
                   status=dict(Counter(r["split"] for r in rows)),
                   exact_repeats=len(pixels) - len({r["sha256"] for r in rows if r["sha256"]}),
                   phash_max_distance=4, paired_urls=False)
    (METRICS / "dataset.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(summary)
    fig, ax = plt.subplots(figsize=(8, 3.5), layout="constrained")
    for n, split in enumerate(("train", "validation", "test")):
        ax.bar(np.arange(len(brands)) + (n - 1) * .24, [counts[split][b] for b in brands],
               .23, label=split.title(), color=["#1761b5", "#17adac", "#ed9834"][n])
    ax.set_xticks(range(len(brands)), brands)
    ax.set_ylabel("Independent screenshots")
    ax.legend()
    fig.savefig(GRAPHS / "distribution.png", dpi=145)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path, nargs="?", default=Path("data/raw/phish-iris.zip"))
    parser.add_argument("--brands", nargs="+", default=DEFAULT_BRANDS)
    args = parser.parse_args()
    prepare(args.archive, sorted(set(args.brands)))
