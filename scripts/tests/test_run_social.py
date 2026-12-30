from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS_DIR))

import run_social

DATE = "2026-12-30"


class PlatformSwitchTests(unittest.TestCase):
    def publish(self, platforms: dict) -> tuple[int, list[str], dict]:
        """Run with a fake publisher; return exit code, scripts called and the audit log."""
        called: list[str] = []

        def fake_publish(script, drafts, dry_run, *, extra_args=None):
            called.append(script)
            return "https://example.test/post"

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            day = root / DATE
            day.mkdir()
            (day / "drafts.md").write_text("## X\na\n## LinkedIn\nb\n", encoding="utf-8")
            with (
                patch.object(run_social, "PROJECT_ROOT", root),
                patch.object(run_social, "SOCIAL_DRAFTS_DIR", root),
                patch.object(run_social, "_publish", fake_publish),
                patch.object(run_social, "load_config", lambda: {"social": {"platforms": platforms}}),
            ):
                code = run_social.run(DATE)
            return code, called, json.loads((day / "published.json").read_text(encoding="utf-8"))

    def test_disabled_x_is_neither_posted_nor_reported_as_failed(self) -> None:
        code, called, audit = self.publish({"twitter": {"enabled": False}, "linkedin": {"enabled": True}})
        self.assertEqual((code, called, audit["failed"]), (0, ["post_linkedin.py"], []))

    def test_missing_switch_means_on(self) -> None:
        _, called, _ = self.publish({})
        self.assertEqual(called, ["post_twitter.py", "post_linkedin.py"])


if __name__ == "__main__":
    unittest.main()
