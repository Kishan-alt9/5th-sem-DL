# PhishVision experiment results

## Browser model, 21 December 2026

The hostname CNN and two page networks feed a final neural network that also
receives availability and form indicators. Thresholds use a separate set of
349 development pages. The fitting split includes 1,044 unique page records
and an extra copy of each with the heading input masked. The two thresholds
targeted 5% and 1% false alerts on calibration data.

| Cutoff | Phishing detected | Missed | Legitimate pages flagged | Correct negatives |
| --- | ---: | ---: | ---: | ---: |
| Review or high, 0.15184 | 1,141 | 72 | 114 | 1,271 |
| High only, 0.69836 | 915 | 298 | 32 | 1,353 |

At the review setting the network flagged 94.1% of 1,213 phishing pages
and 8.2% of 1,385 legitimate pages. At the high setting these rates were
75.4% and 2.3%. See [fusion360.json](results/metrics/fusion360.json).

These are retrospective results on 2,598 Phish360 snapshots. The same benchmark
has been examined during development. Four records without usable page features
were excluded. The numbers exclude live events, address rules and optional
images. The browser can see different page structures from the archived HTML.
Independent live validation is still needed.

## Expanded brand experiment

The new frozen MobileNetV2 classifier trained on 1,676 named screenshots across
32 labels. The best validation loss occurred at epoch 21. On the 405 named
validation targets it accepted 101 and got 95 right. At the 0.93 threshold it
also made 48 predictions among 993 other validation pages without supported
target labels. The named Phish-IRIS test has 501 images spanning 14 labels.
The first guess was right 283 times. After abstention, 102 out of 104 shown
predictions were correct, with 397 withheld. This measures the new classifier
alone. It excludes the optional four-way fallback and says nothing about the
18 classes absent from this external set. See [brands360.json](results/metrics/brands360.json).

## Original four-way experiment

19 December 2026 · Python 3.11.7 · TensorFlow 2.20.0 · CPU · seed 42

**What was measured?** The top visual brand on 213 held-out screenshots and
rejection on another 288 screenshots of unsupported brands. **Phishing detection
accuracy is unmeasured.** The archive did not provide verified screenshot, URL
and independent site-label triples. Never count a classroom URL example as a
real phishing verdict.

## Data audit

