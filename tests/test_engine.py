import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from flowpilot.engine import Workflow, load_workflow, run_workflow


class EngineTests(unittest.TestCase):
    def test_shell_step_ok(self):
        wf = Workflow("t", [{"name": "hi", "type": "shell",
                             "command": [sys.executable, "-c", "print('ok')"]}])
        results, code = run_workflow(wf)
        self.assertEqual(code, 0)
        self.assertEqual(results[0].status, "ok")
        self.assertEqual(results[0].output, "ok")

    def test_dry_run_executes_nothing(self):
        wf = Workflow("t", [{"name": "hi", "type": "shell",
                             "command": [sys.executable, "-c", "raise SystemExit(9)"]}])
        results, code = run_workflow(wf, dry_run=True)
        self.assertEqual(code, 0)
        self.assertEqual(results[0].status, "planned")

    def test_failed_step_stops_with_exit_1(self):
        wf = Workflow("t", [
            {"name": "bad", "type": "shell",
             "command": [sys.executable, "-c", "raise SystemExit(3)"]},
            {"name": "never", "type": "shell",
             "command": [sys.executable, "-c", "print('x')"]},
        ])
        results, code = run_workflow(wf)
        self.assertEqual(code, 1)
        self.assertEqual(len(results), 1)

    def test_allow_fail_continues(self):
        wf = Workflow("t", [
            {"name": "bad", "type": "shell", "allow_fail": True,
             "command": [sys.executable, "-c", "raise SystemExit(3)"]},
            {"name": "after", "type": "shell",
             "command": [sys.executable, "-c", "print('y')"]},
        ])
        results, code = run_workflow(wf)
        self.assertEqual(code, 0)
        self.assertEqual(len(results), 2)

    def test_retries_count_attempts(self):
        wf = Workflow("t", [{"name": "bad", "type": "shell", "retries": 2,
                             "command": [sys.executable, "-c", "raise SystemExit(1)"]}])
        results, _ = run_workflow(wf)
        self.assertEqual(results[0].attempts, 3)

    def test_llm_without_key_is_skipped_locally(self):
        wf = Workflow("t", [{"name": "draft", "type": "llm", "prompt": "hi {{date}}"}])
        import os
        from unittest.mock import patch
        with patch.dict(os.environ, {}, clear=True):
            results, code = run_workflow(wf)
        self.assertEqual(code, 0)
        self.assertEqual(results[0].status, "skipped")
        self.assertIn("no API key", results[0].output)

    def test_load_and_validate_rejects_unknown_type(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "w.json"
            p.write_text(json.dumps({"name": "x", "steps": [{"name": "s", "type": "nope"}]}))
            with self.assertRaises(ValueError):
                load_workflow(p)

    def test_audit_log_written_and_redacted(self):
        with tempfile.TemporaryDirectory() as td:
            audit = Path(td) / "audit.jsonl"
            wf = Workflow("t", [{"name": "hi", "type": "shell",
                                 "command": [sys.executable, "-c", "print('api_key=supersecret')"]}])
            run_workflow(wf, audit_path=audit)
            line = audit.read_text(encoding="utf-8")
            self.assertIn('"workflow": "t"', line)
            self.assertNotIn("supersecret", line)


if __name__ == "__main__":
    unittest.main()
