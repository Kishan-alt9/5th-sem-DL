"""Independent site checks shared by the dashboard and extension."""
from functools import lru_cache
import json
import math
from urllib.parse import urlsplit

from src import reputation
from src.domain_verifier import parse_hostname
from src.paths import MODELS
from src.preprocessing import model_input, resize


@lru_cache(maxsize=1)
def load_screen(model_stamp, meta_stamp):
    from tensorflow import keras
    data = json.loads((MODELS/"screen.json").read_text())
    threshold = float(data["threshold"])
    advisory = float(data.get("advisory",{}).get("threshold",threshold))
    if not 0 < advisory <= threshold <= 1:
        raise ValueError("Bad threshold")
    model = keras.models.load_model(MODELS/"screen.keras", compile=False, safe_mode=True)
    return model, threshold, advisory


def page_signal(image):
    if image is None:
        return {"state":"not requested"}
    try:
        model, cutoff, advisory = load_screen((MODELS/"screen.keras").stat().st_mtime_ns,
                                    (MODELS/"screen.json").stat().st_mtime_ns)
        score = float(model(model_input(resize(image)[None]), training=False).numpy()[0,0])
        if not math.isfinite(score) or not 0 <= score <= 1:
            raise ValueError("Invalid output")
        state = "elevated" if score >= cutoff else "review" if score >= advisory else "below cutoff"
        return {"state":state,"score":score,"threshold":cutoff,"advisory":advisory}
    except Exception:
        return {"state":"unavailable"}


def inspect_site(url, image=None, brand_report=None):
    host = parse_hostname(url)
    feed = reputation.lookup(host)
    visual = page_signal(image)
    insecure = urlsplit(url).scheme == "http"
    mismatch = brand_report and brand_report.decision == "Possible impersonation"
    match = brand_report and brand_report.decision == "No mismatch detected"
    if feed["matched"]:
        title = "Threat list match"
        reason = "HaGeZi TIF Mini lists this domain or a parent domain. Leave the page and avoid downloads."
        level = "alert"
    elif mismatch:
        title, reason, level = "Possible impersonation", brand_report.reason, "warning"
    elif insecure:
        title, reason, level = "Unencrypted connection", "Avoid entering sensitive information over HTTP.", "warning"
    elif visual["state"] == "elevated" and not match:
        title = "Review this page"
        reason = "The layout resembles historical phishing examples. Legitimate login pages can look similar."
        level = "warning"
    elif match and visual["state"] == "elevated":
        title, reason, level = "Mixed signals", "The reviewed hostname matches, but the page looks like older phishing examples. Verify independently.", "warning"
    elif visual["state"] == "review" and not match:
        title, level = "Check the address", "warning"
        reason = "Some layout features resemble phishing examples. Verify the address independently before signing in."
    elif feed["state"] != "current":
        title, reason, level = "Limited check", "The threat list is missing or outdated. Refresh it before relying on the result.", "warning"
    elif image is not None and visual["state"]=="unavailable":
        title, reason, level = "Domain check only", "The page model could not run.", "warning"
    else:
        title = "No list match" if image is None else "No clear warning"
        reason = "No listed domain found. A new threat or a harmful page on a shared domain can still be missed."
        level = "neutral"
    return dict(title=title,level=level,reason=reason,feed=feed,visual=visual,http=insecure,
                host=host)
