"""Local PhishVision user interface. Uploaded data stays in memory."""
import json

import streamlit as st

from src.brand_classifier import load_classifier, predict
from src.domain_verifier import parse_hostname
from src.paths import GRAPHS, METRICS, MODELS
from src.preprocessing import decode_screenshot
from src.threat_analyzer import assess
from src.safety import inspect_site

st.set_page_config(page_title="PhishVision • Visual phishing detection", layout="wide",
                   page_icon=":material/shield_lock:")
st.html("""
<style>
#MainMenu, footer, [data-testid="stHeader"] {display:none}
.block-container {max-width:1160px; padding-top:2.6rem; padding-bottom:2rem}
.stApp {background: radial-gradient(ellipse at 83% 0%, #0c2843 0%, transparent 47%), #071221}
h1,h2,h3 {letter-spacing:-.035em}
.pv-head {display:flex;align-items:center;gap:16px;margin-bottom:18px}
.pv-head svg {flex-shrink:0}
.pv-name {font-size:clamp(1.6rem,4vw,2.2rem);font-weight:750;letter-spacing:-.05em;line-height:1.1}
.pv-tag {color:#a3bdd4;font-size:.93rem;margin-top:6px}
.pv-local {margin-left:auto;border:1px solid #1e5769;border-radius:30px;padding:7px 13px;
color:#60e0dc;font-size:.76rem;letter-spacing:.06em;white-space:nowrap}
[data-testid="stVerticalBlockBorderWrapper"] {border-color:#203b57;background:#0b1a2c;border-radius:18px}
[data-baseweb="tab-list"] {gap:24px;margin-bottom:16px}
[data-baseweb="tab"] p {font-weight:600}
[data-testid="stFileUploaderDropzone"] {border:1px dashed #366284;border-radius:12px}
[data-testid="stBaseButton-primary"] {background:linear-gradient(105deg,#1763db,#007e9f);
color:white;border:0;min-height:46px;font-weight:650}
[data-testid="stMetricValue"] {font-size:1.65rem}
@media(max-width:620px){.pv-local{display:none}.block-container{padding-top:1rem}
[data-baseweb="tab-list"]{gap:10px}[data-baseweb="tab"] p{font-size:.8rem}}
</style>
<div class="pv-head">
<svg width="50" height="54" viewBox="0 0 50 54" fill="none" aria-hidden="true">
<path d="M25 3L46 11V25Q46 41 25 51Q4 41 4 25V11Z" fill="#103559" stroke="#2bd1ec" stroke-width="2.5"/>
<path d="M10 25Q25 7 40 25Q25 43 10 25Z" stroke="#64e7fb" stroke-width="2.5"/>
<circle cx="25" cy="25" r="5" fill="#38c7ff"/></svg>
<div><div class="pv-name">Phish<span style="color:#42d4f1">Vision</span></div>
<div class="pv-tag">AI-Powered Visual Phishing Detection</div></div>
<div class="pv-local">● &nbsp; LOCAL ANALYSIS</div></div>
""")

NAMES = {"paypal": "PayPal", "yahoo": "Yahoo", "microsoft": "Microsoft", "dropbox": "Dropbox"}


@st.cache_resource(show_spinner=False)
def classifier(folder, model_time, metadata_time):
    return load_classifier(folder)


def analyze(image, url):
    try:
        parse_hostname(url)
    except ValueError:
        return assess(url, None), None
    try:
        model = classifier(MODELS, (MODELS / "brand.keras").stat().st_mtime_ns,
                           (MODELS / "metadata.json").stat().st_mtime_ns)
        prediction = predict(image, model)
    except FileNotFoundError:
        return assess(url, None, unavailable="Unable to verify - model not trained or files missing."), None
    except Exception:
        # Keep local paths, internals and user data out of browser errors.
        return assess(url, None, unavailable="The saved classifier could not run. Check the model and metadata."), None
    return assess(url, prediction.brand), prediction


