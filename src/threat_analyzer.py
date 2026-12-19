"""Keep brand recognition and the address rule independent."""
from dataclasses import dataclass

from src.domain_verifier import parse_hostname, reviewed_hosts
from src.paths import DOMAINS


@dataclass(frozen=True)
class Report:
    decision: str
    reason: str
    action: str
    hostname: str = ""
    expected: tuple[str, ...] = ()


def assess(url: str, brand: str | None, *, config=DOMAINS, unavailable="") -> Report:
    try:
        host = parse_hostname(url)
    except ValueError as exc:
        return Report("Invalid input", str(exc), "Check the URL and try again.")
    expected = reviewed_hosts(brand, config)
    if not expected:
        reason = unavailable or ("No reviewed hosts for this brand." if brand else
                                 "Unknown brand. The visual evidence is insufficient.")
        return Report("Unable to verify", reason, "Open the official app independently.", host)
    if host in expected:
        return Report("No mismatch detected", "The hostname exactly matches a listed entry.",
                      "A match cannot establish safety. Check the full address before signing in.",
                      host, expected)
    return Report("Possible impersonation", "This hostname is absent from the reviewed list.",
                  "Avoid entering credentials. Use the official app or a trusted bookmark.",
                  host, expected)
