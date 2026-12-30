from __future__ import annotations

import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS_DIR))

from claude_pipeline import agent_runner


class CommandTests(unittest.TestCase):
    def test_command_uses_sonnet_with_file_tools_only(self) -> None:
        with patch.dict(os.environ, {"BNP_CLAUDE_BIN": "claude"}):
            command = agent_runner.build_command("article")

        self.assertEqual(command[:2], ["claude", "-p"])
        self.assertEqual(command[command.index("--model") + 1], "claude-sonnet-5-6")
        tools = command[command.index("--tools") + 1].split(",")
        self.assertEqual(set(tools), {"Read", "Edit", "Write", "Glob", "Grep"})
        self.assertIn("--restricted", command)
        self.assertIn("--strict-mcp-config", command)
        self.assertEqual(command[command.index("--permission-mode") + 1], "dontAsk")

    def test_only_the_opus_comment_runs_on_opus(self) -> None:
        models = {step: agent_runner.model_for(step) for step in agent_runner.STEPS}

        self.assertEqual(models.pop("opus"), "claude-opus-5-6")
        self.assertEqual(set(models.values()), {"claude-sonnet-5-6"})

    def test_writes_are_limited_to_content(self) -> None:
        with patch.object(agent_runner, "PROJECT_ROOT", Path("C:/PV/BNP-2.0")):
            permissions = agent_runner.build_settings()["permissions"]

        self.assertEqual(permissions["allow"], ["Edit(//c/PV/BNP-2.0/content/**)"])
        self.assertIn("Read(//c/PV/BNP-2.0/scripts/**)", permissions["deny"])

    def test_env_credentials_do_not_override_the_login(self) -> None:
        env = {"CLAUDE_CODE_OAUTH_TOKEN": "old", "ANTHROPIC_API_KEY": "key", "KEEP": "1"}
        with patch.dict(os.environ, env, clear=True):
            self.assertEqual(agent_runner.build_env(), {"KEEP": "1"})


class RunStepsTests(unittest.TestCase):
    def test_runs_verified_steps_in_order(self) -> None:
        completed = subprocess.CompletedProcess(["claude"], 0, stdout="done", stderr="")
        published: list[str] = []
        with patch.object(agent_runner, "_run_step_once", return_value=completed):
            unfinished = agent_runner.run_steps(
                "2026-12-30",
                ["opus", "gpt", "grok"],
                verify=lambda step: True,
                after_step=published.append,
                attempts=1,
            )
        self.assertEqual(unfinished, [])
        self.assertEqual(published, ["opus", "gpt", "grok"])

    def test_failed_step_is_reported_unfinished(self) -> None:
        failed = subprocess.CompletedProcess(["claude"], 1, stdout="limit", stderr="")
        with patch.object(agent_runner, "_run_step_once", return_value=failed):
            unfinished = agent_runner.run_steps("2026-12-30", ["social"], attempts=2)
        self.assertEqual(unfinished, ["social"])


if __name__ == "__main__":
    unittest.main()
