"""Parse addresses as text. Exact matches only, with no DNS or web requests."""
import ipaddress
import json
import re
from urllib.parse import urlsplit

import idna

from src.paths import DOMAINS


def parse_hostname(url: str) -> str:
    if not url or len(url) > 4096 or any(c.isspace() or not c.isprintable() for c in url):
        raise ValueError("Enter a complete HTTP or HTTPS address without spaces.")
    if "\\" in url or re.search(r'%(?![a-fA-F0-9]{2})|[<>"{}\x60^|]', url):
        raise ValueError("Remove invalid characters from the address.")
    try:
        parts = urlsplit(url)
        host = parts.hostname
        port = parts.port  # Reading this property validates the range.
    except ValueError as exc:
        raise ValueError("Check the address, brackets and port number.") from exc
    if parts.scheme not in {"http", "https"} or not host:
        raise ValueError("Include http:// or https:// and a hostname.")
    if "@" in parts.netloc:
        raise ValueError("Do not enter credentials or user information.")
    if parts.netloc.endswith(":") or port == 0 or "%" in host:
        raise ValueError("Invalid port or encoded hostname.")
    if "[" in parts.netloc:
        if not re.fullmatch(r"\[[0-9a-fA-F:.]+\](?::[0-9]+)?", parts.netloc):
            raise ValueError("Invalid IPv6 address.")
        return ipaddress.IPv6Address(host).compressed
    try:
        host = idna.encode(host, uts46=True, std3_rules=True).decode("ascii").removesuffix(".")
    except idna.IDNAError as exc:
        raise ValueError("Invalid hostname. Check its spelling and punctuation.") from exc
    if re.fullmatch(r"(?:0x[0-9a-f]+|[0-9]+)", host.split(".")[-1]):
        try:
            return str(ipaddress.IPv4Address(host))
        except ValueError as exc:
            raise ValueError("Use standard dotted IPv4 notation.") from exc
    return host


def reviewed_hosts(brand: str | None, path=DOMAINS) -> tuple[str, ...]:
    if not brand:
        return ()
    try:
        entry = json.loads(path.read_text(encoding="utf-8"))[brand]
        hosts = entry["hosts"]
        if isinstance(hosts, list) and all(isinstance(h, str) and h and
                parse_hostname("https://" + h) == h for h in hosts):
            return tuple(hosts)
    except (OSError, KeyError, TypeError, ValueError):
        pass
    return ()
