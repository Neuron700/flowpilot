# FlowPilot

Local-first AI automation runner for developers. Define a workflow once in
JSON, chain shell, HTTP and LLM steps, and run it with dry-run, retries,
timeouts, secret redaction and an auditable JSONL log. No dependencies —
Python 3.10+ standard library only.

> Rin**gkas (ID):** runner automation AI yang berjalan lokal. Satu file JSON
> workflow, tanpa dependensi eksternal, aman untuk dicoba dengan `--dry-run`.

## Why

AI tools are powerful but hard to repeat. FlowPilot makes an AI-assisted
task reproducible: the same steps, the same prompts, the same guardrails,
with a log you can review afterwards.

## Quick start

```bash
pip install -e .
flowpilot init my-first-flow
flowpilot run examples/hello.json --dry-run
flowpilot run examples/hello.json
```

## Workflow format

```json
{
  "name": "daily-digest",
  "steps": [
    { "name": "date", "type": "shell",
      "command": ["python", "-c", "print('ok')"] },
    { "name": "summarise", "type": "llm",
      "prompt": "Summarise today's dev activity in one line. Date: {{date}}" }
  ]
}
```

Step types: `shell`, `http`, `llm`. Common options: `timeout_sec`,
`retries`, `retry_delay_sec`, `allow_fail`.

## Safety model

- `--dry-run` prints the plan and executes nothing.
- Secrets are redacted from every log line and step output.
- The LLM step only calls the network when an API key is configured
  (`FLOWPILOT_LLM_API_KEY`, falling back to `OPENAI_API_KEY`); otherwise it
  renders the prompt locally so you can review it first.
- Every run appends one JSON object per step to the audit log
  (default `.flowpilot/audit.jsonl`).

## Daily automation (GitHub Actions)

`.github/workflows/daily-activity.yml` runs on GitHub's servers at
01:00 UTC (08:00 Asia/Jakarta) — no local machine needs to be on. Each run
executes twelve checks (test suite, workflow validation/dry-runs, compile
and packaging checks, docs review) and records one maintainer entry per
check in `activity.log` — 12 commits a day. GitHub may delay
scheduled runs under load; the entries always carry the Jakarta date.

## Development

```bash
python -m unittest discover -s tests -v
```

## License

MIT