def show_site(site):
    notify = {"alert": st.error, "warning": st.warning, "neutral": st.info}[site["level"]]
    notify(f"**{site['title']}**  \n{site['reason']}")
    f, visual = site["feed"], site["visual"]
    status = "Match" if f["matched"] else "No match"
    if f["state"] == "unavailable":
        st.caption("Threat list unavailable. Run python -m training.update_threats")
    else:
        st.caption(f"HaGeZi TIF Mini / {status} / {f['entries']:,} entries / {f['state']} / {f['age_hours']} h old")
    if "score" in visual:
        st.caption(f"Page layout / {visual['state']} / score {visual['score']:.1%} / review at {visual['advisory']:.1%}, elevated at {visual['threshold']:.1%}. This is not a risk probability.")
    else:
        st.caption("Page layout / "+visual["state"])
    if site["http"]:
        st.warning("Unencrypted HTTP. Avoid entering sensitive details.")


def show_report(result, prediction):
    color = {"Possible impersonation": st.error, "No mismatch detected": st.info,
             "Invalid input": st.error}.get(result.decision, st.warning)
    color(f"**{result.decision}**  \n{result.reason}")
    left, right = st.columns(2)
    left.metric("Visual brand", NAMES.get(prediction.brand, "Unknown") if prediction else "Unavailable")
    right.metric("Top brand score", f"{prediction.confidence:.1%}" if prediction else "—")
    st.caption("This score measures visual resemblance. It does not measure phishing risk.")
    if result.hostname:
        st.caption("SUBMITTED HOSTNAME")
        st.code(result.hostname, language=None)
    st.caption("REVIEWED HOSTNAMES")
    st.text(", ".join(result.expected) if result.expected else "No comparison available")
    st.markdown("**Recommended action**")
    st.write(result.action)


def scanner():
    ready = all((MODELS / name).is_file() for name in ("brand.keras", "metadata.json"))
    if not ready:
        st.warning("Unable to verify - model not trained or files missing.")
    inputs, report = st.columns([1, 1], gap="large")
    with inputs.container(border=True):
        st.subheader("Website scanner")
        st.caption("Paste an address to check its domain without visiting it. Add a redacted screenshot for visual checks.")
        upload = st.file_uploader("Website screenshot", type=["png", "jpg", "jpeg"],
                                  max_upload_size=10, key="screenshot")
        image = None
        if upload is not None:
            try:
                image = decode_screenshot(upload.getvalue())
                preview = image.copy()
                preview.thumbnail((680, 300))
                st.image(preview, caption="Screenshot preview")
            except ValueError as exc:
                st.error(str(exc))
        url = st.text_input("Page URL", placeholder="https://example.org/sign-in",
                            max_chars=4096, key="address")
        explain = st.checkbox("Show visual explanation (Grad-CAM)", value=False)
        clicked = st.button("Analyse", type="primary", icon=":material/search:", width="stretch")
    with report.container(border=True):
        st.subheader("Analysis report")
        if clicked and not url:
            st.warning("Insufficient information. Provide a URL.")
        elif clicked and upload is None:
            try:
                site = inspect_site(url)
                show_site(site)
                st.code(site["host"],language=None)
                st.caption("Domain only. Paths and downloads are not inspected.")
            except ValueError as exc:
                st.error("Invalid input. " + str(exc))
        elif clicked and image is None:
            st.error("Invalid input. Replace the unreadable screenshot.")
        elif clicked:
            with st.spinner("Checking the screenshot and hostname…"):
                result, prediction = analyze(image, url)
            if result.hostname:
                show_site(inspect_site(url, image, result))
                st.divider()
                st.caption("SEPARATE BRAND CHECK")
            show_report(result, prediction)
            if explain and prediction and prediction.brand:
                from src.explain import grad_cam
                try:
                    loaded = classifier(MODELS, (MODELS / "brand.keras").stat().st_mtime_ns,
                                        (MODELS / "metadata.json").stat().st_mtime_ns)
                    overlay = grad_cam(image, loaded, prediction.brand)
                    if overlay is None:
                        st.info("No positive activation was available for this image.")
                    else:
                        st.image(overlay)
                        st.caption("Warm regions influenced the visual brand score. "
                                 "They do not indicate malicious content.")
                except Exception:
                    st.warning("The visual explanation could not be generated.")
        else:
            st.caption("Your results will appear here after analysis.")
            st.divider()
            st.markdown("**01 &nbsp; Check the domain**")
            st.caption("Look up the hostname in a local threat list. No visit needed.")
            st.markdown("**02 &nbsp; Screen the layout**")
            st.caption("Compare the exact host with the brand’s reviewed login addresses.")
            st.markdown("**03 &nbsp; Explain the decision**")
            st.caption("See the evidence, uncertainty and a suggested next step.")
    st.caption("A matching hostname cannot guarantee safety. Never enter passwords into this tool.")


