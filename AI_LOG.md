# AI log

## Tools used

- Copilot SDK in VS Code: inspected the supplied task/data formats and helped
  implement the pipeline, tests, and project documentation. Changes were checked
  against the input files and with the test suite.
- Ollama with `gemma3:4b`: tested one local model draft against the application's
  required JSON shape.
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