The [Phish-IRIS v1 archive](https://data.mendeley.com/datasets/tk4fkswtj5/1)
contained 2,849 decodable screenshots. We counted 400 repeated file hashes.
After visual grouping, 509 redundant rows, 16 conflicting rows and 1,359
mixed "other" rows were excluded. The 400 exact repeats overlap these exclusions.
Two conflicting groups linked "other" and PayPal. The similarity check
cannot establish what each person saw or identify every reused design.

| Brand | Train | Validation | Test | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Dropbox | 30 | 7 | 38 | 0.512 | 0.553 | 0.532 |
| Microsoft | 21 | 5 | 52 | 0.732 | 0.577 | 0.645 |
| PayPal | 60 | 15 | 82 | 0.747 | 0.756 | 0.752 |
| Yahoo | 26 | 7 | 41 | 0.708 | 0.829 | 0.764 |
| Total / macro mean | 137 | 34 | 213 | 0.675 | 0.679 | 0.673 |

These are top-choice scores before rejection. The other ten named brands supplied
293 validation and 288 test images for rejection checks. Train and validation
came only from the publisher's train folder. No selected group or identical file
hash appeared twice in the saved splits. Brightness augmentation affected training only.

## Model comparison

| Model | Correct top choices | Accuracy | Macro F1 | Epochs run | Best epoch |
| --- | ---: | ---: | ---: | ---: | ---: |
| Frozen MobileNetV2 plus trained head | 147/213 | 69.01% | 0.673 | 11 | 5 |
| Small CNN trained from scratch | 100/213 | 46.95% | 0.474 | 12 | 6 |

The same data, brightness changes, class weighting, batch size, maximum epoch
count and early stopping rule were used. MobileNetV2 had access to ImageNet
pretraining. The baseline learned three convolution blocks from scratch. A single
seed on one dataset provides limited evidence about generalization.

The MobileNetV2 run took 37.61 seconds through saving, including a disposable
16-image smoke update and feature extraction. The comparison run recorded
11.58 seconds through fitting. Neither timer includes data preparation. The main
model reached 99.64% training accuracy by epoch 11 while validation accuracy was
67.65%. This gap suggests overfitting. Epoch 5 had the lowest validation loss
(0.7824) and 70.59% validation accuracy. The saved model was reloaded and checked.

## What changes when the model can decline?

Validation selected a **0.91** cutoff. It retained a correct prediction for
14/34 supported examples and rejected 259/293 unsupported examples. The test data
were reserved until the rule was fixed.

| Held-out group | Result |
| --- | --- |
| 213 supported screenshots | 63 accepted (29.58% coverage), 150 declined |
| 63 accepted supported screenshots | 62 correct and one wrong (98.41% correct among those accepted) |
| 288 unsupported screenshots | 253 declined (87.85%), 35 wrongly assigned to a supported brand |

The high fraction correct among accepted supported examples excludes most
supported inputs and all unsupported inputs. **It is unsuitable as an overall
accuracy claim.** One accepted Microsoft screenshot was called Dropbox with a
93.39% score. Of 38 Dropbox examples, 15 had PayPal as their top choice before
rejection. Review [all mistakes](results/metrics/mistakes.json) and the local
image sheet in data/processed/mistakes.png for examples.

![Training and validation curves](results/graphs/learning.png)

![Rows are actual brands and columns are top predictions](results/graphs/confusion.png)

[Class distribution](results/graphs/distribution.png) · [Full report](results/metrics/classification_report.json) · [Evaluation](results/metrics/evaluation.json) · [Baseline](results/metrics/baseline.json) · [Reproduction commands](README.md#reproduce-the-experiment)

A future paired evaluation should count incorrect warnings on legitimate pages,
missed impersonation attempts and unverifiable cases separately. Review label
quality and remove any overlap with training before using a second dataset.

## Screening across brands (v2)

This separate model reuses the frozen MobileNetV2 feature extractor and trains
a binary head. The [Phish-IRIS source](https://data.mendeley.com/datasets/tk4fkswtj5/1)
assigns phishing screenshots to named folders and comparison pages to other.
After excluding duplicate and conflicting groups, we used 586 training,
166 validation and 1,493 test images. The 79 retained screenshots from the three reserved
brands in the publisher training split were left out altogether. The four-brand
classification head was not used to produce the binary scores.

| Image-only threshold | Flagged phishing / 501 | Flagged comparison / 992 | Flagged on excluded brands / 96 |
| --- | ---: | ---: | ---: |
| Elevated (0.823) | 175 | 17 | 15 |
| Review or elevated (0.518) | 392 | 155 | 50 |

The elevated threshold limited validation false alarms to 5%. After the first
test exposed poor recall, a secondary review cutoff was selected by maximizing
balanced accuracy on validation. The second row is exploratory on the same
test set. It includes the first row. A new independent evaluation is needed.
The excluded brands were Amazon, Facebook and DHL. They had no images in the
binary training or tuning sets.

This is a historical screenshot experiment. Ordinary pages and login pages
differ visually even when both are legitimate. This can inflate estimates.
Neither row measures malware detection, current internet coverage, or the final
combined warning system. Domain reputation is a separate lookup. Cache matches
were tested without loading listed websites. See results/metrics/screen.json.

## Supplemental brand experiment

We fit a kernel ridge classifier on 648 normalized MobileNetV2 embeddings
with 13 brand labels and an other category. We chose a minimum score of
0.35 on 183 validation images (30 correct out of 32 suggestions). Only
new labels after a primary abstention can appear. The score is not a
probability. All three brands held out of binary screening were eligible
for this separate training task.

On 1,493 historical test images the fallback suggested a name 146 times.
127 matched the label (87.0% of suggestions). It identified 127 of 288
extra-brand examples (44.1%). Six comparison pages received hints. Amazon
had no accepted matches in nine images. See results/metrics/references.json.
The original four-brand classifier can still make a wrong prediction before
the fallback runs. No additional address-verification coverage is claimed.

A separate RBF SVM screen used the original binary splits. Validation AUC
selected gamma 2 and C 20. Validation false-alarm budgets of 20% and 5%
gave cutoffs 0.495 and 0.590. The test AUC was 0.916. At review it flagged
397/501 and 122/992 comparison pages, including 43/96 detections on reserved
brands. At the stronger setting these counts were 277, 27 and 22 respectively.
We retained the existing screen because review detections on reserved brands
fell from 50 to 43. This comparison reuses the test set and needs replication.

## Phish360 comparison on 2,602 held-out pages

We removed 581 development images from 138 registrable domains that also
occurred in the test split. We used the offline public suffix snapshot,
grouped related hosts and split the remaining examples into 5,592 training
and 1,398 validation pages. All four experiments share the test set of
1,214 phishing and 1,388 legitimate pages. The historical Phish-IRIS data
lacks paired hosts, so cross-corpus domain separation cannot be confirmed.

| Model | Caught | False alarms | Recall | False alarm rate |
| --- | ---: | ---: | ---: | ---: |
| Original live visual cutoff | 962 | 395 | 79.2% | 28.5% |
| Original adjusted | 772 | 192 | 63.6% | 13.8% |
| New visual | 1139 | 168 | 93.8% | 12.1% |
| Hostname | 599 | 171 | 49.3% | 12.3% |
| Equal average | 1154 | 170 | 95.1% | 12.2% |

Except for the first row, thresholds allow up to 10% false alarms on
validation. The stricter 5% validation setting yielded 1,096 detections
and 92 false alarms for the hybrid on test. Both settings exceeded their
validation budgets on test. The dashboard uses this hybrid on screenshot submissions.
The dataset class balance differs from ordinary browsing. This comparison
excludes the independent address and brand rules. See comparison360.json
for exact metrics. Source: Almakhamreh and Bozkir (2026), [CrossPhire](https://doi.org/10.3390/app16020751).
