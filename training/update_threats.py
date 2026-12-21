"""Optional bulk update. Never sends browsing data or connects to listed sites."""
import argparse
from pathlib import Path
import tempfile
import requests
from src.reputation import FEED, lookup, parse, MAX_SIZE, read

SOURCE = "https://cdn.jsdelivr.net/gh/hagezi/dns-blocklists@latest/wildcard/tif.mini-onlydomains.txt"


def download():
    with requests.get(SOURCE,stream=True,timeout=(4,10),allow_redirects=False) as response:
        if response.status_code != 200:
            raise ValueError("Download failed")
        payload = bytearray()
        for part in response.iter_content(65536):
            payload.extend(part)
            if len(payload)>MAX_SIZE:
                raise ValueError("Feed too big")
    return payload


def install(raw, path=FEED):
    if len(raw)>MAX_SIZE:
        raise ValueError("Feed too big")
    when, records = parse(raw.decode("utf-8-sig"))
    if lookup("",path)["entries"] and read(path,path.stat().st_mtime_ns)[0]>when:
        raise ValueError("Outdated download")
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as tmp:
        tmp.write(raw)
    Path(tmp.name).replace(path)
    print("Loaded",len(records),"HaGeZi TIF Mini entries.")


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--file",type=Path)
    args=parser.parse_args()
    try:
        if args.file:
            install(args.file.read_bytes())
        elif lookup("")["state"]!="current":
            install(download())
        print("Reputation cache:",lookup("")["state"])
    except (requests.RequestException, OSError, ValueError, KeyError) as exc:
        print("Threat list refresh failed.",type(exc).__name__,"Cache:",lookup("")["state"])
        raise SystemExit(1)
