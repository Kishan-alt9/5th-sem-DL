# What to test next

The historical visual benchmark uses the 2018 [Phish-IRIS archive](https://doi.org/10.17632/tk4fkswtj5.1).
Its comparison pages were collected at random. A detector can learn to flag
login layouts even when the site is genuine. Our next evaluation should
include real sign-in pages as well as ordinary homepages.

## Phase 3.0 browser model audit

Run `python -m training.audit360` with the local feature caches and frozen
models. It verifies both operating points against the saved counts and writes
only aggregates to `results/metrics/audit360.json`. The test labels come from
the archive. No site is visited. These numbers exclude live rules, protection
lists, screenshot predictions and changes after the initial page capture.

Of 2,771 official test records, 80 failed initial screening, 89 were visually
similar to earlier captures and 4 lacked usable page signals. The remaining
2,598 pages span 2,164 domain groups. The split removed 581 development
records sharing domains with test pages. Review or higher caught 1,141 of
1,213 phishing pages, including 915 high risk. It warned on 114 of 1,385
legitimate pages, including 32 high risk.

| Usable heading features | Password input | Misses / phishing pages | False alarms / legitimate pages |
| --- | --- | --- | --- |
| No | No | 1 / 158 | 34 / 105 |
| No | Yes | 1 / 281 | 14 / 14 |
| Yes | No | 56 / 280 | 45 / 1,192 |
| Yes | Yes | 14 / 494 | 21 / 74 |

These are associations in one archive. Missing heading features can also mean
unsupported text. The 14-page group is small. Simulating missing headings on
every page moved misses from 72 to 55 and false alarms from 114 to 260.

For Phase 3.1 prioritize verified legitimate login pages with little usable
heading text and phishing examples without password fields. Use development
data for all tuning. Since these test slices informed the plan, reserve a new
independent set for the final comparison.

## Phase 3.1 training data

Source: Dalton et al., [PhreshPhish](https://huggingface.co/datasets/pekhope/phreshphish/tree/46b01e92e79aa08ff3f3c3577ae633cf42251d2b),
[paper](https://arxiv.org/search/?query=PhreshPhish&searchtype=title), 2025.
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), for anti-phishing research.
We used only part 000 of each split. We transformed URLs and inert HTML into
model inputs and retained the source labels. No captured site was accessed.
The Git repository includes aggregate results and code only.

With Python 3.11, requirements.txt and the matching local Phish360 caches, run

```text
python -m training.phresh train --download
python -m training.phresh test --download
python -m training.phase31
python -m training.phase31_probe
```

Only the first two commands request archive files, about 721 MB in total.
Omit --download to use local copies. The importer checks pinned SHA-256
digests before parsing. Raw files, encoded hostnames and hashed words stay
under ignored data directories. Treat them as private research data.

The importer rejects bad hostnames, HTML over 2 MB and empty page inputs.
It excludes new rows sharing a domain group or identical DOM counts and
heading vector with the existing Phish360 cache. The external test has
priority over new training data. Within each shard it rejects conflicting
HTML labels, duplicate HTML and repeated feature vectors on the same domain.
These checks cannot eliminate every near-duplicate across sites.

| Training examples | Original | Expanded |
| --- | ---: | ---: |
| All rows | 5,592 | 7,776 |
| Genuine with password input | 363 | 602 |
| Genuine with password input and no usable headings | 37 | 84 |
| Phishing without a password input | 742 | 1,069 |

See results/metrics/phase31.json for exact exclusions. The 29 language tags
are source metadata. The heading extractor still reads Latin letters only.
The source has no verified banking, payment or fake-shop category here.

Prepared arrays in data/processed/phresh include combined_train.npz,
development.npz and external_test.npz. Each contains y (1 for phishing),
tokens, dom, text and groups. The original training rows come first.
Filter for available inputs per branch. Existing training commands still
use their original data. Keep the 2,202 external examples (267 phishing)
out of training and threshold selection. This is one filtered shard, not
a representative estimate of live traffic.

### Development experiment

Only the DOM network was fitted. The comparison used seeds 42, 43 and 44
with the same architecture and early stopping. Each development page was
scored using a cutoff calibrated on the other four domain-separated folds
with a 5% false alarm budget. The measured rate can exceed this target.
The weighted run gave extra weight to genuine pages with password inputs
and phishing pages without them, preserving each class total.

| Three-run means | Phishing caught | False alarms | False alarms with password | Misses without password |
| --- | ---: | ---: | ---: | ---: |
| Original | 74.7% | 4.9% | 30.0% | 41.9% |
| Expanded | 77.7% | 5.2% | 31.0% | 36.7% |
| Expanded and weighted | 75.4% | 5.1% | 19.5% | 31.4% |

Each run used 445 phishing and 947 genuine development pages, including
101 genuine pages with password inputs and 187 phishing pages without them.
See results/metrics/phase31_probe.json for counts. No candidate was exported.
The combined browser model still needs separate evaluation.

## Phase 3.2 hostname comparison

Run with the Phase 3.1 arrays, project Python environment, frontend dependencies
and Edge installed. Set PV_EDGE for a nonstandard Edge executable path.

```text
python -m training.phase32
python -m training.phase32_eval
python -m training.phase32_fusion
```

All candidates see the same lowercased ASCII hostname tokens. They receive
no paths, queries, credentials or page contents. Of 7,776 training rows,
6,804 fit weights and 972 from separate domain groups select the epoch.
The 1,398 development rows (446 phishing) are separate from both groups.
Neither test set participates. Seeds 42, 43 and 44 each use up to 15 epochs.

The CNN uses the existing 253-byte input. The recurrent models use 96 bytes.
The longest observed training and development inputs are 93 and 76 bytes.
A future release must route longer hosts to the original CNN or retrain
at full width. The hybrid applies convolution and pooling before two
16-unit LSTMs reading in opposite directions. Its shorter input and
pooling both affect latency, so speed differences are for these specific
implementations. The plain BiLSTM skips convolution and pooling before
the recurrent layer.

For each development fold, calibrate on the other four domain-separated
folds at 5% and 1% false alarm budgets. The measured rates can exceed
the budgets. Compare mean recall over seeds. The installed CNN is a
single reference trained with earlier data and model selection. These
are development estimates using recalibrated cutoffs. They do not
measure the complete extension or its current warning settings.

| Hostname model | Recall at review | False alarms | Recall at strong | Parameters |
| --- | ---: | ---: | ---: | ---: |
| Installed CNN reference | 38.1% | 5.4% | 13.7% | 14,737 |
| Retrained CNN | 40.6% | 5.1% | 18.8% | 14,737 |
| BiLSTM | 37.1% | 5.0% | 17.8% | 8,353 |
| CNN + BiLSTM | 42.7% | 5.0% | 22.4% | 13,249 |

See results/metrics/phase32.json for each run. The local Edge benchmark
warms up each scorer with 64 calls, then measures individual JavaScript
forward passes, excluding loading and feature extraction. Size is compact
JSON weight payload bytes before compression. All predictions must agree
with TensorFlow within 0.00001. Checkpoints stay in ignored models/phase32.

The hybrid led the review comparison. Seed 43 had the lowest internal
validation loss among hybrids. A direct swap into the frozen fusion model
reproduced six misses with eight false alarms instead of eleven at review,
but high-risk misses rose from 20 to 25 with one fewer false alarm.
This was a compatibility check on the original 349 calibration examples,
not an independent evaluation. Keep the installed branch and thresholds.
Retrain fusion with out-of-sample scores before considering deployment.

## Phase 3.3 content comparison

With the verified local Phase 3.1 training archive and caches, run

```text
python -m training.content33
python -m training.phase33
python -m training.export33
```

This is a development experiment on the PhreshPhish training subset only.
The old Phish360 heading cache cannot recover word order. Of 2,184 new
training examples, 15 matched multiple source rows and were excluded.
The remaining 2,169 examples span 2,037 domain groups and include 394
phishing pages and 1,775 legitimate pages. Neither test archive was scored.

Titles, headings, buttons, labels and paragraphs supply up to 96 ordered
word hashes. This avoids executing HTML and collecting input values.
The parser ignores common hidden and editable elements but cannot see CSS
or rendered changes. Tokens can collide and hashes can be guessed. Keep
the cache and fitted weights local. Expanded copy covered 2,164 pages
compared with 1,862 for the original heading extractor.

Five folds group domains and exact nonempty token sequences together.
On each rotation three folds train the new text branch, one fits a logistic
combiner and selects a review cutoff targeting 5% false alarms, and one
measures performance. Each page is evaluated once. The existing hostname,
DOM and heading branches were frozen. Structure includes form indicators.
Each neural text candidate used six epochs. The small two-head Transformer
was trained from scratch. Results do not describe pretrained language models.

| Signals | Phishing caught / 394 | False alarms / 1,775 |
| --- | ---: | ---: |
| Hostname | 132 | 94 |
| Structure and forms | 136 | 96 |
| Hostname and structure | 198 | 98 |
| Both plus existing headings | 202 | 102 |
| Word and word-pair TF-IDF with logistic regression alone | 243 | 85 |
| Hostname and TF-IDF | 273 | 89 |
| Hostname, structure and TF-IDF | 284 | 93 |
| Hostname, structure and text CNN | 201 | 99 |
| Hostname, structure and Transformer | 267 | 87 |
| Hostname and Transformer | 260 | 64 |

See results/metrics/phase33.json for all variants. The lowest-complexity
candidate worth comparing further uses hostname and TF-IDF. The three-input
version adds 11 detections at a cost of four extra false alarms. The separate
installed fusion replay at its existing review cutoff caught 313 with 307
false alarms. Masking its heading input caught 338 with 439 false alarms.
These operating points differ from the recalibrated comparison. No evidence
here establishes that the new models understand urgency or intent.

The optional export fits the linear branch on all usable training text
after evaluation. It checks prediction agreement with scikit-learn and saves
models/phase33/linear.json locally. Do not train fusion on in-sample scores
from this export. Use predictions from held-out folds. Browser parity,
calibration and final independent testing remain before deployment.

## Shortlist

| Source | Best use | What to check before adoption |
| --- | --- | --- |
| [Phish360](https://web.cs.hacettepe.edu.tr/~selman/phish360-dataset/) · [paper](https://doi.org/10.3390/app16020751) | First choice. The authors describe 10,748 samples from 2020–2023, with screenshots, URLs and brand metadata. Legitimate login pages make false alarms easier to study. | Confirm the image files match their metadata. Audit class labels, overlap with Phish-IRIS, usable samples per brand and terms of use. These pages still predate many current designs. |
| [Phishing and Legitimate Websites Dataset v2](https://zenodo.org/records/23477065) | Potential larger benchmark. Its 2026 listing describes 60,000 URL records, screenshots and URL features. | Verify the count of usable screenshot pairs, actual capture dates and license. The URL count alone cannot establish screenshot coverage. Check whether legitimate examples include logins. |
| [Phishpedia](https://github.com/lindsey98/Phishpedia) · [independent evaluation](https://www.mdpi.com/2076-3417/16/2/640) | Alternative external benchmark for visual brand recognition and phishing classification. | Check availability, class mapping and duplication with other corpora. Avoid relying on homepages alone as negative examples. |

This shortlist is based on published descriptions. Phish360 has since been downloaded. The main browser benchmark uses Phish360. Phish-IRIS results remain available separately.

## First evaluation before retraining

1. Keep the present model weights and both warning cutoffs fixed. Record the source, version and usage terms for each archive.
2. Work offline with stored screenshots and label metadata. Do not visit the addresses, execute HTML or publish captured images, private address paths, queries or account details.
3. Check every image decodes. Audit blank pages, challenges and broken captures. Preserve counts for exclusions. Check exact and perceptual duplicates against prior data. Keep related templates and domains together.
4. Reserve an untouched evaluation partition before experimenting. Use an existing held-out split when appropriate. Separately label genuine login pages, ordinary pages, familiar phishing brands and unfamiliar phishing brands. Leave ambiguous labels out of brand accuracy.
5. Run the current visual model alone, then evaluate the combined decision only for verified screenshot and hostname pairs. Keep historical blocklist coverage separate from visual accuracy. A contemporary list cannot reconstruct the list on the capture date.
6. Compare misses, false alarms on genuine login pages and unsupported-brand assignments at the same two cutoffs. Report denominators, capture periods and exclusions. Select future thresholds on validation data only.

For a current design check, add a small consented set of logged-out, redacted
screenshots of genuine pages across desktop and mobile layouts. Reserve it
for testing and explicitly label it as a benign-only check. It cannot measure
phishing recall.


## Next comparison

Check access and reuse terms for Phish360-Zeroday, described in the
[CrossPhire paper](https://doi.org/10.3390/app16020751) as 1,080 samples
from February 2025. If available, reserve this newer set for final testing.
Check its label mix before reporting false alarms. Separately test genuine
login pages, including current mobile and desktop layouts. Compare both
models on identical held-out pages and record misses and false alarms per
100 in each group. Do not tune on that final comparison.

## Offline Phish360 evaluation

The [academic access form](https://docs.google.com/forms/d/e/1FAIpQLSciuCcXbXalfOB5X4DAEm6GUAMKVriImayq0Xjg5tLBbzZB4w/viewform)
describes 7,977 development and 2,771 test examples. Cite the CrossPhire paper
when publishing. Check the actual capture dates because the project page
and paper give different end years. Keep extracted data outside Git.

Run the following from the repo root. Enter the dataset password at the
prompt. No URLs or HTML are extracted. Some label files contain brand names.
Only accept phishing folder names starting with P when the label agrees
with the suffix or says phish. Require legitimate in L folders.

```powershell
.\.venv\Scripts\python.exe -B -m training.prepare_phish360 data\raw\phish360.zip
.\.venv\Scripts\python.exe -B -m training.phish360 data\processed\phish360
```

Use only rows marked 0 in the similar_earlier column of audit.csv.
Rows marked excluded have missing or conflicting labels or unusable images.
Rows marked 1 have a perceptual hash within four bits of a previous image,
including Phish-IRIS. This is a conservative screen. Similar layouts can
be different websites. Check domain overlap separately before reporting
generalization to unseen sites. Do not tune on the official test set.

## Phish360 model comparison

After preparing the audited arrays, run the following in the project root.
The hostname command asks for the publisher ZIP password. Keep the local
token cache private because the hostname encoding is reversible.

```powershell
.\.venv\Scripts\python.exe -B -m training.hosts360
.\.venv\Scripts\python.exe -B -m training.features360
.\.venv\Scripts\python.exe -B -m training.compare360
npm.cmd --prefix frontend run build
```

The visual checkpoint is a classifier head requiring the frozen backbone
from the original screen.keras. The hostname checkpoint takes 253 ASCII
byte values with zero padding on the left. The hybrid averages both scores.
The paired dashboard uses this hybrid. The extension uses the page model below.

## Browser and expanded brand models

```powershell
.\.venv\Scripts\python.exe -B -m training.page360
.\.venv\Scripts\python.exe -B -m training.fusion360
.\.venv\Scripts\python.exe -B -m training.brands360
npm.cmd --prefix frontend run build
```

The first command needs the publisher password for the archived HTML.
Use `--reuse` only if the matching page feature cache is already present.
The parser reads inert tags and headings without executing pages. The fusion
trainer freezes the existing branch models and partitions the 1,393 usable
development pages by domain into 1,044 fitting and 349 calibration pages.
The base models previously used this development pool for model selection.
The official test contains 2,598 usable browser examples. Dynamic behavior
rules have only been exercised on local fixtures.

The visual classifier uses audited training folder labels, merging Office and
Outlook under Microsoft. Classes need at least 15 training examples. The
official test side supplies binary labels only, so brand recognition is checked
separately on the named Phish-IRIS test arrays. The 32-way classifier and
fusion model have independent targets and evaluation files.
