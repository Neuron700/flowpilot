"""Workflow loading and execution: shell / http / llm steps."""

from __future__ import annotations

import json
import subprocess
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from . import llm
from .redact import redact

STEP_TYPES = {"shell", "http", "llm"}


@dataclass
class StepResult:
    name: str
    type: str
    status: str  # ok | failed | planned | skipped
    attempts: int = 0
    output: str = ""
    error: str = ""

    def as_dict(self) -> dict:
        return {
            "step": self.name, "type": self.type, "status": self.status,
            "attempts": self.attempts, "output": redact(self.output),
            "error": redact(self.error),
            "finished_at": datetime.now(timezone.utc).isoformat(),
        }


@dataclass
class Workflow:
    name: str
    steps: list[dict] = field(default_factory=list)


def render(text: str, workflow_name: str) -> str:
    return (text.replace("{{date}}", datetime.now(timezone.utc).date().isoformat())
                .replace("{{workflow}}", workflow_name))


def load_workflow(path: str | Path) -> Workflow:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("steps"), list):
        raise ValueError("workflow must be a JSON object with a 'steps' array")
    wf = Workflow(name=str(data.get("name", Path(path).stem)), steps=data["steps"])
    validate(wf)
    return wf


def validate(wf: Workflow) -> None:
    for i, step in enumerate(wf.steps):
        if not isinstance(step, dict):
            raise ValueError(f"step {i}: must be an object")
        stype = step.get("type")
        if stype not in STEP_TYPES:
            raise ValueError(f"step {i}: unknown type {stype!r} (expected {sorted(STEP_TYPES)})")
        if not step.get("name"):
            raise ValueError(f"step {i}: missing 'name'")
        if stype == "shell" and not step.get("command"):
            raise ValueError(f"step {step['name']}: shell step needs 'command'")
        if stype == "http" and not step.get("url"):
            raise ValueError(f"step {step['name']}: http step needs 'url'")
        if stype == "llm" and not step.get("prompt"):
            raise ValueError(f"step {step['name']}: llm step needs 'prompt'")


def _run_shell(step: dict, wf_name: str) -> str:
    cmd = step["command"]
    argv = cmd if isinstance(cmd, list) else cmd.split()
    argv = [render(str(a), wf_name) for a in argv]
    timeout = float(step.get("timeout_sec", 120))
    proc = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or f"exit code {proc.returncode}")
    return (proc.stdout or "").strip()


def _run_http(step: dict, wf_name: str) -> str:
    url = render(str(step["url"]), wf_name)
    method = str(step.get("method", "GET")).upper()
    body = step.get("body")
    data = json.dumps(body).encode() if isinstance(body, (dict, list)) else (
        str(body).encode() if body is not None else None)
    req = urllib.request.Request(url, data=data, method=method,
                                 headers=dict(step.get("headers") or {}))
    with urllib.request.urlopen(req, timeout=float(step.get("timeout_sec", 30))) as resp:  # noqa: S310
        return resp.read().decode("utf-8", "replace").strip()


def _run_llm(step: dict, wf_name: str) -> str:
    prompt = render(str(step["prompt"]), wf_name)
    if llm.api_key() is None:
        # No key: render locally so the user can review before spending tokens.
        return f"[no API key configured — prompt rendered locally]\n{prompt}"
    return llm.complete(prompt, model=str(step.get("model", llm.DEFAULT_MODEL)),
                        endpoint=str(step.get("endpoint", llm.DEFAULT_ENDPOINT)))


_RUNNERS = {"shell": _run_shell, "http": _run_http, "llm": _run_llm}


def _execute_step(step: dict, wf: Workflow, dry_run: bool) -> StepResult:
    result = StepResult(name=step["name"], type=step["type"], status="planned")
    if dry_run:
        result.output = f"would run {step['type']}: {step.get('command') or step.get('url') or step.get('prompt', '')}"
        return result
    retries = max(0, int(step.get("retries", 0)))
    delay = float(step.get("retry_delay_sec", 0))
    runner = _RUNNERS[step["type"]]
    while True:
        result.attempts += 1
        try:
            result.output = runner(step, wf.name)
            result.status = "ok"
            return result
        except Exception as exc:  # noqa: BLE001 - surfaced in result/audit log
            result.error = str(exc)
            if result.attempts > retries:
                result.status = "failed"
                return result
            if delay:
                time.sleep(delay)


def run_workflow(wf: Workflow, dry_run: bool = False,
                 audit_path: str | Path | None = None) -> tuple[list[StepResult], int]:
    results: list[StepResult] = []
    audit = Path(audit_path) if audit_path else None
    if audit:
        audit.parent.mkdir(parents=True, exist_ok=True)
    exit_code = 0
    for step in wf.steps:
        result = _execute_step(step, wf, dry_run)
        results.append(result)
        if audit:
            with audit.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({**result.as_dict(), "workflow": wf.name}) + "\n")
        if result.type == "llm" and result.output.startswith("[no API key"):
            result.status = "skipped"
        if result.status == "failed" and not step.get("allow_fail"):
            exit_code = 1
            break
    return results, exit_code
