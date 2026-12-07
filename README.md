# Brasswork application review

The v0.1 command-line pipeline validates submissions, keeps each person's latest
application, checks makerspace rules, and drafts reviewer notes. The v1.0 app
uses FastAPI and React to let staff inspect applications, drafts, and rule
results, then record their own decisions. A person makes every decision.

## Demo

[Watch the application demo](https://drive.google.com/file/d/1NEl4QzVRJXg659cjs5i30NjWiaQEBgR7/view?usp=sharing)

## Tech stack

- **Backend:** Python 3.10+, FastAPI, and Uvicorn
- **Frontend:** React, JavaScript, and Vite
- **Decision history:** SQLite
- **Drafting:** Gemini API for model-backed drafts, with a deterministic offline
  pipeline mode
- **Configuration:** `python-dotenv` loads model settings from `.env`

## Highlights

- Validates application records, identifies repeat submissions, and performs
  makerspace rule checks in code.
- Supports fully offline processing without model calls.
- Shows staff the original application, rule results, and clearly labelled AI
  drafts; AI suggestions never make the staff decision.
- Provides separate Current, Superseded, and Rejected submission views, with
  replacement details and validation reasons.
- Records decision history separately in SQLite and exports it to CSV.
- Evaluates drafts against labelled samples, including disagreement and
  run-to-run variation reporting.

Requirements: Python 3.10+, Node.js 20.19+, and npm.

## Setup

### macOS and Linux

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cd frontend
npm ci
npm run build
cd ..
```

### Windows (PowerShell)

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Set-Location frontend
npm ci
npm run build
Set-Location ..
```

The React build is served by FastAPI. Rebuild it after changing frontend files.
The remaining command examples use the macOS/Linux virtual-environment path
`.venv/bin/python`. In Windows PowerShell, replace it with
`.\.venv\Scripts\python.exe`.

## Run offline

From the project directory:

```bash
.venv/bin/python -m brasswork.pipeline --input data --output output --offline
```

`--offline` does not read model credentials or make HTTP calls. It still writes
`rejected.csv`, `superseded.csv`, `rule_checks.csv`, and `drafts.jsonl`.

## Generate drafts with Gemini API

Gemini is the supported model-backed workflow documented for this project.
Create a Gemini API key in [Google AI Studio](https://aistudio.google.com/apikey).
The pipeline automatically loads these settings from the project-root `.env`
file:

```text
LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai
LLM_MODEL=gemini-3.5-flash-lite
LLM_API_KEY=your-gemini-api-key
```

With those values in `.env`, run the pipeline directly:

```bash
.venv/bin/python -m brasswork.pipeline --input data --output output --batch-size 10
```

Values already set in the shell take precedence over `.env`. Keep `.env`
private; it is excluded from Git.

This uses Google's hosted API, so it requires internet access and may be subject
to your account's quota and pricing. It is not `--offline`. The pipeline sends
the model the requested area IDs/names, experience, project idea, and rule-check
names/results, not the applicant's name, contact details, date of birth, or
emergency contact.
Temporary 429/5xx errors are retried with backoff. If they persist, the error
includes the provider's message; check the project's RPM, TPM, and daily request
limits in [Google AI Studio](https://aistudio.google.com/rate-limit). Model mode
defaults to batches of 10 applications per request. Try a larger chunk, for
example `--batch-size 20`, if your model handles the longer prompt and response
reliably. Smaller batches use more requests; larger batches use more tokens per
request and are more susceptible to truncation or a malformed response. The
offline mode ignores this option.
See Google's [OpenAI compatibility documentation](https://ai.google.dev/gemini-api/docs/openai)
for current supported models and API details. No local Ollama model workflow is
documented or claimed as verified here.

## Start the review app

After setup, generate the pipeline outputs using Gemini as described above, then
start the review app:

```bash
.venv/bin/python -m brasswork.webapp --input data --output output
```

Open <http://127.0.0.1:8000>. This single command starts the local FastAPI
server, API, and built React app. The app lets staff filter applications, review
the application, code-generated rules and clearly labelled AI draft, record a
decision, and see decision history. It runs locally and does not provide
authentication for network deployment. The web app reads the saved pipeline
outputs; it does not call Gemini itself. The supported model-backed workflow is
to generate those drafts with Gemini first. Offline pipeline output can also be
displayed, but those drafts are deterministic local drafts, not Gemini output.

Staff decisions are stored separately from drafts in
`output/decisions.sqlite3`. Export from the app writes `output/decisions.csv`
with each decision-history entry. These local decision files are git-ignored.

## Evaluate drafting

Offline baseline (deterministic, no network):

```bash
.venv/bin/python -m brasswork.evaluate --offline
```

For the Gemini-backed evaluation, ensure the settings above are in `.env` or
the process environment, then run:

```bash
.venv/bin/python -m brasswork.evaluate --batch-size 10
```

The script drafts the labelled samples twice and computes tag-set agreement,
tag precision/recall/F1, and needs-review metrics for both the model's explicit
flag and the final pipeline flag (which can also be raised by validation
warnings). It includes confusion counts, disagreement reasons, run-to-run
changes, and elapsed time. The report is written to `output/eval.md`; rerunning
replaces it. Model evaluation uses two passes over the labelled data and
consumes API quota.

## Outputs

- `rejected.csv`: unusable lines and reasons; line numbers start at 1.
- `superseded.csv`: earlier submissions and the latest submission replacing
  them. A matching name and contact detail is used because family members may
  share an email address.
- `rule_checks.csv`: code-generated checks. Closed or unknown areas receive
  only an `area_open` result.
- `drafts.jsonl`: one review draft per current application. Offline records use
  `"drafted_by": "offline"` and an empty model name.
- `eval.md`: metrics and disagreement details from the most recent evaluation;
  the report identifies whether it used offline drafting or the configured API.

To run tests:

```bash
.venv/bin/python -m unittest discover -v
```
