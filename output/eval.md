# Drafting evaluation

- Mode: configured model API
- Model: gemini-3.5-flash-lite
- Labelled samples: 30
- Runs: 2

## Agreement with staff labels

| Run | Exact tag-set match | Tag precision | Tag recall | Tag F1 | Final pipeline flag accuracy | Final pipeline flag precision | Final pipeline flag recall | Final pipeline flag F1 | Draft sources |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 86.7% | 93.2% | 97.6% | 95.3% | 63.3% | 23.1% | 75.0% | 35.3% | llm: 30 |
| 2 | 73.3% | 87.0% | 95.2% | 90.9% | 63.3% | 23.1% | 75.0% | 35.3% | llm: 30 |

## Final pipeline flag confusion matrix

- Run 1: TP=3, FP=10, FN=1, TN=16.
- Run 2: TP=3, FP=10, FN=1, TN=16.

## Model flag before pipeline validation

This measures the model's own needs_review boolean separately from the final flag, which can also be raised by validation warnings.

| Run | Accuracy | Precision | Recall | F1 | TP | FP | FN | TN |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 96.7% | 100.0% | 75.0% | 85.7% | 3 | 0 | 1 | 26 |
| 2 | 96.7% | 100.0% | 75.0% | 85.7% | 3 | 0 | 1 | 26 |

## Cases that disagree with staff labels

### Run 1
- `S01`: tags expected ['repair'], got ['repair']; needs_review expected False, final flag True, model flag False.
  - Model review reasons: ["Model returned evidence that was not an exact source-text quote; it was omitted."]
- `S02`: tags expected ['3d_printing', 'software'], got ['3d_printing', 'software']; needs_review expected False, final flag True, model flag False.
  - Model review reasons: ["Model returned evidence that was not an exact source-text quote; it was omitted."]
- `S03`: tags expected ['repair'], got ['repair']; needs_review expected False, final flag True, model flag False.
  - Model review reasons: ["Model returned evidence that was not an exact source-text quote; it was omitted."]
- `S04`: tags expected ['electronics', 'repair'], got ['electronics', 'repair']; needs_review expected False, final flag True, model flag False.
  - Model review reasons: ["Model returned evidence that was not an exact source-text quote; it was omitted."]
- `S05`: tags expected ['software'], got ['software']; needs_review expected False, final flag True, model flag False.
  - Model review reasons: ["Model returned evidence that was not an exact source-text quote; it was omitted."]
- `S06`: tags expected ['software'], got ['software']; needs_review expected False, final flag True, model flag False.
  - Model review reasons: ["Model returned evidence that was not an exact source-text quote; it was omitted."]
- `S07`: tags expected ['textiles'], got ['textiles']; needs_review expected False, final flag True, model flag False.
  - Model review reasons: ["Model returned evidence that was not an exact source-text quote; it was omitted."]
- `S08`: tags expected ['repair'], got ['repair']; needs_review expected False, final flag True, model flag False.
  - Model review reasons: ["Model returned evidence that was not an exact source-text quote; it was omitted."]
- `S09`: tags expected ['metalwork', 'repair'], got ['metalwork', 'repair']; needs_review expected False, final flag True, model flag False.
  - Model review reasons: ["Model returned evidence that was not an exact source-text quote; it was omitted."]
- `S10`: tags expected ['3d_printing'], got ['3d_printing']; needs_review expected False, final flag True, model flag False.
  - Model review reasons: ["Model returned evidence that was not an exact source-text quote; it was omitted."]
- `S12`: tags expected ['electronics', 'metalwork'], got ['electronics', 'metalwork', 'repair']; needs_review expected False, final flag False, model flag False.
- `S17`: tags expected ['repair'], got ['electronics', 'repair']; needs_review expected False, final flag False, model flag False.
- `S26`: tags expected ['metalwork'], got ['metalwork', 'software']; needs_review expected False, final flag False, model flag False.
- `S30`: tags expected ['electronics', 'repair'], got ['repair']; needs_review expected True, final flag False, model flag False.
### Run 2
- `S03`: tags expected ['repair'], got ['electronics', 'repair']; needs_review expected False, final flag False, model flag False.
- `S04`: tags expected ['electronics', 'repair'], got ['electronics']; needs_review expected False, final flag False, model flag False.
- `S06`: tags expected ['software'], got ['electronics', 'software']; needs_review expected False, final flag False, model flag False.
- `S10`: tags expected ['3d_printing'], got ['3d_printing', 'repair']; needs_review expected False, final flag False, model flag False.
- `S11`: tags expected ['electronics', 'woodworking'], got ['electronics', 'woodworking']; needs_review expected False, final flag True, model flag False.
  - Model review reasons: ["Model returned evidence that was not an exact source-text quote; it was omitted."]
- `S12`: tags expected ['electronics', 'metalwork'], got ['electronics', 'metalwork', 'repair']; needs_review expected False, final flag True, model flag False.
  - Model review reasons: ["Model returned evidence that was not an exact source-text quote; it was omitted."]
- `S13`: tags expected ['metalwork'], got ['metalwork']; needs_review expected False, final flag True, model flag False.
  - Model review reasons: ["Model returned evidence that was not an exact source-text quote; it was omitted."]
- `S14`: tags expected ['software', 'textiles'], got ['electronics', 'software', 'textiles']; needs_review expected False, final flag True, model flag False.
  - Model review reasons: ["Model returned evidence that was not an exact source-text quote; it was omitted."]
- `S15`: tags expected ['3d_printing', 'textiles'], got ['3d_printing', 'textiles']; needs_review expected False, final flag True, model flag False.
  - Model review reasons: ["Model returned evidence that was not an exact source-text quote; it was omitted."]
- `S16`: tags expected ['3d_printing', 'electronics'], got ['3d_printing', 'electronics']; needs_review expected False, final flag True, model flag False.
  - Model review reasons: ["Model returned evidence that was not an exact source-text quote; it was omitted."]
- `S17`: tags expected ['repair'], got ['repair']; needs_review expected False, final flag True, model flag False.
  - Model review reasons: ["Model returned evidence that was not an exact source-text quote; it was omitted."]
- `S18`: tags expected ['3d_printing', 'metalwork'], got ['3d_printing', 'metalwork']; needs_review expected False, final flag True, model flag False.
  - Model review reasons: ["Model returned evidence that was not an exact source-text quote; it was omitted."]
- `S19`: tags expected ['metalwork', 'repair'], got ['metalwork', 'repair']; needs_review expected False, final flag True, model flag False.
  - Model review reasons: ["Model returned evidence that was not an exact source-text quote; it was omitted."]
- `S20`: tags expected ['software', 'textiles'], got ['software', 'textiles']; needs_review expected False, final flag True, model flag False.
  - Model review reasons: ["Model returned evidence that was not an exact source-text quote; it was omitted."]
- `S26`: tags expected ['metalwork'], got ['metalwork', 'software']; needs_review expected False, final flag False, model flag False.
- `S30`: tags expected ['electronics', 'repair'], got ['repair']; needs_review expected True, final flag False, model flag False.

## Run-to-run variation

- Samples with changed tags between run 1 and run 2: 6/30 (20.0%).
- Samples with changed needs_review flags: 20/30 (66.7%).
- Samples with changed model needs_review flags: 0/30 (0.0%).
- Samples with any changed evaluated output: 20/30 (66.7%).

## Draft latency

- Run 1: 14.337397 seconds total; 0.477913 seconds per sample on average.
- Run 2: 12.095632 seconds total; 0.403188 seconds per sample on average.
