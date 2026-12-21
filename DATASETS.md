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
