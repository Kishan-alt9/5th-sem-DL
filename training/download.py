"""Download only the official CC BY 4.0 research ZIP, never any sample address."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
import time
import zipfile

import requests

URL = "https://data.mendeley.com/public-api/zip/tk4fkswtj5/download/1"
TOTAL = 798930091
CHUNK = 8 * 1024 * 1024


def download(folder):
    folder.mkdir(exist_ok=True, parents=True)
    output = folder / "phish-iris.zip"
    if output.is_file():
        print("Archive already present", output)
        return
    parts = folder / "chunks"
    parts.mkdir(exist_ok=True)
    # Use a single short-lived public download redirect, without logging its query.
    response = requests.get(URL, headers={"Range": "bytes=0-0"}, timeout=45)
    response.raise_for_status()
    if response.headers.get("Content-Range") != f"bytes 0-0/{TOTAL}":
        raise RuntimeError("Archive changed. Check the published version before continuing.")

    def fetch(start):
        end = min(start + CHUNK, TOTAL) - 1
        part = parts / f"{start}.part"
        if part.exists() and part.stat().st_size == end - start + 1:
            return part
        for attempt in range(4):
            try:
                r = requests.get(response.url, headers={"Range": f"bytes={start}-{end}"}, timeout=100)
                if r.status_code == 206 and len(r.content) == end - start + 1 and (
                    r.headers.get("Content-Range") == f"bytes {start}-{end}/{TOTAL}"
                ):
                    part.write_bytes(r.content)
                    print("Downloaded chunk", start // CHUNK + 1, flush=True)
                    return part
            except requests.RequestException:
                pass
            time.sleep(2 ** attempt)
        raise RuntimeError(f"Could not retrieve bytes {start}-{end}. Re-run to resume.")

    with ThreadPoolExecutor(max_workers=5) as pool:
        files = list(pool.map(fetch, range(0, TOTAL, CHUNK)))
    pending = folder / "assembled.zip.part"
    with pending.open("wb") as target:
        for part in files:
            target.write(part.read_bytes())
    with zipfile.ZipFile(pending) as archive:
        if archive.testzip() is not None:
            raise RuntimeError("Archive integrity check failed.")
    if not output.exists():
        pending.rename(output)
    for part in files:
        part.unlink()
    print(output)


if __name__ == "__main__":
    download(Path(sys.argv[1] if len(sys.argv) > 1 else "data/raw"))
