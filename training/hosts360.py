"""Read only local archive metadata. No network or raw URL logging."""
import getpass
import hashlib
from urllib.parse import urlsplit

import numpy as np
import pyzipper
from src.domain_verifier import parse_hostname
from training.features360 import ROOT, rows, stamp
from training.prepare_phish360 import pairs


def hostname(raw):
    try:
        text = raw.decode("utf-8-sig").strip()
        if not text:
            return ""
        address = urlsplit(text if "://" in text else "https://"+text)
        return parse_hostname(address.scheme+"://"+address.netloc)
    except ValueError:
        return ""


def encode(host):
    return list(host.encode("ascii")[-253:].rjust(253,b"\0"))


def prepare(password):
    import tldextract
    suffix = tldextract.TLDExtract(suffix_list_urls=(),cache_dir=None)
    with pyzipper.AESZipFile(ROOT.parents[1]/"raw"/"phish360.zip") as z:
        z.setpassword(password)
        paths = {}
        names = {n.lower():n for n in z.namelist() if n.lower().endswith("/url/url.txt")}
        for split,label,_ in pairs(z):
            key = label.filename.rsplit("/",2)[0].lower()+"/url/url.txt"
            paths.setdefault(split,[]).append(names[key])
        groups, tokens = [], []
        for r in rows():
            path = paths[r["split"]][int(r["index"])]
            raw = z.read(path) if z.getinfo(path).file_size <= 65536 else b""
            host = hostname(raw)
            domain = suffix(host).top_domain_under_public_suffix or host
            groups.append(hashlib.sha256(domain.encode()).hexdigest() if domain else "")
            tokens.append(encode(host))
    np.savez(ROOT/"hosts.npz", groups=np.array(groups), tokens=np.array(tokens,dtype="uint8"), stamp=stamp())
    print("Unusable hosts",groups.count(""))


if __name__ == "__main__":
    prepare(getpass.getpass("Dataset password: ").encode())
