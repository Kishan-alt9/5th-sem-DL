"""Local inference. No page retrieval, request logging or image storage."""
import base64
from dataclasses import asdict
from io import BytesIO
import json
from functools import lru_cache
from threading import Lock
import re

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse
from src.paths import ROOT, METRICS, MODELS
from starlette.middleware.trustedhost import TrustedHostMiddleware
from src.brand_classifier import load_classifier, identify
from src.domain_verifier import parse_hostname, reviewed_hosts
from src.preprocessing import MAX_BYTES, decode_screenshot
from src.threat_analyzer import assess
from src.safety import inspect_site
from src.fusion import parse_page
from src.references import suggest

try:
    from fastapi import FastAPI  # pyright: ignore[reportMissingImports]
except ModuleNotFoundError as exc:
    if exc.name != "fastapi":
        raise
    from starlette.applications import Starlette
    app = Starlette()
else:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1"])
classifier = lru_cache(maxsize=1)(load_classifier)


@lru_cache(maxsize=1)
def expanded():
    return load_classifier(MODELS / "brands360")


lock = Lock()


def reply(data, status=200):
    return JSONResponse(data, status_code=status, headers={"Cache-Control": "no-store"})


def infer(raw, url, explain=False, page=None):
    try:
        image = decode_screenshot(raw)
    except ValueError as error:
        return reply({"error": str(error)}, 400)
    try:
        with lock:
            result, model = identify(image, expanded, classifier)
    except Exception:
        return reply({"hostname":parse_hostname(url), "brand":None,
                      "decision":"Brand model unavailable", "site":inspect_site(url, image, page=page)})
    hint = None
    if result.brand is None and len(model[1]) <= 4:
        try:
            with lock:
                hint = suggest(image, model)
        except Exception:
            # A missing or incompatible optional reference bank cannot cancel a scan.
            pass
    report = assess(url, result.brand)
    overlay = None
    if explain and result.brand:
        try:
            from src.explain import grad_cam
            with lock:
                preview = grad_cam(image, model, result.brand)
            if preview is not None:
                buffer = BytesIO()
                preview.save(buffer, format="JPEG", quality=90)
                overlay = base64.b64encode(buffer.getvalue()).decode("ascii")
        except Exception:
            # A failed explanation must not erase the scan itself.
            pass
    # Independent of the model scores. Keep missing entries distinct from mismatches.
    checks = {}
    for label in model[1]:
        hosts = reviewed_hosts(label)
        if hosts:
            checks[label] = {"match": report.hostname in hosts, "hosts": hosts}
    return reply({**asdict(report), **asdict(result), "threshold": model[2],
                  "brand_classes": len(model[1]), "visual_hint": hint, "overlay": overlay,
                  "host_checks": checks, "site": inspect_site(url, image, report, page)})


async def health(request: Request):
    return reply({"status": "ok", "backend": type(app).__name__, "scanner": "page-fusion-v1"})


async def analyze(request: Request):
    origin = request.headers.get("origin")
    if origin and origin != str(request.base_url).rstrip("/") and not re.fullmatch(r"chrome-extension://[a-p]{32}", origin):
        return reply({"error": "Blocked origin"}, 403)
    if request.url.path == "/analyze" and request.headers.get("content-type") not in ("image/jpeg", "image/png"):
        return reply({"error": "Expected PNG or JPEG"}, 415)
    host = request.headers.get("x-phishvision-host", "")
    scheme = request.headers.get("x-phishvision-scheme","https")
    url = scheme + "://" + host
    try:
        if scheme not in {"http","https"} or not re.fullmatch(
                r"(?:[A-Za-z0-9.-]+|\[[a-fA-F0-9:.]+\])", host):
            raise ValueError
        canonical = parse_hostname(url)
    except ValueError:
        return reply({"error": "Invalid host or protocol"}, 400)
    try:
        page = parse_page(request.headers.get("x-phishvision-page", ""))
    except (ValueError, RecursionError):
        return reply({"error": "Invalid page summary"}, 400)
    if request.url.path == "/check-host":
        return reply({"hostname":canonical,"site":await run_in_threadpool(inspect_site, url, page=page)})
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > MAX_BYTES:
            return reply({"error": "Image exceeds 10 MB"}, 413)
        raw.extend(chunk)
    return await run_in_threadpool(infer, raw, url, request.headers.get("x-phishvision-explain") == "1", page)


app.add_route("/health", health, methods=["GET"])
app.add_route("/analyze", analyze, methods=["POST"])

app.add_route("/check-host",analyze,methods=["POST"])

# Serve only the built React dashboard. Never expose the project or training folders.
UI = ROOT / "frontend" / "dist"


async def dashboard(request: Request):
    path = UI / (request.url.path.strip("/") or "index.html")
    if not path.is_file():
        return reply({"error": "Run npm run build in frontend first."}, 503)
    return FileResponse(path, headers={
        "Cache-Control": "no-store",
        "Content-Security-Policy": "default-src 'self'; img-src 'self' blob: data:; "
                                   "style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; "
                                   "base-uri 'none'; form-action 'none'",
        "Referrer-Policy": "no-referrer",
        "X-Content-Type-Options": "nosniff",
    })


async def metrics(request: Request):
    try:
        return reply({key: json.loads((METRICS / (key + ".json")).read_text(encoding="utf-8"))
                      for key in ("screen", "evaluation", "fusion360", "brands360")})
    except (ValueError, OSError):
        return reply({"error": "Saved evaluation unavailable."}, 503)


for asset in ("/", "/dashboard.js", "/dashboard.css"):
    app.add_route(asset, dashboard, methods=["GET"])
app.add_route("/metrics", metrics, methods=["GET"])
