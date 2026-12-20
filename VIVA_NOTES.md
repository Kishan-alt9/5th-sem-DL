# PhishVision viva notes

## A short explanation to say aloud

A fake login page can copy a company's design. I use a convolutional neural
network to recognize the brand shown in a screenshot. Separately, a URL parser
extracts the hostname without opening the website. If the visual model is
confident enough, I look for that exact hostname in a reviewed list for the
brand. A mismatch is a warning to check independently. When the evidence is weak,
the tool says it cannot verify the page.

For example, the model can recognize PayPal in a screenshot. An address ending
in an unrelated host can contain the word PayPal in its path. The URL parser
separates the two. The visual model answers who the screen resembles, and the
rule answers whether the address agrees.

## Walk through the implementation

1. The React dashboard accepts a screenshot and address. Pillow checks the format, size
   and readability in memory. The program never opens the address.
2. Convert to RGB, resize to 224 × 224 pixels and divide each channel by 127.5,
   then subtract 1. This maps black to −1 and white to 1, as MobileNetV2 expects.
3. The frozen CNN turns local patterns into 1,280 pooled features. A dense
   layer combines them. ReLU keeps positive responses. Dropout randomly silences
   some neurons during training so the model relies less on individual features.
4. Softmax produces four numbers adding to one. Keep the highest-scoring class
   only at or above 0.91. A lower score leaves the brand unknown.
5. The address rule checks an exact host. The app presents the visual evidence,
   host, decision and suggested action. Optional Grad-CAM highlights positive
   visual contributions to the selected class, with no judgment about the URL.

## 25 likely viva questions

1. **What problem does PhishVision address?** It warns when a recognizable
   brand appears with an address outside its reviewed list.
2. **Why use two inputs?** A picture shows appearance. The URL supplies an
   address. Neither alone proves who controls a page.
3. **What does the model learn?** It learns four visual brand labels. The
   dataset's phishing status is a different target.
4. **Why a CNN?** A small filter looks for patterns across an image. Deeper
   layers combine edges and shapes into larger visual structures.
5. **Why MobileNetV2?** Its efficient convolution blocks keep computation
   manageable on a laptop. Pretrained weights reduce the need for many examples.
6. **What is transfer learning?** Reusing patterns learned on a large dataset
   to solve a different task with a small amount of labeled data.
7. **What does frozen mean?** The pretrained filters stay fixed. Only the new
   classification layers change, so we can reuse extracted features.
8. **Why resize and normalize?** Every input must have the same dimensions
   and numeric range as the model expects. Stretching can distort wide pages.
9. **Why global average pooling?** It averages each feature map into one number.
   This gives the dense layer fewer inputs and reduces trainable parameters.
10. **Why use dropout?** Randomly disabling 35% of the hidden activations during
    training discourages memorization. Prediction uses the full network.
11. **What are Adam and cross-entropy?** Cross-entropy penalizes assigning too
    little probability to the correct brand. Adam adjusts the weights to reduce
    this loss. Sparse means the correct class is an integer.
12. **Why class weights?** There were 60 training PayPal images and 21 Microsoft
    images. Larger weights for smaller classes reduce the majority's influence.
13. **How did you augment data?** Each training screenshot received one extra
    brightness variation. Horizontal flips would reverse words and logos.
14. **Why three splits?** Training updates weights. Validation chooses the
    checkpoint and cutoff. Held-out testing measures the resulting system.
15. **How did you check leakage?** We counted matching file hashes, grouped
    visually similar screenshots and kept a single representative per group.
    The tests check that saved groups and byte hashes do not repeat.
16. **Why exclude “other”?** A legitimate page can display a supported brand.
    We set mixed images aside and used ten other named brands to test rejection.
17. **Why early stopping?** Training accuracy kept rising while validation
    loss stopped improving. We restored the lowest-loss checkpoint at epoch 5.
18. **How was 0.91 chosen?** On validation images we compared candidate cutoffs.
    We gave equal importance to correctly accepting known brands and rejecting
    unsupported ones. The best combined score gave 0.91.
