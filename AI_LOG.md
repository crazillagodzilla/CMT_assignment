# AI log

## Tools used

- Copilot SDK in VS Code: inspected the supplied task/data formats and helped
  implement the pipeline, tests, and project documentation. Changes were checked
  against the input files and with the test suite.
- Ollama with `gemma3:4b`: tested one local model draft against the application's
  required JSON shape. The local model ran without a hosted API, but generation
  was too slow on the available laptop for the intended workflow, so it was
  dropped in favor of Gemini for model-backed batch processing. Offline mode
  remains available for deterministic runs without any model calls.
- Gemini API with `gemini-3.5-flash-lite`: generated batched drafts for the
  supplied fictional applications. In the recorded run, 189 drafts were fully
  model-generated, 6 combined model output with local corrections, and 10 used
  explicit local fallbacks after a batch response could not be parsed as JSON.

## Errors found and corrections

1. The first induction-expiry helper mishandled adding twelve months at a
   calendar boundary. A focused leap-day test failed; the helper was corrected
   to use the corresponding date in the following year, clamped to that month's
   last day.
2. A live local-model response suggested an area outside the application's
   requested areas. The validator initially stopped the run. The issue was
   identified by the error output; unrequested suggestions are now omitted and
   flagged for staff review.
3. A model paraphrased evidence instead of quoting the application text exactly.
   The exact-quote check caught this. Non-verbatim evidence is now omitted and
   flagged rather than included as evidence.
4. A live model response returned `null` for fields that must be arrays or
   booleans. Inspecting the response types revealed the mismatch; the pipeline
   now uses an explicitly labelled local fallback for malformed fields and
   flags the draft.
5. In a Gemini batch run, one batch returned content that was not parseable
   JSON. The output audit found ten `offline_fallback` drafts for that batch.
   These are labelled and flagged instead of being presented as model-written
   drafts.

## v1.0 development and verification

- Added a FastAPI review API with SQLite decision history and CSV export, plus a
  React interface for searching/filtering the queue, inspecting application
  details, rule checks and labelled AI drafts, and recording staff decisions.
- Added a labelled-sample evaluator that runs drafts twice and reports tag
  agreement/precision/recall/F1, both model and final pipeline needs-review
  metrics, disagreement reasons, run-to-run variation, and elapsed time.
- Verified the API and evaluator with the Python test suite, built the React
  production bundle with Vite, and checked the local app in a browser. The UI
  loaded 205 current applications and displayed the AI draft, staff decision
  control, and CSV export.
- The latest `output/eval.md` is a Gemini evaluation over 30 labelled samples,
  run twice after clarifying the review rubric. The model's explicit
  needs-review flag scored 96.7% accuracy, 100% precision, 75% recall, and
  85.7% F1 in both runs. The final pipeline flag scored lower (63.3% accuracy,
  23.1% precision, 75% recall, 35.3% F1) because ten otherwise-unflagged model
  drafts contained non-verbatim evidence, which the pipeline correctly omitted
  and flagged for staff attention. The model missed one labelled case (Spanish
  text, S30). Treat these as small-sample results, not a broad quality
  guarantee.
