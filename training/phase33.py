"""Offline text ablation on PhreshPhish training data only. No export to live scans."""
import os
import json

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold
from threadpoolctl import threadpool_limits

from src.paths import METRICS
from src.fusion import forward, inputs, networks
from training.compare360 import predict, threshold
from training.content33 import WIDTH, BUCKETS, CACHE


def folds(y, domains, sequences):
    # Connect identical non-empty sequences even across different domain names.
    parent = list(range(len(y)))

    def root(i):
        while i != parent[i]:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    owners = {}
    for i, (domain, seq) in enumerate(zip(domains, sequences)):
        keys = [domain]
        if seq.any():
            keys.append(seq.tobytes())
        for key in keys:
            parent[root(i)] = root(owners.setdefault(key, i))
    groups = [root(i) for i in range(len(y))]
    splitter = StratifiedGroupKFold(5, shuffle=True, random_state=42)
    parts = [idx for _, idx in splitter.split(y, y, groups)]
    for i in range(5):
        fit = np.concatenate([parts[(i+j) % 5] for j in (2, 3, 4)])
        yield fit, parts[(i+1) % 5], parts[i]


def neural(kind, seq, y, fit, seed):
    import tensorflow as tf
    from tensorflow import keras
    L = keras.layers
    keras.backend.clear_session()
    keras.utils.set_random_seed(seed)
    ids = keras.Input((WIDTH,), dtype="int32")
    embedded = L.Embedding(BUCKETS, 24)(ids)
    if kind == "cnn":
        z = L.Conv1D(32, 3, padding="same", activation="relu")(embedded)
        z = L.GlobalMaxPooling1D()(z)
    elif kind == "transformer":
        pos = np.arange(WIDTH)[:, None] / np.power(10000., np.arange(0, 24, 2) / 24)
        pos = np.column_stack((np.sin(pos), np.cos(pos))).astype(np.float32)
        z = embedded + tf.constant(.05 * pos[None])
        valid = keras.ops.not_equal(ids, 0)
        attn = L.MultiHeadAttention(num_heads=2, key_dim=12)(
            z, z, attention_mask=keras.ops.expand_dims(valid, 1))
        z = L.LayerNormalization()(z + attn)
        ff = L.Dense(24)(L.Dense(48, activation="relu")(z))
        z = L.LayerNormalization()(z + ff)
        z = L.GlobalAveragePooling1D()(z, mask=valid)
    else:
        raise ValueError(kind)
    model = keras.Model(ids, L.Dense(1, activation="sigmoid")(L.Dropout(.3)(z)))
    model.compile(optimizer="adam", loss="binary_crossentropy")
    available = seq.any(axis=1)
    train = fit[available[fit]]
    model.fit(seq[train], y[train], epochs=6, batch_size=64, verbose=0)
    scores = np.zeros(len(y))
    scores[available] = model.predict(seq[available], verbose=0, batch_size=128).ravel()
    return scores


def fit_linear(seq, y, fit):
    docs = np.asarray([" ".join(map(str, row[row > 0])) for row in seq])
    train = fit[seq[fit].any(1)]
    vec = TfidfVectorizer(token_pattern=r"\d+", ngram_range=(1, 2), min_df=2)
    clf = LogisticRegression(C=4).fit(vec.fit_transform(docs[train]), y[train])
    return vec, clf, docs


def linear(seq, y, fit):
    vec, clf, docs = fit_linear(seq, y, fit)
    return clf.predict_proba(vec.transform(docs))[:, 1]


def classify(y, features, cal, check):
    # Fit the same lightweight combiner for each subset on independent base scores.
    clf = LogisticRegression(C=4).fit(features[cal], y[cal])
    scores = clf.predict_proba(features)[:, 1]
    cutoff = threshold(y[cal], scores[cal], .05)
    return scores[check] >= cutoff


def counts(y, warn):
    return dict(caught=int(warn[y == 1].sum()), missed=int((~warn[y == 1]).sum()),
                false_alarms=int(warn[y == 0].sum()), recall=float(warn[y == 1].mean()),
                false_alarm_rate=float(warn[y == 0].mean()))


def experiment():
    with np.load(CACHE / "content_train.npz") as data:
        y, domains, seq, dom, words, hosts = [data[k] for k in
            ("y", "groups", "sequence", "dom", "text", "tokens")]
    page = networks("page360")
    h = predict("hostname", hosts)
    d = forward(page["dom"], np.log1p(dom.astype(float)))
    t = forward(page["text"], words)
    x = inputs(h, d, t, dom, words.any(1))
    base = x[:, [0, 1, 3, 5, 6, 7]]
    variants = {"address_only": x[:, [0]], "structure_and_forms": base[:, 1:],
                "no_text": base, "existing_headings": x}
    predictions = {}
    for i, (fit, cal, check) in enumerate(folds(y, domains, seq)):
        print("Fold", i+1, len(fit), len(cal), len(check), flush=True)
        for name in ("linear", "cnn", "transformer"):
            scores = linear(seq, y, fit) if name == "linear" else neural(name, seq, y, fit, 42+i)
            available = seq.any(1)
            signal = np.column_stack((scores * available, available))
            variants[name] = np.column_stack((base, signal))
            if name in ("linear", "transformer"):
                variants[name + "_only"] = signal
                variants[name + "_address"] = np.column_stack((base[:, 0], signal))
                variants[name + "_structure"] = np.column_stack((base[:, 1:], signal))
        for name, features in variants.items():
            pred = predictions.setdefault(name, np.zeros(len(y), dtype=bool))
            pred[check] = classify(y, features, cal, check)
    report = dict(rows=len(y), phishing=int(y.sum()), domains=len(set(domains)),
                  headings=int(words.any(1).sum()), content=int(seq.any(1).sum()),
                  comparison={k: counts(y, v) for k, v in predictions.items()})
    # Separately replay the installed fusion network without fitting on these pages.
    net = networks("fusion360")["page"]
    masked = x.copy()
    masked[:, [2, 4]] = 0
    report["fixed_fusion"] = {name: counts(y, forward(net, a) >= net["review"])
                              for name, a in (("installed", x), ("masked_headings", masked))}
    print(json.dumps(report, indent=2))
    (METRICS / "phase33.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    os.environ.setdefault("TF_NUM_INTRAOP_THREADS", "4")
    os.environ.setdefault("TF_NUM_INTEROP_THREADS", "2")
    with threadpool_limits(1):
        experiment()
