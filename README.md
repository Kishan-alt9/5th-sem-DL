# PhishVision

**Visual Phishing Detection Using Deep Learning and Brand Impersonation Analysis**

A copied login page can look familiar while its address belongs to someone else.
PhishVision asks two separate questions. Which brand does this screenshot resemble?
Does the supplied hostname appear on that brand's reviewed list?

This local Windows mini project recognizes **Dropbox, Microsoft, PayPal and Yahoo**.
The scanner reads an uploaded screenshot in memory. It never visits the supplied
address, collects passwords or writes uploads to disk. Use a redacted screenshot
and omit private query strings. The tool cannot establish that a site is safe.

## Launch on this PC

Open PowerShell and run the following from the project root. If the local server
is already running, simply open [PhishVision](http://127.0.0.1:8501).

```powershell
Set-Location 'C:\workspace\5th-sem-DL'
$python = "$env:LOCALAPPDATA\PhishVision\venv311\Scripts\python.exe"
& $python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
```

Open http://127.0.0.1:8501 in your browser. The first analysis loads TensorFlow
and can take a few seconds. Streamlit then reuses the model. Use Ctrl+C to stop
a foreground launch. The address is limited to this computer. The isolated environment and the 799 MB archive live under "%LOCALAPPDATA%\PhishVision".
The prepared data, trained weights and demos stay local. A fresh clone needs the reproduction steps below to run the trained scanner.

## Two-minute offline demonstration

Use **Website Scanner**. Select files from [the local demo folder](data/processed/demo/).
These are selected validation screenshots from a research archive. Treat them as
inert images. The example addresses below are classroom inputs, unrelated to the
original capture addresses. Type them into PhishVision only.

1. Upload **paypal.png** and enter `https://www.paypal.com/`. Enable Grad-CAM and
   press **Analyse**. The saved model recognizes PayPal and the host matches.
   The highlighted areas help explain the visual decision.
2. Keep the image and change the URL to `https://www.paypal.com.unrelated.example/`.
   Press **Analyse** again. The hostname has extra labels, so the report warns
   of possible impersonation. The URL is never opened.
3. Upload **uncertain.png** with `https://unrelated.example/`. The score is below
   the cutoff, so the visual brand is unknown and verification stops.
4. Try `not a URL`. The address is rejected. Open **Model Performance** to show
   what was measured, then **About Project** for the architecture and limitations.

A clean checkout excludes local images and model weights. Use the steps below
to recreate them. A missing or damaged model gives an unavailable result.

## Install from scratch on Windows 11

Use 64-bit Python 3.11. The tested installation used Python 3.11.7 and TensorFlow
2.20.0 on the CPU. The [TensorFlow installation guide](https://www.tensorflow.org/install/pip)
explains native Windows GPU limitations and the Visual C++ runtime requirement.
No CUDA setup is needed for this project. Run these commands from the project
root on a machine without the prepared environment.

```powershell
$homePV = "$env:LOCALAPPDATA\PhishVision"
py -3.11 -m venv "$homePV\venv311"
$python = "$homePV\venv311\Scripts\python.exe"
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
$python = "$env:LOCALAPPDATA\PhishVision\venv311\Scripts\python.exe"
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
| `app.py`, `.streamlit/config.toml` | Streamlit provides a local interface with a preview, evidence, suggested action and measured graphs, without a separate web backend. |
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
