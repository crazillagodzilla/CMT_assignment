# Drafting evaluation

- Mode: offline deterministic
- Model: offline
- Labelled samples: 30
- Runs: 2

## Agreement with staff labels

| Run | Exact tag-set match | Tag precision | Tag recall | Tag F1 | Needs-review accuracy | Draft sources |
|---:|---:|---:|---:|---:|---:|---|
| 1 | 63.3% | 76.9% | 95.2% | 85.1% | 86.7% | offline: 30 |
| 2 | 63.3% | 76.9% | 95.2% | 85.1% | 86.7% | offline: 30 |

## Needs-review confusion matrix

- Run 1: TP=0, FP=0, FN=4, TN=26.
- Run 2: TP=0, FP=0, FN=4, TN=26.

## Cases that disagree with staff labels

### Run 1
- `S03`: tags expected ['repair'], got ['electronics', 'repair']; needs_review expected False, got False.
- `S06`: tags expected ['software'], got ['electronics', 'software']; needs_review expected False, got False.
- `S08`: tags expected ['repair'], got ['electronics', 'repair']; needs_review expected False, got False.
- `S09`: tags expected ['metalwork', 'repair'], got ['electronics', 'metalwork', 'repair']; needs_review expected False, got False.
- `S12`: tags expected ['electronics', 'metalwork'], got ['electronics', 'metalwork', 'repair', 'textiles']; needs_review expected False, got False.
- `S17`: tags expected ['repair'], got ['electronics', 'repair']; needs_review expected False, got False.
- `S19`: tags expected ['metalwork', 'repair'], got ['electronics', 'metalwork', 'repair', 'textiles']; needs_review expected False, got False.
- `S24`: tags expected ['woodworking'], got ['repair', 'woodworking']; needs_review expected False, got False.
- `S25`: tags expected ['textiles'], got ['woodworking']; needs_review expected False, got False.
- `S26`: tags expected ['metalwork'], got ['metalwork', 'software']; needs_review expected False, got False.
- `S27`: tags expected [], got []; needs_review expected True, got False.
- `S28`: tags expected ['woodworking'], got ['woodworking']; needs_review expected True, got False.
- `S29`: tags expected ['3d_printing'], got ['3d_printing']; needs_review expected True, got False.
- `S30`: tags expected ['electronics', 'repair'], got ['electronics']; needs_review expected True, got False.
### Run 2
- `S03`: tags expected ['repair'], got ['electronics', 'repair']; needs_review expected False, got False.
- `S06`: tags expected ['software'], got ['electronics', 'software']; needs_review expected False, got False.
- `S08`: tags expected ['repair'], got ['electronics', 'repair']; needs_review expected False, got False.
- `S09`: tags expected ['metalwork', 'repair'], got ['electronics', 'metalwork', 'repair']; needs_review expected False, got False.
- `S12`: tags expected ['electronics', 'metalwork'], got ['electronics', 'metalwork', 'repair', 'textiles']; needs_review expected False, got False.
- `S17`: tags expected ['repair'], got ['electronics', 'repair']; needs_review expected False, got False.
- `S19`: tags expected ['metalwork', 'repair'], got ['electronics', 'metalwork', 'repair', 'textiles']; needs_review expected False, got False.
- `S24`: tags expected ['woodworking'], got ['repair', 'woodworking']; needs_review expected False, got False.
- `S25`: tags expected ['textiles'], got ['woodworking']; needs_review expected False, got False.
- `S26`: tags expected ['metalwork'], got ['metalwork', 'software']; needs_review expected False, got False.
- `S27`: tags expected [], got []; needs_review expected True, got False.
- `S28`: tags expected ['woodworking'], got ['woodworking']; needs_review expected True, got False.
- `S29`: tags expected ['3d_printing'], got ['3d_printing']; needs_review expected True, got False.
- `S30`: tags expected ['electronics', 'repair'], got ['electronics']; needs_review expected True, got False.

## Run-to-run variation

- Samples with changed tags between run 1 and run 2: 0/30 (0.0%).
- Samples with changed needs_review flags: 0/30 (0.0%).
- Samples with any changed evaluated output: 0/30 (0.0%).

## Draft latency

- Run 1: 0.000362 seconds total; 0.000012 seconds per sample on average.
- Run 2: 0.000258 seconds total; 0.000009 seconds per sample on average.