def performance():
    if (METRICS/"screen.json").exists():
        screen = json.loads((METRICS/"screen.json").read_text())
        scores = screen["test_results"]
        st.subheader("Experimental page screening")
        st.write(f"At the elevated cutoff, on {screen['test']} historical screenshots the model flagged "
                 f"{scores['tp']} of {scores['tp']+scores['fn']} phishing examples and "
                 f"{scores['fp']} of {scores['tn']+scores['fp']} comparison images.")
        if "advisory" in screen:
            a = screen["advisory"]["test"]
            st.write(f"Including lower-confidence review prompts, the tool flagged {a['tp']} phishing and {a['fp']} comparison images on the same set.")
        st.caption("Phish-IRIS 2018. Login layouts can trigger false positives. These results do not measure malware detection.")

    st.subheader("Brand model performance")
    if not (METRICS / "evaluation.json").exists():
        st.info("No saved evaluation yet. Metrics appear after testing on held-out images.")
        return
    try:
        stats = json.loads((METRICS / "evaluation.json").read_text())
        st.caption(f"Phish-IRIS • {stats['n']} held-out supported-brand images • before abstention")
        columns = st.columns(4)
        for col, name, value in zip(columns, ["Accuracy", "Macro precision", "Macro recall", "Macro F1"],
                [stats["accuracy"], stats["macro"]["precision"], stats["macro"]["recall"],
                 stats["macro"]["f1-score"]]):
            col.metric(name, f"{value:.1%}")
        st.write(f"With the {stats['threshold']:.0%} cutoff, the model kept {stats['accepted']} "
                 f"predictions and got {stats['accepted_correct']} of them right. It rejected "
                 f"{stats['unknown_rejected']} of {stats['unknown_n']} unsupported-brand examples.")
        st.info("End-to-end phishing accuracy is unmeasured. These data lack verified URL pairs.")
        for area, graph in zip([st, *st.columns(2)], ["learning", "distribution", "confusion"]):
            path = GRAPHS / f"{graph}.png"
            if path.is_file():
                area.image(str(path), width="stretch")
    except (OSError, ValueError, KeyError, TypeError):
        st.warning("The saved evaluation is incomplete. Run evaluation again.")


def about():
    st.subheader("Why compare a screenshot and a hostname?")
    st.write("A copied sign-in screen can look convincing on a different host. PhishVision "
             "checks whether the visual brand and the supplied address agree.")
    st.markdown("""
**Visual method**  
Pillow decodes a PNG or JPEG in memory. A frozen MobileNetV2 CNN extracts patterns
from a 224 × 224 RGB image. A small Keras network learns to distinguish Dropbox,
Microsoft, PayPal and Yahoo from Phish-IRIS screenshots.

**Domain method**  
Python isolates the hostname without visiting the URL. Only an exact match with
a reviewed entry counts. The local HaGeZi feed checks reported threats independently of brand recognition. A separate experimental model screens screenshots across brands.

**Limits**  
Historical screenshots may look different from current sites. A legitimate third-party
sign-in service may be missing from the list. The tool cannot verify the connection
between a supplied picture and URL, inspect a live page or prove that a site is safe.
""")


scan_tab, metrics_tab, about_tab = st.tabs(["Website Scanner", "Model Performance", "About Project"])
with scan_tab:
    scanner()
with metrics_tab:
    performance()
with about_tab:
    about()
