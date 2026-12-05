# Brasswork application review

The v0.1 command-line pipeline validates submissions, keeps each person's latest
application, checks makerspace rules, and drafts reviewer notes. The v1.0 app
uses FastAPI and React to let staff inspect applications, drafts, and rule
results, then record their own decisions. A person makes every decision.

Requirements: Python 3.10+, Node.js 20.19+, and npm.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cd frontend
npm ci
npm run build
cd ..
```

The React build is served by FastAPI. Rebuild it after changing frontend files.

## Run offline

From the project directory:

```bash
python -m brasswork.pipeline --input data --output output --offline
```

`--offline` does not read model credentials or make HTTP calls. It still writes
`rejected.csv`, `superseded.csv`, `rule_checks.csv`, and `drafts.jsonl`.

## Run with an OpenAI-compatible model

Set all three environment variables before omitting `--offline`:

```bash
export LLM_BASE_URL="http://127.0.0.1:11434/v1"
export LLM_MODEL="gemma3:4b"
export LLM_API_KEY="ollama"
python -m brasswork.pipeline --input data --output output --batch-size 10
```

This example uses Ollama on the same computer. It does not need an internet
connection when the model is already installed. This model mode makes a
loopback HTTP call to Ollama; `--offline` is stricter and makes no network call.
Use `.env.example` as a reference for the variable names when configuring a
compatible provider; the script does not automatically load a `.env` file.
Never put real credentials in the repository.

### Use Gemini API instead

Create a Gemini API key in [Google AI Studio](https://aistudio.google.com/apikey).
In your terminal, enter the key without echoing it or saving it to shell history:

```bash
read -rsp "Gemini API key: " LLM_API_KEY
echo
export LLM_API_KEY
export LLM_BASE_URL="https://generativelanguage.googleapis.com/v1beta/openai"
export LLM_MODEL="gemini-3.5-flash-lite"
python -m brasswork.pipeline --input data --output output --batch-size 10
```

This uses Google's hosted API, so it requires internet access and may be subject
to your account's quota and pricing. It is not `--offline`; only the Ollama
example above runs the model on your laptop. The pipeline sends the model the
requested area IDs/names, experience, project idea, and rule-check names/results,
not the applicant's name, contact details, date of birth, or emergency contact.
Temporary 429/5xx errors are retried with backoff. If they persist, the error
includes the provider's message; check the project's RPM, TPM, and daily request
limits in [Google AI Studio](https://aistudio.google.com/rate-limit). Model mode
defaults to batches of 10 applications per request. Try a larger chunk, for
example `--batch-size 20`, if your model handles the longer prompt and response
reliably. Smaller batches use more requests; larger batches use more tokens per
request and are more susceptible to truncation or a malformed response. The
offline mode ignores this option.
See Google's [OpenAI compatibility documentation](https://ai.google.dev/gemini-api/docs/openai)
for current supported models and API details.

## Start the review app

After setup and after generating the pipeline outputs:

```bash
.venv/bin/python -m brasswork.webapp --input data --output output
```

Open <http://127.0.0.1:8000>. This single command starts the local FastAPI
server, API, and built React app. The app lets staff filter applications, review
the application, code-generated rules and clearly labelled AI draft, record a
decision, and see decision history. It runs locally and does not provide
authentication for network deployment.

Staff decisions are stored separately from drafts in
`output/decisions.sqlite3`. Export from the app writes `output/decisions.csv`
with each decision-history entry. These local decision files are git-ignored.

## Evaluate drafting

Offline baseline (deterministic, no network):

```bash
.venv/bin/python -m brasswork.evaluate --offline
```

With the configured model, omit `--offline` after exporting `LLM_BASE_URL`,
`LLM_MODEL`, and `LLM_API_KEY`:

```bash
.venv/bin/python -m brasswork.evaluate --batch-size 10
```

The script drafts the labelled samples twice and computes tag-set agreement,
tag precision/recall/F1, needs-review accuracy and confusion counts, mismatched
sample IDs, run-to-run changes, and elapsed time. It writes the computed report
to `output/eval.md`; rerunning replaces that report. Model evaluation uses two
passes over the labelled data and consumes API quota.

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
