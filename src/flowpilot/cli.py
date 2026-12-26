"""Command-line interface: ``flowpilot run|validate|init``."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .engine import load_workflow, run_workflow
from .redact import redact

EXAMPLE = {
    "name": "hello-flow",
    "steps": [
        {"name": "date", "type": "shell",
         "command": ["python", "-c", "import datetime; print(datetime.date.today())"]},
        {"name": "draft", "type": "llm",
         "prompt": "Write a one-line stand-up update for {{date}}."},
    ],
}


def _cmd_run(args: argparse.Namespace) -> int:
    wf = load_workflow(args.file)
    results, code = run_workflow(wf, dry_run=args.dry_run, audit_path=args.audit)
    for r in results:
        print(f"[{r.status}] {r.type}/{r.name} (attempts={r.attempts})")
        if r.output:
            print("  " + redact(r.output).replace("\n", "\n  "))
        if r.error:
            print(f"  error: {redact(r.error)}", file=sys.stderr)
    print(f"workflow '{wf.name}': {'OK' if code == 0 else 'FAILED'}")
    return code


def _cmd_validate(args: argparse.Namespace) -> int:
    wf = load_workflow(args.file)
    print(f"valid: workflow '{wf.name}' with {len(wf.steps)} step(s)")
    return 0


def _cmd_init(args: argparse.Namespace) -> int:
    target = Path(args.dir) / "workflow.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(EXAMPLE, indent=2) + "\n", encoding="utf-8")
    print(f"created {target}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="flowpilot", description=__doc__)
    p.add_argument("--version", action="version", version=f"flowpilot {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    pr = sub.add_parser("run", help="run a workflow file")
    pr.add_argument("file")
    pr.add_argument("--dry-run", action="store_true", help="print the plan, execute nothing")
    pr.add_argument("--audit", default=".flowpilot/audit.jsonl",
                    help="audit JSONL path (default: .flowpilot/audit.jsonl)")
    pr.set_defaults(func=_cmd_run)

    pv = sub.add_parser("validate", help="check a workflow file without running it")
    pv.add_argument("file")
    pv.set_defaults(func=_cmd_validate)

    pi = sub.add_parser("init", help="scaffold an example workflow")
    pi.add_argument("dir", nargs="?", default=".")
    pi.set_defaults(func=_cmd_init)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return int(args.func(args))
    except (ValueError, FileNotFoundError, json.JSONDecodeError) as exc:
        print(f"error: {redact(str(exc))}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
