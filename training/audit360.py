"""Offline replay of frozen Phish360 models. Publish only aggregate counts."""
import csv
import json
from collections import Counter

import numpy as np
from threadpoolctl import threadpool_limits

from src.fusion import forward, inputs, networks
from src.paths import METRICS
from training.compare360 import load, predict
from training.features360 import ROOT, stamp


def outcomes(y, scores, cutoff):
    warn = scores >= cutoff
    return dict(tp=int(warn[y == 1].sum()), fn=int((~warn[y == 1]).sum()),
                fp=int(warn[y == 0].sum()), tn=int((~warn[y == 0]).sum()))


def describe(y, x, groups, net):
    scores = forward(net, x)
    result = {key: outcomes(y, scores, net[key]) for key in ("review", "strong")}
    result["domains"] = len(set(groups))
    result["slices"] = {}
    for label, flag in (("heading", x[:, 4]), ("password", x[:, 5]),
                        ("hidden_form", x[:, 6]), ("embedded_form", x[:, 7]),
                        ("hostname_score_ge_half", x[:, 0] >= .5),
                        ("dom_score_ge_half", x[:, 1] >= .5)):
        for value in (0, 1):
            mask = flag == value
            result["slices"][f"{label}_{value}"] = outcomes(y[mask], scores[mask], net["review"])
    for heading in (0, 1):
        for password in (0, 1):
            mask = (x[:, 4] == heading) & (x[:, 5] == password)
            key = f"heading_{heading}_password_{password}"
            result["slices"][key] = outcomes(y[mask], scores[mask], net["review"])
    wrong = (scores >= net["review"]) != y
    for name, cls in (("misses", 1), ("false_alarms", 0)):
        mask = wrong & (y == cls)
        counts = Counter(groups[mask])
        result[name] = dict(domains=len(counts), largest_domain=max(counts.values(), default=0),
                            within_005=int((np.abs(scores[mask] - net["review"]) <= .05).sum()))
    # Compare on the same rows, using the missing-heading convention used in fitting.
    masked = x.copy()
    masked[:, [2, 4]] = 0
    alt = forward(net, masked) >= net["review"]
    result["without_heading"] = dict(
        misses_fixed=int((wrong & alt & (y == 1)).sum()),
        new_misses=int((~wrong & ~alt & (y == 1)).sum()),
        false_alarms_fixed=int((wrong & ~alt & (y == 0)).sum()),
        new_false_alarms=int((~wrong & alt & (y == 0)).sum()))
    return result


def replay():
    with (ROOT / "audit.csv").open(newline="") as f:
        screening = Counter(r["similar_earlier"] for r in csv.DictReader(f) if r["split"] == "test")
    y, tokens, (train, dev, test), audit = load()
    with np.load(ROOT / "pages.npz") as p, np.load(ROOT / "hosts.npz") as h:
        if p["stamp"] != stamp():
            raise ValueError("Stale page cache")
        groups = h["groups"]
        if set(groups[test]).intersection(groups[np.r_[train, dev]]):
            raise ValueError("Domain overlap")
        counts, words = p["dom"][test], p["text"][test]
    branches = networks("page360")
    net = networks("fusion360")["page"]
    host = predict("hostname", tokens[test])
    with threadpool_limits(1):
        dom = forward(branches["dom"], np.log1p(counts.astype(float)))
        text = forward(branches["text"], words)
        x = inputs(host, dom, text, counts, words.any(axis=1))
        keep = x[:, 3:5].any(axis=1)
        report = describe(y[test][keep], x[keep], groups[test][keep], net)
    baseline = json.loads((METRICS / "fusion360.json").read_text())
    for key in ("review", "strong"):
        if net[key] != baseline[key]["cutoff"] or any(
                baseline[key]["test"][k] != v for k, v in report[key].items()):
            raise ValueError(f"Frozen {key} results changed")
    report["source"] = dict(official_test=sum(screening.values()), excluded=screening["excluded"],
                            similar=screening["1"], before_page_filter=len(test),
                            missing_page=int((~keep).sum()), evaluated=int(keep.sum()),
                            development_removed=audit["removed_development"])
    return report


if __name__ == "__main__":
    result = json.dumps(replay(), indent=2) + "\n"
    (METRICS / "audit360.json").write_text(result, encoding="utf-8")
    print(result)
