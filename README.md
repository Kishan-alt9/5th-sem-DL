# PhishVision

**Visual Phishing Detection Using Deep Learning and Brand Impersonation Analysis**

A copied login page can look familiar while its address belongs to someone else.
PhishVision checks public web addresses against a local domain threat list.
A second MobileNetV2 model screens screenshots for phishing-like layouts,
including pages outside the four brands that can be identified by name.

This local Windows mini project recognizes **Dropbox, Microsoft, PayPal and Yahoo**.
The scanner reads an uploaded screenshot in memory. It never visits the supplied
address, collects passwords or writes uploads to disk. Use a redacted screenshot
and omit private query strings. The tool cannot establish that a site is safe.

## React quick start

From this project folder on Windows, run `.\start.cmd` and open
[the React dashboard](http://127.0.0.1:8000/). The same local Python server
runs inference and serves the dashboard. The launcher builds both React
interfaces with Node.js and npm. The first install needs internet access.
After that, the UI loads locally without a CDN. Stop the server with Ctrl+C.

For Chrome, reload PhishVision in `chrome://extensions` after updating.
Click the toolbar icon to scan the visible tab. **Scan details** shows
the checks behind the result. **Check a link** checks a pasted address
without opening it. **Scan tab** returns to the visible page and rescans it.
The dashboard accepts a screenshot by file picker, drag and drop or paste.
Use a redacted image of the same page. Expand the threat list, protocol,
page layout and brand rows to see what ran and why a warning appeared.
**Save report** downloads a text summary with the hostname and scan time.
It leaves out paths, query strings, filenames and screenshots. Use **Clear**
to discard the current form and report. Use **[Performance](http://127.0.0.1:8000/#performance)**
to compare strong warnings with the broader review prompts. This display
changes the historical results shown, never the live model settings.

The top assessment combines evidence. A **Threat list match** takes priority.
A brand mismatch or a similar layout is a prompt to check independently.
A listed login hostname alone does not prove safety. A missing or stale
feed is shown explicitly. A domain without a match can still contain
malicious content. This tool does not analyse downloads, scripts or redirects.

### Interactive performance dashboard

Move the warning slider to review 1,001 settings on the same 1,493 historical
screenshots. The page explains missed attacks, false alarms and the fraction
of warnings on phishing examples. Expand the outcome table and select a cell
for a plain-language explanation. Select a brand for a breakdown of mistakes.
Open the technical panels for ROC, precision-recall, training curves and the
custom CNN comparison. Only the brand classifier has saved epoch histories.

The browser bundles the saved aggregate results at build time. The curves
use 0.1 percentage point steps. The reported ROC AUC uses full-precision
model scores. Rebuild after changing results. No slider action updates
the live models or evaluates the domain feed. See [DATASETS.md](DATASETS.md)
for candidate datasets and the independent evaluation plan.

### Reputation data and privacy

The cache is HaGeZi TIF Mini, from the [published threat feeds](https://github.com/hagezi/dns-blocklists)
([licence](https://github.com/hagezi/dns-blocklists/blob/main/LICENSE)).
The list includes phishing, malware, scams and other threats. It cannot tell
which threat applies to a specific match. Exact DNS names and their children
are checked offline. No scan sends the address or image off this computer.
The scanner never connects to addresses found in the list.

At startup a separate updater gets the same public text file for everyone
from jsDelivr when the list is missing or over eight hours old. Set
`$env:PHISHVISION_OFFLINE="1"` before launch to skip it. On a long-running
server run `.\.venv\Scripts\python.exe -m training.update_threats` to refresh.
The updater checks title, timestamp, count and format before replacing the cache.
The health endpoint shows availability and age. A fresh clone has no cache.

### Rebuild the page classifier

After preparing the manifest and training the brand model below, run these
commands in the same PowerShell session with the same archive and interpreter.

```powershell
& $python -m training.train_screen "$raw\phish-iris.zip"
& $python -m training.train_screen "$raw\phish-iris.zip" --rescore
& $python -m training.performance "$raw\phish-iris.zip"
npm.cmd --prefix frontend run build
```

This experiment uses the frozen feature extractor only. It excludes three brands
from training and validation, and uses the original held-out portion for evaluation.
The named phishing folders and randomly collected other screenshots can differ in
page type and capture style. The model can learn a login layout instead of malicious
intent. Use the reported benchmark only for this dataset.

## Launch on this PC

Use the working checkout and the existing virtual environment.

```powershell
Set-Location 'C:\workspace\5th-sem-DL'
.\start.cmd
```

Port 8000 serves the dashboard and API. The extension works with the
dashboard tab closed. The first screenshot can take several seconds while
TensorFlow loads. The former Streamlit UI is optional for older demos.
Launch it separately with `.\.venv\Scripts\python.exe -m streamlit run app.py`
on port 8501 if needed. The launcher no longer starts it.

## Three classroom examples

Open [Presentation mode](http://127.0.0.1:8000/#demo) in a fresh tab after starting the server.
The normal Scanner and Performance views stay separate. The local dashboard build
includes yahoo.png and uncertain.png when present. Keep the build local and do not
publish the bundled archive images. The buttons call the same image inference API.
They do not navigate to the example domains or use saved predictions.

Compare the same Yahoo image with a matching and a mismatched hostname.
Then show how the confidence cutoff prevents a weak guess. These examples
illustrate the brand check only. The independent layout check marked all three
for review in testing. A matching host alone cannot prove a page is safe.

## Two-minute offline demonstration

Open **Scanner**. Select files from [the local demo folder](data/processed/demo/).
These are selected validation screenshots from a research archive. Treat them as
inert images. The example addresses below are classroom inputs, unrelated to the
original capture addresses. Type them into PhishVision only.

1. Upload **paypal.png** and enter `https://www.paypal.com/`. Press **Scan page**.
   The brand and host match, but the historical image also triggers the page
   model. Compare **Original** and **Brand heatmap**. Grad-CAM highlights
   areas that influenced the accepted brand. It never changes the verdict.
2. Keep the image and change the URL to `https://www.paypal.com.unrelated.example/`.
   Press **Scan page** again. The hostname has extra labels, so the report warns
   of possible impersonation. The URL is never opened.
3. Upload **uncertain.png** with `https://unrelated.example/`. The score is below
   the cutoff, so the brand comparison is skipped. The page model still runs.
4. Try `not a URL`. The address is rejected. Open **Performance** to compare
   the warning levels and review the brand model results.

A clean checkout excludes local images and model weights. Use the steps below
to recreate them. A missing or damaged model gives an unavailable result.

## Install from scratch on Windows 11

Install Node.js with npm and use 64-bit Python 3.11. The tested installation used Python 3.11.7 and TensorFlow
2.20.0 on the CPU. The [TensorFlow installation guide](https://www.tensorflow.org/install/pip)
explains native Windows GPU limitations and the Visual C++ runtime requirement.
No CUDA setup is needed for this project. Run these commands from the project
root on a machine without the prepared environment.

```powershell
$homePV = "$env:LOCALAPPDATA\PhishVision"
py -3.11 -m venv .venv
$python = ".\.venv\Scripts\python.exe"
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
& $python -m pip install --upgrade pip
& $python -m pip install -r requirements.txt
& $python -m pip check
```

The explicit interpreter avoids activation and PowerShell execution-policy issues.

## Reproduce the experiment

Run from the project root. Installation, the initial research download and the
first ImageNet weight fetch require internet. The scanner and subsequent runs
with local files and cached weights work offline. No dataset websites are visited.

```powershell
$python = ".\.venv\Scripts\python.exe"
$raw = "$env:LOCALAPPDATA\PhishVision\raw"
& $python -m training.download $raw
& $python -m training.prepare_dataset "$raw\phish-iris.zip"
& $python -m training.train_model
& $python -m training.evaluate_model
& $python -m training.compare_cnn
& $python -m training.demo_samples "$raw\phish-iris.zip"
& $python -m pytest -q -rs
```

To **retrain** using the prepared splits, start at `training.train_model`.
Rerun evaluation and demo export afterward. The baseline comparison is optional.
These commands replace generated artifacts, so keep a separate copy if you need
a previous experiment. Restart the app after retraining. Without local artifacts,
pytest explicitly skips the corresponding integration checks.

If the archive service changes, use [Download All on Mendeley](https://data.mendeley.com/datasets/tk4fkswtj5/1)
and save the original ZIP as `%LOCALAPPDATA%\PhishVision\raw\phish-iris.zip`.
The downloader uses resumable byte ranges and checks the final ZIP. The importer
reads entries without extracting arbitrary paths. You can also pass another
local path to the same ZIP.

## Architecture and choices

| Component | Responsibility and reason |
| --- | --- |
| `frontend/`, `extension/` | React dashboard and Chrome popup share scan logic, results and styling. esbuild produces local JS and CSS bundles. |
| `src/api.py` | Loopback API serves the React dashboard, runs both models and returns optional Grad-CAM images. |
| `app.py`, `.streamlit/config.toml` | Optional legacy Streamlit demo. |
| `src/preprocessing.py` | Pillow decodes real PNG/JPEG bytes and checks the 10 MB and 16 megapixel limits. Training and inference share the RGB conversion, bilinear resize and pixel scale. |
| `src/brand_classifier.py` | Loads a trusted local Keras model and ordered labels. A low top score produces Unknown so a weak guess cannot drive the domain rule. |
| `src/domain_verifier.py` | Python's URL parser isolates the hostname. IDNA gives international names a consistent ASCII representation. No network lookup is needed. |
| `config/brand_domains.json` | Each list contains reviewed hosts, source URLs and a review date. Change the list independently of training. |
| `src/threat_analyzer.py` | Exact membership produces a match or a warning. Unknown brands, absent lists and bad input have distinct reasons. |
| `src/explain.py` | Optional Grad-CAM shows regions supporting the chosen visual class. No screenshot is saved. |
| `training/` | Download, inventory, split, fit, evaluate, run a smaller comparison and select offline examples as separate commands. |
| `models/` | Trained `brand.keras`, ordered labels, cutoff and preprocessing in `metadata.json`, plus a best-head checkpoint. |
| `results/` | Reproducible graphs, counts, metrics, mistakes, history and baseline results. Local examples and arrays are ignored by Git. |
| `tests/` | Pytest checks malformed inputs, misleading hosts, duplicate groups, saved files and the Streamlit workflow. |
| `AGENTS.md`, `PROGRESS.txt` | Permanent instructions and an append-only record of decisions, commands, errors and evidence. |

The parser accepts HTTP(S), checks the port, rejects user information and
normalizes case and a final DNS dot. Paths, queries and ports never become part
of the host comparison. For example, `https://unrelated.example/www.paypal.com`
has hostname `unrelated.example`. The rule compares only hosts. It does not
verify TLS, ownership, redirects, protocol security or page content.

## Data and training

[Phish-IRIS v1](https://doi.org/10.17632/tk4fkswtj5.1), Ahmet Selman Bozkir
and Firat Coskun Dalgic, 2018, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
The local archive contained 1,312 training and 1,537 publisher test images.
These measured counts differ slightly from the listing. See the
[dataset summary](results/metrics/dataset.json) and local `data/processed/manifest.csv`.
The label is the depicted target brand. A phishing/legitimate label answers a
different question. The archive lacks verified image/URL pairs for this evaluation.

* Every image was decoded. SHA-256 counts byte repeats. A 64-bit perceptual
  hash groups screens with up to four differing bits, including transitive matches.
  Keep one per group, preferring the original test side. Exclude conflicting labels.
  This reduces leakage but cannot catch every related template.
* The publisher's `val` directory stays on the test side. Reserve about 20% of
  the remaining target-brand training examples per class for validation. Use
  non-target named brands for unknown validation and testing. Exclude the mixed
  `other` class, which can include legitimate pages depicting a target brand.
* Convert to 224 × 224 RGB and scale once to the range −1 to 1. Add one
  brightness variation per training image. Mirroring would reverse text.
  Use class weights because PayPal has more training examples than Microsoft.
* A frozen ImageNet MobileNetV2 uses global average pooling to produce 1,280
  features. Reuse them during training. A 128-unit ReLU layer, 35% dropout and
  four-way softmax learn the brand. Adam and sparse categorical cross-entropy
  work with integer labels. Seed 42, batch 16, at most 35 epochs. Save the
  lowest validation loss and stop after six epochs without improvement.
* Select a cutoff from 0.50 through 0.99 using validation only. Give equal
  weight to the fraction of known images accepted correctly and the fraction
  of unsupported images rejected. Break ties toward a higher threshold.
  The top score is a model output, never a probability of phishing.

## Evidence and limits

The saved model got **147/213 (69.01%)** top choices right on the supported
brands. The 0.91 cutoff retained **63/213**, including **62 correct**. It still
assigned a supported brand to **35/288** unsupported screenshots. See
[RESULTS.md](RESULTS.md) for per-class results, mistakes and the comparison CNN.
There is no measured end-to-end phishing accuracy.

Older designs, a small training set, incomplete login lists, third-party sign-in,
different languages and image distortion can all affect results. A supplied
screenshot may belong to a different URL. A match only indicates a listed host.
When in doubt, use a trusted bookmark or open the official app independently.

Future work should prioritize newer independent screenshots, manual review of
ambiguous examples, more complete login lists, and an independently labeled
paired dataset such as [Phish360](https://web.cs.hacettepe.edu.tr/~selman/phish360-dataset/)
after checking access terms and overlap. Read [VIVA_NOTES.md](VIVA_NOTES.md)
for the oral explanation and [PROGRESS.txt](PROGRESS.txt) for the experiment log.

## One-click extension

Run `.\start.cmd` to build the bundle and start the API. A fresh checkout
needs model files and local data as explained above. Avoid loading the
extension until the build finishes.

Open chrome://extensions, enable Developer mode and choose Load unpacked.
Select the extension folder containing manifest.json. Pin PhishVision.
Click its icon on a non-sensitive HTTP(S) page to scan the visible area.
The popup sends the protocol and hostname to loopback for reputation checks.
On a threat list hit it skips capture. Otherwise it sends a JPEG to loopback.
A screenshot can show private data. Scan only before entering personal details.
Matching a listed host cannot establish safety. Unsupported pages may be
misidentified. The brand confidence measures recognition only.

GET /health reports the web framework and process availability. The first
POST /analyze loads the saved model. Send a PNG or JPEG body with its MIME
type and the X-PhishVision-Host header (hostname only). No URL is fetched.
The API uses FastAPI when installed or Starlette when FastAPI is absent.
Run `node --test frontend/scan.test.mjs frontend/performance.test.mjs` for the presentation and address tests.
Run `node tests/popup.cjs` with the API active, Microsoft Edge installed,
and local demo files present. It exercises the built React UIs in a temporary
browser profile with simulated Chrome tab selection and capture. It never
visits submitted addresses. The first command needs no running API.

### Supplemental brand recognition

The reviewed login addresses in `config/brand_domains.json` only support exact
address checks. Editing that file cannot teach the model a new logo.
When the primary classifier abstains, the local API can suggest another brand
using frozen MobileNetV2 features and kernel ridge regression. Hints remain available in the API and never change a verdict. The extra brand evaluation remains in the saved metrics.

After preparing the archive and training the primary classifier, run these
commands from the same PowerShell session as above. Use the same archive,
manifest, processed arrays and backbone for both commands. Restart the API
after rebuilding. The first command also evaluates a separate experimental
screen under `models/candidate`, leaving the deployed screen unchanged.

```powershell
& $python -m training.upgrade_screen "$raw\phish-iris.zip"
& $python -m training.train_references
npm.cmd --prefix frontend run build
```

The second command writes local weights to `models/references.npz` and
aggregate counts to `results/metrics/references.json`. Without weights,
the app still runs the original checks. The Performance tab shows the original visual evaluation.
