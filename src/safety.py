"""Risk decisions use offline models. Optional visual identity is separate evidence."""
from ipaddress import ip_address
from urllib.parse import urlsplit

import tldextract

from src.domain_verifier import parse_hostname
from src.fusion import analyze_page
from src.page_models import hostname_signal, paired, visual_signal

# Force the bundled suffix snapshot, including multi-part suffixes. No network or disk cache.
suffix = tldextract.TLDExtract(suffix_list_urls=(), cache_dir=None, include_psl_private_domains=True)


def domain_parts(host):
    """Find a complete domain nested before the actual domain, regardless of brand."""
    try:
        ip_address(host)
        return host, None
    except ValueError:
        pass
    parsed = suffix(host)
    root = parsed.top_domain_under_public_suffix or ".".join(host.split(".")[-2:])
    prefix = host[:-len(root)].rstrip(".").split(".")
    for end in range(len(prefix), 1, -1):
        inner = suffix(".".join(prefix[:end])).top_domain_under_public_suffix
        if inner and inner != root:
            return root, inner
    return root, None


def verdict(site, report):
    host, combined, visual = site["address"], site["combined"], site["visual"]
    behavior = site["behavior"]
    if behavior.get("insecurePassword"):
        return "alert", "High risk", "A password form points to an unencrypted destination. Do not enter credentials."
    if behavior.get("targetChanged") and behavior.get("externalPassword"):
        return "alert", "High risk", "A password form changed its destination and an external destination was observed."
    if site["nested"]:
        return "warning", "Misleading address", (site["nested"] + " appears before the actual ending, "
                + site["domain"] + ". Check the address independently before signing in.")
    if site["http"]:
        return "warning", "Unencrypted connection", "Avoid entering passwords or payment details over HTTP."
    if report and report.decision == "Possible impersonation":
        return "warning", "Possible impersonation", "The screenshot resembles a known login on an unrecognized host. Verify independently."
    if combined["state"] == "elevated":
        if combined["model"] == "page":
            return "alert", "High risk", "The combined page model found strong phishing patterns. Avoid entering credentials."
        return "alert", "High risk", "The combined address and screenshot score reached the warning cutoff. Verify independently."
    if behavior.get("targetChanged"):
        return "warning", "Suspicious activity", "A password form changed destination. Check where it sends information."
    if behavior.get("externalPassword"):
        return "warning", "Check the sign-in destination", "A password form points to another origin. Verify the sign-in provider."
    if combined["state"] == "review":
        return "warning", "Suspicious patterns", "The combined score reached the review cutoff. Check the address before signing in."
    if combined["state"] == "below cutoff":
        return "neutral", "Low risk signals", "The combined score stayed below the review cutoff. This cannot verify a site's safety."
    if host["state"] == "elevated":
        return "warning", "Suspicious address", "The hostname CNN found unusual patterns. Check the domain independently."
    if visual["state"] in ("review", "elevated"):
        return "warning", "Review this page", "The layout resembles historical phishing examples. Some checks were unavailable."
    if host["state"] == "unavailable" or visual["state"] == "unavailable" or combined["state"] == "unavailable":
        return "partial", "Scan incomplete", "A local model or page input was unavailable. No full assessment was possible."
    return "partial", "Address only", "No strong address warning. The page itself has not been assessed."


def inspect_site(url, image=None, brand_report=None, page=None):
    host = parse_hostname(url)
    domain, nested = domain_parts(host)
    address = hostname_signal(host)
    visual = visual_signal(image)
    site = dict(host=host, domain=domain, nested=nested, http=urlsplit(url).scheme == "http",
                address=address, visual=visual)
    if page is not None:
        site.update(analyze_page(page, address))
    else:
        site.update({key: {"state": "not requested"} for key in ("dom", "text", "behavior")})
        site["combined"] = paired(address, visual)
    site["level"], site["title"], site["reason"] = verdict(site, brand_report)
    return site
