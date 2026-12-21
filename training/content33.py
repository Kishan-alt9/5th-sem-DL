"""Extract ordered, hashed public copy from the approved training shard only."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from html.parser import HTMLParser
import hashlib
import json
import re
import unicodedata

import numpy as np

from src.paths import METRICS
from training.phresh import archive, CACHE, SHA

WIDTH = 96
BUCKETS = 8192
BLOCKED = {"script", "style", "textarea", "template", "noscript", "svg", "select"}
CUES = {"title", "h1", "h2", "h3", "label", "button", "p"}
VOID = set("area base br col embed hr img input link meta param source track wbr".split())


class Copy(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stack = []
        self.chunks = []

    def handle_starttag(self, tag, attrs):
        if tag in VOID:
            return
        if len(self.stack) > 256:
            raise ValueError("Too deep")
        a = dict(attrs)
        hidden = (tag in BLOCKED or "hidden" in a or a.get("aria-hidden") == "true"
                  or "contenteditable" in a or (self.stack and self.stack[-1][1]))
        cue = tag in CUES or a.get("role") in ("heading", "button")
        self.stack.append((tag, bool(hidden), cue or bool(self.stack and self.stack[-1][2])))

    def handle_endtag(self, tag):
        for i in range(len(self.stack)-1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def handle_data(self, text):
        if self.stack and self.stack[-1][2] and not self.stack[-1][1] and len(self.chunks) < 160:
            if text.strip():
                self.chunks.append(text[:300])


def tokens(html):
    parser = Copy()
    result = np.zeros(WIDTH, np.int32)
    try:
        parser.feed(html)
        parser.close()
    except (AssertionError, ValueError, RecursionError):
        return result
    text = unicodedata.normalize("NFKC", " ".join(parser.chunks)).casefold()
    text = re.sub(r"\S*(?:@|://|www\.)\S*", " ", text)
    for i, word in enumerate(re.findall(r"[^\W\d_]{2,32}", text)[:WIDTH]):
        digest = hashlib.blake2s(word.encode(), digest_size=4).digest()
        result[i] = 1 + int.from_bytes(digest, "little") % (BUCKETS - 1)
    return result


def key(p, i):
    return tuple(p[k][i].tobytes() for k in ("groups", "tokens", "dom", "text", "y"))


def prepare():
    import pyarrow.parquet as pq
    n = json.loads((METRICS / "phase31.json").read_text())["original_train"]["rows"]
    with np.load(CACHE / "combined_train.npz") as d:
        selected = {k: d[k][n:] for k in d.files}
    with np.load(CACHE / "train.npz") as d:
        if d["sha"] != SHA["train"]:
            raise ValueError("Unexpected source")
        p = {k: d[k] for k in d.files}
    wanted = {key(selected, i): i for i in range(len(selected["y"]))}
    if len(wanted) != len(selected["y"]):
        raise ValueError("Ambiguous sample key")
    indices = {}
    for i, digest in enumerate(p["digest"]):
        j = wanted.get(key(p, i))
        if j is not None:
            indices.setdefault(digest, set()).add(j)
    matches = Counter(key(p, i) for i in range(len(p["y"])))
    valid = np.array([matches[key(selected, j)] == 1 for j in range(len(wanted))])
    x = np.zeros((len(wanted), WIDTH), np.int32)
    seen = set()
    with ProcessPoolExecutor(4) as pool:
        for batch in pq.ParquetFile(archive("train", False)).iter_batches(batch_size=64, columns=["html"]):
            jobs = {}
            for html in batch.column(0).to_pylist():
                digest = hashlib.sha256((html or "").encode()).hexdigest()
                for j in indices.get(digest, ()):
                    if valid[j] and j not in seen:
                        jobs[j] = html
                        seen.add(j)
            for j, vector in zip(jobs, pool.map(tokens, jobs.values(), chunksize=4)):
                x[j] = vector
    if len(seen) != valid.sum():
        raise ValueError("Training shard alignment failed")
    x = x[valid]
    selected = {k: v[valid] for k, v in selected.items()}
    np.savez_compressed(CACHE / "content_train", **selected, sequence=x)
    print("Rows, nonempty sequences, available headings:", len(x), x.any(1).sum(),
          selected["text"].any(1).sum())


if __name__ == "__main__":
    prepare()
