# PhishVision

PhishVision checks a browser tab for phishing patterns even if no brand is recognized.
The Chrome extension runs automatically on permitted HTTP and HTTPS pages. With
the trained weights bundled, tab checks and pasted links run inside Chrome.
The dashboard and optional screenshot checks need the local Python service.

## Start the browser scanner

1. For the first build or after retraining, open PowerShell in `C:\workspace\5th-sem-DL`
   and run `npm.cmd --prefix frontend run build`. The build exports the trained weights
   into the extension. If weights are missing, it warns and falls back to the API.
2. At `chrome://extensions`, reload PhishVision. On first install, turn on Developer
   mode, choose **Load unpacked** and select the repository's `extension` folder.
3. Review the new site access request. Automatic checks need permission to run on
   the pages you want scanned. Refresh existing tabs after reloading the extension.
4. Pin PhishVision. The badge shows **!** for high risk, **?** for review, **LOW**
   for fewer risk signals and a dash for incomplete scans. Click to inspect the
   scores or rescan. A low score cannot establish safety. The extension does not
   block submissions or downloads.

For the dashboard or optional screenshot checks, start `.\start.cmd` and keep it open.
Open the [interactive page demo](http://127.0.0.1:8000/#demo) to compare three
inert examples with a fixed hostname. The example adds a disabled password field
and changes its destination. The heading can be changed independently. The same feature extractor and API evaluate every
step. No example site is opened and no form is submitted.

## Phase 1 protection (Chrome 121+)

Select **Scripts blocked** for counts and reasons. Open **Settings** with the
gear for list download times, manual refresh and trusted hosts. Two independent checks run.

1. Chrome checks page and script requests against locally installed domain
   rules. The extension downloads the active domain list from
   [Phishing.Database](https://github.com/Phishing-Database/Phishing.Database)
   and [malware-filter's URLhaus hosts](https://github.com/curbengh/urlhaus-filter)
   on installation and every 12 hours. It checks for overdue updates at startup.
   Each feed replaces its own rules atomically. Failed updates leave prior rules
   in place. A first download must succeed before that feed can block anything.
   Entries cover matching hosts and their subdomains, including all paths.
   A report can be wrong or outdated. This does not analyze file contents.
2. On pages that load, an observed password field plus strong model evidence,
   a misleading nested address or a risky form destination can trigger a
   separate warning. Scripts may have already executed. This check uses the
   top document and can miss embedded forms and very fast changes.

On a warning, **Leave this page** opens a blank page. Under **I think this is
a mistake**, **Continue once** allows one top-level visit on that tab. An
unused exception expires after about a minute. **Trust this host** saves an
exact hostname exception across restarts, up to 100 hosts. Exceptions apply to
both HTTP and HTTPS, including other paths and ports, and leave script filtering
enabled. Use **Settings > Trusted hosts > Remove** to revoke a saved exception.
Reload the site to check again. Avoid trusting unfamiliar sites.

The extension needs access across HTTP and HTTPS pages to redirect listed
destinations. Navigation events retire one-visit exceptions. Browser rule
feedback counts blocked script requests for the current page. The unpacked
extension keeps up to 20 recent blocked script hostnames per tab in session
storage and clears them on navigation or close. Counts may be unavailable when
browser feedback is limited. No browsing reports go to feed providers. The
original destination passes through the local warning fragment, cleared as
the warning opens, or through temporary tab session storage for sign-in warnings.
A continuation reopens the URL and cannot restore form submissions.

For an offline exercise after the build, run `node tests/protection.cjs`.
An isolated Edge profile uses synthetic feeds and maps test domains to a local
server. No known malicious website is required.

## Phase 2 shopping, behaviour and link previews

- Hover over an external HTTP(S) link for 400 ms or focus it with the keyboard.
  The extension sends its origin to the local worker. The hostname CNN checks the
  name without visiting the target. Unpacked browsers that support rule simulation
  can also report listed hosts. Escape dismisses the preview. It cannot predict a
  redirect, read the destination page or check a particular path.
- Choose **View full report**, then **Shopping & activity** for English sales cues, sign-in changes and payment
  warnings. A sale alone is insufficient. Two sales cues in a shopping context
  trigger a review. A changed card destination, unencrypted card form or combination
  of inline script references can prompt caution. External script arrivals are
  hints and legitimate payment processors can cause them. The check samples
  page text and inline code locally. Only fixed descriptions and flags leave
  the page for the extension. No entered values are needed.
- **Domain patterns** is a separate experimental network using the public suffix
  snapshot and address structure. It has no registration dates, hosting provider
  history or live DNS records. It does not contribute to automatic blocks.
- These checks cannot verify that a store is fake or a script stole data.
  They miss hidden frames, external script contents, some dynamic changes and
  unrecognized payment fields. The shop and behaviour rules have no measured
  fraud or skimmer detection rate. The original page model scores stay separate.

Run the dashboard with `.\start.cmd` and open [the checkout examples](http://127.0.0.1:8000/#demo).
The four examples use the extension's actual rules with detached, disabled fields.

### Reproduce the domain model

With the project's Phish360 hostname cache, run `python -m training.infrastructure`
and rebuild the frontend. The trainer uses the same JS feature code as the
browser and checks prediction agreement. The 11-16-8-1 MLP was fitted on 5,540
pages with a separate 1,390-page validation split. In the archived domain-separated
test of 2,551 pages it caught 438 of 1,163 phishing samples and flagged 56 of
1,388 genuine samples. These results apply only to this auxiliary model.
See `results/metrics/infrastructure.json` for fitted weights and counts.

## How an automatic scan works

| Input | What runs |
| --- | --- |
| Address | The character-level 1D CNN reads a normalized hostname, left-padded to 253 bytes. A separate offline suffix check looks for a domain embedded before an unrelated ending. |
| DOM | A 32- and 12-unit neural network reads ten capped, log-scaled element counts, including forms, password fields and links. |
| Content | A neural text classifier uses 1,024 hashed word-presence features from up to 24 headings. It reads Latin letters and can miss other scripts. |
| Behavior | An observer tracks password fields, hidden inputs alongside forms, iframes alongside forms, late form changes, cross-origin destinations and HTTP destinations. It does not inspect input values. |
| Final network | A trained 8 → 12 → 6 → 1 MLP combines the three scores, two availability flags and three form interaction cues retained over the document's lifetime. |
| Assessment | Validation cutoffs separate low signals, review and high risk. Explicit rules can raise caution for misleading hostnames, HTTP, changes in a password form's destination and other observed behavior. |

The training archive contains page snapshots without event histories. The network
learned from the form features visible in those snapshots. At runtime, detected
form changes can impose a minimum warning level. The popup separates the learned
score from the risk decision. Earlier observations persist until a new document
loads. A dynamic single-page site can therefore retain an earlier warning.
Only the top document is observed. Content inside iframes and shadow roots, network
traffic, downloads, script behavior and rapid transient changes can be missed.

## Understanding the popup

Read the advice first. Select either count to see what the extension found.
**Unavailable** means the count is unknown. Five or more possible tracking
services trigger a cookie reminder. This reminder does not affect the risk score.

Choose **View full report** for the individual checks and optional screenshot
analysis. Expand **Technical details** there for the model scores.

**Possible trackers** lists distinct services matched locally from resource
entries in the top page. A request can be blocked or come from cache. It
does not prove a service recorded your activities. **Ad links** checks
explicitly marked links for HTTP, embedded credentials and possible downloads.
Open this row to see recognized ad services. It cannot inspect other sites'
frames, hidden redirects, or the files themselves. Unmarked ads can be missed.

Both checks are separate from the phishing model. They use a small built-in
set of rules, make no extra requests, block nothing and send no findings to
the API. Rescan after the page loads. Service names reset on a new document.
After rebuilding, reload the extension and refresh existing tabs.

## What stays local

With bundled weights, model inference is local. List updates run separately.
For screenshot checks or a server-only build, the extension sends the scheme,
hostname and available page features to loopback. These consist of ten counts,
a 128-byte heading vector and booleans. Hashed words may be guessable. The
scanner never fetches a submitted address, sends raw headings, form values,
cookies, URL paths or queries to the API. Screenshots are optional and require clicking
**Analyze visible screenshot** or uploading a file. Hide private details first.

The [dashboard](http://127.0.0.1:8000/) handles pasted links and redacted
screenshots. A link alone receives an address assessment. With an image, the
dashboard uses a separately evaluated average of hostname and layout scores.
Live page analysis requires the extension. **Performance** shows archived
browser-model results first and retains older image-model charts separately.

## Visual recognition

The new MobileNetV2 head supports 32 target labels. It accepts predictions at
0.93 and otherwise abstains. The original four-label specialist can corroborate
one of the top two uncertain guesses at 0.91. If the expanded weights are
unavailable the specialist can still run. Only four brands have reviewed exact
login hostnames. Recognition of a different brand does not establish a mismatch.
All automatic browser checks work without either brand classifier.

## Rebuild the original screenshot encoder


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

## Optional screenshot demonstration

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

## Reproduce the original visual experiment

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
| `src/api.py` | Loopback API serves the React dashboard, runs local inference and returns optional Grad-CAM images. |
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

## Original brand data and training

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

## Original brand experiment and limits

The saved model got **147/213 (69.01%)** top choices right on the supported
brands. The 0.91 cutoff retained **63/213**, including **62 correct**. It still
assigned a supported brand to **35/288** unsupported screenshots. See
[RESULTS.md](RESULTS.md) for per-class results, mistakes and the comparison CNN.
There is no measured end-to-end phishing accuracy.

Older designs, a small training set, incomplete login lists, third-party sign-in,
different languages and image distortion can all affect results. A supplied
screenshot may belong to a different URL. A match only indicates a listed host.
When in doubt, use a trusted bookmark or open the official app independently.

## Reproduce the browser experiment

After the original screenshot encoder is available, follow [DATASETS.md](DATASETS.md)
to prepare Phish360 and fit the hostname, screenshot, DOM, heading, fusion and
expanded brand models. The archived arrays and model binaries are local and
excluded from Git. A clean checkout needs those steps. The scanner returns
incomplete results when required inputs or weights are unavailable.

The API exposes `GET /health`, `POST /check-host` and `POST /analyze`.
The optional `X-PhishVision-Page` header accepts only a compact validated summary.
The screenshot endpoint accepts PNG or JPEG bytes up to 10 MB.

## Verification

Run these from the project root with the API running on port 8000 for the two browser tests.

```powershell
.\.venv\Scripts\python.exe -B -m pytest -q -rs -p no:cacheprovider
node --test frontend/scan.test.mjs frontend/performance.test.mjs
node tests/popup.cjs
$env:PV_NATIVE = "1"
node tests/popup.cjs
Remove-Item Env:PV_NATIVE
```

The default browser test uses isolated Edge and simulated Chrome messaging.
The native test loads the real unpacked extension in a temporary Edge profile
and verifies that live changes update the badge. Both use only local fixtures.
See [RESULTS.md](RESULTS.md) for measurements, [VIVA_NOTES.md](VIVA_NOTES.md)
for a short explanation and [PROGRESS.txt](PROGRESS.txt) for the experiment log.
