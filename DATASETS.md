# What to test next

The current dashboard uses the 2018 [Phish-IRIS archive](https://doi.org/10.17632/tk4fkswtj5.1).
Its comparison pages were collected at random. A detector can learn to flag
login layouts even when the site is genuine. Our next evaluation should
include real sign-in pages as well as ordinary homepages.

## Shortlist

| Source | Best use | What to check before adoption |
| --- | --- | --- |
| [Phish360](https://web.cs.hacettepe.edu.tr/~selman/phish360-dataset/) · [paper](https://doi.org/10.3390/app16020751) | First choice. The authors describe 10,748 samples from 2020–2023, with screenshots, URLs and brand metadata. Legitimate login pages make false alarms easier to study. | Confirm the image files match their metadata. Audit class labels, overlap with Phish-IRIS, usable samples per brand and terms of use. These pages still predate many current designs. |
| [Phishing and Legitimate Websites Dataset v2](https://zenodo.org/records/23477065) | Potential larger benchmark. Its 2026 listing describes 60,000 URL records, screenshots and URL features. | Verify the count of usable screenshot pairs, actual capture dates and license. The URL count alone cannot establish screenshot coverage. Check whether legitimate examples include logins. |
| [Phishpedia](https://github.com/lindsey98/Phishpedia) · [independent evaluation](https://www.mdpi.com/2076-3417/16/2/640) | Alternative external benchmark for visual brand recognition and phishing classification. | Check availability, class mapping and duplication with other corpora. Avoid relying on homepages alone as negative examples. |

This shortlist is based on published descriptions. No new corpus has been downloaded, validated or included in the reported results.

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
