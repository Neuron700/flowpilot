import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from flowpilot import llm
from flowpilot.redact import redact


class RedactTests(unittest.TestCase):
    def test_redacts_assignments_and_tokens(self):
        text = "api_key=abc123 Bearer xyz789 sk-abcdefghij ghp_12345678 password=hunter2"
        out = redact(text)
        for secret in ("abc123", "xyz789", "sk-abcdefghij", "ghp_12345678", "hunter2"):
            self.assertNotIn(secret, out)
        self.assertIn("***REDACTED***", out)

    def test_empty_text_unchanged(self):
        self.assertEqual(redact(""), "")


class LlmTests(unittest.TestCase):
    def test_complete_with_fake_transport(self):
        seen = {}

        def fake_transport(url, data, headers):
            seen["url"] = url
            seen["body"] = json.loads(data)
            seen["auth"] = headers["Authorization"]
            return json.dumps({"choices": [{"message": {"content": "hello"}}]}).encode()

        with patch.dict("os.environ", {"FLOWPILOT_LLM_API_KEY": "test-key"}):
            out = llm.complete("Say hi", transport=fake_transport)
        self.assertEqual(out, "hello")
        self.assertEqual(seen["body"]["messages"][1]["content"], "Say hi")
        self.assertEqual(seen["auth"], "Bearer test-key")

    def test_complete_without_key_raises(self):
        with patch.dict("os.environ", {}, clear=True):
            with self.assertRaises(RuntimeError):
                llm.complete("hi")


if __name__ == "__main__":
    unittest.main()