19. **Can a confident prediction be wrong?** Yes. One Microsoft test screenshot
    received a 93.39% Dropbox score. A brand score cannot measure maliciousness.
20. **Why exact host matching?** A brand name can appear anywhere in an address.
    Only the parsed host is relevant to this rule. Case and a final DNS dot are
    normalized. Extra subdomains still require their own reviewed entries.
21. **Does a matching host mean safety?** No. A compromised page or a misleading
    screenshot can pass the rule. An omitted legitimate sign-in host can also
    trigger a false warning.
22. **What are precision, recall and F1?** Precision asks how many predictions
    of a brand were right. Recall asks how many real examples of that brand were
    found. F1 is their harmonic mean. Macro F1 weights each brand equally.
23. **How do you read a confusion matrix?** Rows are true labels and columns are
    predictions. The diagonal counts correct answers. The Dropbox row shows
    15 screenshots whose top prediction was PayPal.
24. **What does Grad-CAM explain?** It uses gradients to weight the last visual
    feature maps. Warm regions helped the chosen brand score. The map cannot
    explain host ownership, prove causation or identify malicious code.
25. **What can you claim from this experiment?** MobileNetV2 got 147/213 top
    choices correct versus 100/213 for the small CNN. With the cutoff, 150/213
    supported images were declined and 35/288 unsupported images were accepted.
    Measuring phishing detection requires reliable screenshot, address and site
    labels together. That remains future work.

## If asked how to improve it

Collect newer screenshots with independent labels, audit ambiguous groups,
include real third-party login flows and measure false warnings and missed
attacks on a separate paired dataset. Compare several training seeds and
inspect errors before changing the model or threshold.


## React dashboard and extension

Both React interfaces use the same local Python API. You can paste a link into
either interface to check its domain without opening it. The Chrome popup
also checks the visible tab on demand. The dashboard supports screenshot
uploads, optional Grad-CAM and a comparison of warning thresholds.
Rejected brand guesses stay hidden, so an unrelated page does not get a
ranking of unsupported login brands. The local HaGeZi list can warn about
a reported threat even if there is no login form or familiar logo.
The original model names four brands. The separate screen model estimates
visual resemblance to historical phishing screenshots for any brand. Neither
score measures the probability of malware. Report the two models separately.

## Demonstrate performance

Open Performance and switch from the review preset to strong warnings.
On the same screenshots this reduces false alarms from 155 to 17 and raises
missed phishing examples from 109 to 326. The slider replays a saved test,
so changing it cannot modify live scans. Explain the count in a selected
outcome cell, then show that 30 of the 52 Microsoft examples had the
correct first guess. Brand accuracy, page screening and list matches answer
different questions. The screen test does not establish live safety.

## How to explain the visual detector

MobileNetV2 turns a 224 by 224 RGB screenshot into 1,280 numbers.
We freeze the pretrained network and train a small classifier on top.
Its sigmoid score measures resemblance to examples labeled phishing.
A warning can be wrong, especially when a genuine login looks similar.
The local threat list and brand address rules run separately.

At the review cutoff on Phish-IRIS, 392 phishing examples triggered a warning
and 109 were missed. Of the comparison pages, 155 triggered a warning and 837
did not. Recall asks how many phishing examples were caught. Precision asks
how many warnings were correct. F1 balances both. A classifier that never
warned would get 992 of 1,493 correct but miss every phishing example.

## How the Phish360 experiment works

The image branch freezes MobileNetV2 and trains a new dense classifier on
1,280 features. The hostname branch learns character patterns using an
embedding and two one-dimensional convolutions. It never visits a website.
We average both outputs, then compare against a threshold chosen on
validation. Separate domains help test whether the system can handle new
sites. Adding the hostname branch caught 15 more phishing examples but
also flagged two more legitimate pages than the image model alone.
The 95.1% figure is recall on a specific dataset, not overall accuracy.
