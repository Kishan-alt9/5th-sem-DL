# PhishVision viva notes

## A short explanation to say aloud

The extension runs its trained models inside Chrome. When I open a website, it looks at four things. First, a 1D CNN
reads the hostname character by character. Second, a neural network checks
the page structure, including links, forms and input fields. Third, a text
classifier looks for patterns in page headings. Finally, the extension watches
how sign-in forms change while the page is open.

A small neural network combines the model outputs with form and availability
features. It produces a score. I used validation data to choose separate
cutoffs for review and high risk. A form switching to an unencrypted destination
can also trigger a warning directly. The model can analyze a page without
knowing which brand it represents.

Before loading a page, Chrome also checks local lists of reported phishing
and malware domains. This can stop a known threat before its page loads.
The model evaluates pages that get through, including unfamiliar sites.
A model warning can appear only after the page starts loading. The test
results in Performance measure the model separately from these lists.

## Show this in class

1. Open [the offline demo](http://127.0.0.1:8000/#demo). Choose **Read an article**.
   The example uses a simulated page. The trained models compute the results live.
2. Choose **Add a sign-in form**. Point out that the hostname score is unchanged.
   The structure score changes while the heading score stays fixed. A login form by itself is common.
3. Choose **Change its destination**. The final neural score can stay the same
   while the behavior warning changes. The form is disabled and never sends anything.
   Toggle **Use a sign-in heading** to change the text input independently.
4. Open **Performance** and select **All warnings**. Point to the two grids.
   "Imagine 100 phishing pages and 100 genuine ones. In this test, we caught
   about 94 of the phishing pages and warned about 8 genuine ones by mistake."
   Switch to **High risk only**. "Now we catch about 75 and give just 2 false
   alarms. Which would you prefer?" Both views replay the same archived test.
   Across all 2,598 pages, including suspicious warnings caught 226 more
   phishing pages and caused 82 more false alarms. Live settings stay unchanged.
5. Explain that the optional screenshot tool can suggest one of 32 brands.
   Four have reviewed login addresses. The browser model runs regardless.

## Questions to expect

- **What did you train?** A final neural network with eight inputs, hidden
  layers of 12 and 6 units, and a sigmoid output. It combines a hostname
  score, DOM score, text score, two availability flags and three form cues.
  The project also includes trained branch networks and a separate visual model.
- **How does the NLP part work?** We convert heading words into 1,024 buckets.
  A neural text classifier learns which combinations occur on phishing pages.
  Hash collisions, unsupported scripts and missing headings limit this check.
- **Was live behavior learned?** Training data contained snapshots. We retain
  form cues as the page changes and use explicit safeguards for risky destinations.
  A separate labeled event dataset would be needed to learn those changes.
- **How do you handle an unfamiliar brand?** The four automatic checks still
  run. Visual recognition can decline to name a brand. A pasted URL alone
  cannot supply a live document.
- **What is the most important limitation?** The benchmark is historical,
  and we inspected it during development. Ordinary login pages can trigger
  warnings. The system cannot certify a page as safe.

## Original screenshot specialist

The following notes document the older four-brand component, which is still
available as a fallback for optional screenshots.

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

## Phase 2 checkout demo

Open the demo and scroll to **Would you pay on this page?** Start with the
ordinary sale. Add pressure to buy, then try the changed destination and
script examples separately. Each button creates a fresh checkout. Ask the
class why a genuine checkout might also use an external payment provider.

The link preview uses a trained CNN. The separate domain network uses 11
features of the address and public suffix. It misses many phishing pages
on its own. The shop and checkout examples use observable warning clues,
not trained fraud labels. They provide reasons to investigate and do not
prove fraud. No actual payments, malicious scripts or live scam sites are needed.
