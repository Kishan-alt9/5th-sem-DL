"""Import pinned PhreshPhish research shards offline. Never visit captured addresses."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json

import numpy as np
import tldextract

from src.paths import DATA
from training.hosts360 import encode, hostname
from training.page360 import features

REV = "46b01e92e79aa08ff3f3c3577ae633cf42251d2b"
SHA = {
    "train": "9fa0362ef3864504ea76999205598c656266b56ccf3774b6c538ea4d952afe28",
    "test": "88c8c1a619dbf12bc13d9d150858e40eb191530d8012d35909ef0c90210ea5ef",
}
BASE = "https://huggingface.co/datasets/pekhope/phreshphish/resolve/" + REV + "/data/"
CACHE = DATA / "phresh"
suffix = tldextract.TLDExtract(suffix_list_urls=(), cache_dir=None)


SIZE = {"train": 335773010, "test": 384885203}


def fetch(split, tmp):
    """Resume only complete byte ranges from the pinned public archive."""
    import requests
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry

    total = SIZE[split]
    offset = tmp.stat().st_size if tmp.exists() else 0
    if offset > total:
        raise ValueError("Oversized partial archive")
    with requests.Session() as session:
        retry = Retry(total=3, backoff_factor=1, status_forcelist=(429, 500, 502, 503, 504))
        session.mount("https://", HTTPAdapter(max_retries=retry))
        with tmp.open("ab") as out:
            while offset < total:
                end = min(offset + 8 * 1024**2, total) - 1
                headers = {"Range": f"bytes={offset}-{end}"}
                with session.get(BASE + split + "_part_000.parquet", headers=headers,
                                 stream=True, timeout=120) as r:
                    if (r.status_code != 206 or
                            r.headers.get("Content-Range") != f"bytes {offset}-{end}/{total}"):
                        raise ValueError(f"Invalid byte range response ({r.status_code})")
                    data = r.content
                    if len(data) != end - offset + 1:
                        raise ValueError("Incomplete byte range")
                    out.write(data)
                    offset = end + 1


def archive(split, download):
    path = DATA.parent / "raw" / f"phresh_{split}.parquet"
    if not path.exists() and download:
        tmp = path.with_suffix(".download")
        fetch(split, tmp)
    else:
        tmp = path
    with tmp.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != SHA[split]:
            raise ValueError("Unexpected archive checksum")
    if tmp != path:
        tmp.replace(path)
    return path


def convert(row):
    label, url, html, lang = row
    if label not in ("phish", "benign"):
        raise ValueError("Unexpected source label")
    host = hostname((url or "").encode())
    if not host:
        return "bad_host"
    raw = (html or "").encode()
    if len(raw) > 2_000_000:
        return "oversize"
    counts, buckets = features(raw)
    if not any(counts) and not buckets:
        return "no_features"
    words = np.zeros(1024, dtype=np.uint8)
    words[buckets] = 1
    domain = suffix(host).top_domain_under_public_suffix or host
    return (int(label == "phish"), encode(host), counts, words,
            hashlib.sha256(domain.encode()).hexdigest(), hashlib.sha256(raw).hexdigest(),
            lang or "unknown")


def prepare(split, download=False):
    import pyarrow.parquet as pq
    path = archive(split, download)
    CACHE.mkdir(exist_ok=True)
    rows, rejected = [], Counter()
    columns = ["label", "url", "html", "lang"]
    with ProcessPoolExecutor(4) as pool:
        for batch in pq.ParquetFile(path).iter_batches(batch_size=64, columns=columns):
            items = zip(*(batch.column(k).to_pylist() for k in columns))
            for result in pool.map(convert, items, chunksize=4):
                if isinstance(result, str):
                    rejected[result] += 1
                else:
                    rows.append(result)
    names = ("y", "tokens", "dom", "text", "groups", "digest", "lang")
    arrays = {key: np.asarray(values, dtype=np.uint8 if i < 4 else str)
              for i, (key, values) in enumerate(zip(names, zip(*rows)))}
    if len(set(arrays["y"])) != 2:
        raise ValueError("Both labels required")
    np.savez_compressed(CACHE / split, **arrays, rejected=json.dumps(rejected), sha=SHA[split])
    print(split, len(rows), dict(rejected))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("split", choices=SHA)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    prepare(args.split, args.download)
