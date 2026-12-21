"""Prepare Phish360 locally. Never extract archived web content or store the password."""
import argparse
from collections import Counter
import csv
import getpass
import hashlib
from pathlib import Path

import imagehash
import numpy as np
import pyzipper

from src.paths import DATA
from src.preprocessing import decode_screenshot, resize, MAX_BYTES

COUNTS = {"trainval": 7977, "test": 2771}


def pairs(z):
    names = set(z.namelist())
    if len(names) != len(z.infolist()):
        raise ValueError("Duplicate archive entries")
    result = []
    for split, count in COUNTS.items():
        roots = sorted(n[:-len("Label/label.txt")] for n in names
                       if n.startswith(f"Phish360/{split}/") and n.endswith("/Label/label.txt"))
        if len(roots) != count:
            raise ValueError("Unexpected split count")
        for root in roots:
            label = z.getinfo(root+"Label/label.txt")
            image = z.getinfo(root+"SCREEN-SHOT/screen_shoot.png")
            if label.file_size > 1024 or image.file_size > 20 * 1024**2:
                raise ValueError("Oversize label or screenshot")
            result.append((split, label, image))
    return result


def prepare(archive, password):
    dest = DATA/"phish360"
    dest.mkdir(exist_ok=True)
    with (DATA/"manifest.csv").open(newline="") as f:
        prior = [int(r["phash"],16) for r in csv.DictReader(f) if r["phash"]]
    counts = Counter()
    with pyzipper.AESZipFile(archive) as z:
        z.setpassword(password)
        entries = pairs(z)
        with (dest/"audit.csv.part").open("w",newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["split","index","label","sha256","phash","similar_earlier"])
            for split, size in COUNTS.items():
                pixels = np.lib.format.open_memmap(dest/(split+".npy.part"), mode="w+",
                                                   dtype="uint8", shape=(size,224,224,3))
                for i, (_,label,image) in enumerate(e for e in entries if e[0]==split):
                    value = z.read(label).decode("utf-8-sig").strip().lower()
                    folder = label.filename.split("/")[2].lower()
                    prefix, _, suffix = folder.partition("_")
                    if not value or (folder.startswith("l") and value != "legitimate") or (
                            folder.startswith("p") and value not in ("phish",suffix)) or prefix[0] not in "lp":
                        counts[split,"excluded","label"] += 1
                        writer.writerow([split,i,"uncertain","","","excluded"])
                        continue
                    value = "phish" if folder.startswith("p") else "legitimate"
                    raw = z.read(image)
                    try:
                        decoded = decode_screenshot(raw)
                    except ValueError:
                        counts[split,"excluded",str(len(raw)>MAX_BYTES)] += 1
                        writer.writerow([split,i,value,hashlib.sha256(raw).hexdigest(),"","excluded"])
                        continue
                    ph = int(str(imagehash.phash(decoded)),16)
                    similar = any((ph ^ old).bit_count() <= 4 for old in prior)
                    prior.append(ph)
                    counts[split,value,similar] += 1
                    pixels[i] = resize(decoded)
                    writer.writerow([split,i,value,hashlib.sha256(raw).hexdigest(),f"{ph:016x}",int(similar)])
                    if i % 500 == 0:
                        print(split,i,flush=True)
                pixels.flush()
                del pixels
    for name in ("trainval.npy","test.npy","audit.csv"):
        (dest/(name+".part")).replace(dest/name)
    print(counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive",type=Path)
    prepare(parser.parse_args().archive,getpass.getpass("Publisher ZIP password: ").encode())
