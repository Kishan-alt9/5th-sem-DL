# PhishVision experiment results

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
