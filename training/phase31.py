"""Build development inputs and an isolated external benchmark without fitting models."""
from collections import Counter, defaultdict
import json

import numpy as np

from src.paths import METRICS
from training.compare360 import load
from training.features360 import ROOT, stamp
from training.phresh import CACHE, SHA

KEYS = ("y", "tokens", "dom", "text", "groups")


def signatures(p):
    # Exact model-visible page features, even when a page moves between hosts.
    return [d.tobytes() + w.tobytes() for d, w in zip(p["dom"], np.packbits(p["text"], axis=1))]


def select(p, forbidden_groups, forbidden_pages, forbidden_html):
    pages = signatures(p)
    labels = defaultdict(set)
    for digest, y in zip(p["digest"], p["y"]):
        labels[digest].add(y)
    keep, removed = [], Counter()
    seen = set()
    for i, (group, page, digest) in enumerate(zip(p["groups"], pages, p["digest"])):
        if group in forbidden_groups:
            removed["domain_overlap"] += 1
        elif digest in forbidden_html or page in forbidden_pages:
            removed["page_overlap"] += 1
        elif len(labels[digest]) > 1:
            removed["conflicting_html"] += 1
        elif digest in seen or (group, page) in seen:
            removed["duplicate"] += 1
        else:
            seen.update((digest, (group, page)))
            keep.append(i)
    return np.asarray(keep, dtype=int), dict(removed)


def profile(p):
    phish = p["y"] == 1
    password = p["dom"][:, 2] > 0
    heading = p["text"].any(axis=1)
    return dict(rows=len(phish), domains=len(set(p["groups"])),
                legitimate=int((~phish).sum()), phishing=int(phish.sum()),
                legitimate_password=int((~phish & password).sum()),
                legitimate_password_no_heading=int((~phish & password & ~heading).sum()),
                legitimate_no_heading=int((~phish & ~heading).sum()),
                phishing_no_password=int((phish & ~password).sum()))


def subset(p, idx):
    return {k: p[k][idx] for k in KEYS}


def build():
    y, tokens, (train, dev, test), _ = load()
    with np.load(ROOT / "pages.npz") as pages, np.load(ROOT / "hosts.npz") as hosts:
        if pages["stamp"] != stamp():
            raise ValueError("Stale page cache")
        old = dict(y=y.astype(np.uint8), tokens=tokens, groups=hosts["groups"],
                   dom=pages["dom"], text=pages["text"])
    groups, pages_seen, html = set(old["groups"]), set(signatures(old)), set()
    base = subset(old, train)
    report = {"original_train": profile(base), "development": len(dev), "original_test": len(test)}
    # The external test has priority over new training rows. Never move a row between splits.
    for split in ("test", "train"):
        with np.load(CACHE / f"{split}.npz") as data:
            if data["sha"] != SHA[split]:
                raise ValueError("Wrong archive revision")
            p = {key: data[key] for key in data.files}
        idx, removed = select(p, groups, pages_seen, html)
        added = subset(p, idx)
        if len(set(added["y"])) != 2:
            raise ValueError("Missing label after filtering")
        rejected = json.loads(str(p["rejected"]))
        report[split] = dict(raw=len(p["y"]) + sum(rejected.values()), rejected=rejected,
                             removed=removed, kept=profile(added))
        if split == "test":
            groups.update(p["groups"])
            pages_seen.update(signatures(p))
            html.update(p["digest"])
            holdout = added
        else:
            report[split]["languages"] = dict(Counter(p["lang"][idx].tolist()).most_common())
    combined = {k: np.concatenate([base[k], added[k]]) for k in KEYS}
    report["combined_train"] = profile(combined)
    validation = subset(old, dev)
    if set(combined["groups"]) & (set(validation["groups"]) | set(holdout["groups"]) |
                                 set(old["groups"][test])):
        raise ValueError("Training domain leakage")
    for name, batch in (("development", validation), ("external_test", holdout),
                        ("combined_train", combined)):
        np.savez_compressed(CACHE / name, **batch)
    (METRICS / "phase31.json").write_text(json.dumps(report, indent=2) + "\n")
    print(report)


if __name__ == "__main__":
    build()
