# Changelog

## Unreleased (v1.0 development)

- Added a FastAPI review API and React application with application filtering,
  rules/draft detail, staff decision history, and CSV export.
- Added a labelled-sample evaluation command that computes agreement, errors,
  run-to-run variation, and drafting latency.

## v0.1

- Added an offline command-line pipeline for validation, repeat submissions,
  rules checks, and deterministic reviewer drafts.
- Added optional OpenAI-compatible model drafting for configured local or hosted
  endpoints.
- Added configurable model request batching, defaulting to 10 applications per
  request.
- Added focused tests for malformed records, repeat applicants, time zones, rule
  checks, and offline drafts.
