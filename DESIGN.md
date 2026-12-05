# Design (v0.1)

The command-line pipeline is implemented with Python's standard library. It
validates records independently, reports invalid lines, resolves repeat
submissions, calculates rule checks in code, and writes reviewer drafts. Rule
checks use the export date in `areas.json`; opening hours are compared after
converting the applicant's weekly availability and area slots to UTC.

In `--offline` mode, the draft is generated locally from project text, requested
areas, and the code-generated rule results. A small keyword classifier supplies
allowed tags. It sends nothing to any model and makes no network calls.

When configured for model mode, the prompt contains only a temporary request ID,
requested area IDs and names, experience, project idea, and check names/results.
It excludes application IDs, names, email addresses, phone numbers, date of
birth, guardian details, and emergency contacts. Ten applications are sent per
request by default; `--batch-size` can tune the chunk size. The model returns a
draft array, and the pipeline maps each entry back by temporary request ID.
Model suggestions are constrained to requested areas; evidence must be an exact
quote from the supplied free text. Invalid suggestions and non-verbatim evidence
are omitted and flagged for staff review. Missing model drafts receive an
explicitly labelled local fallback. `LLM_BASE_URL`, `LLM_MODEL`, and
`LLM_API_KEY` configure the OpenAI-compatible endpoint. Missing or malformed
optional draft fields are filled from the local draft where possible, labelled
`llm+offline`, and flagged for staff review.

The pipeline never accepts, books, or declines an applicant. It does not perform
capacity allocation or resolve ambiguous/missing source data automatically;
unclear checks are surfaced for staff review. Shared-contact identity matching
uses both applicant name and a matching email or phone; changed names or all-new
contact details cannot be reliably linked from these input fields alone.

The FastAPI + React review app, decision history, and evaluation script are
planned after this offline pipeline milestone.
