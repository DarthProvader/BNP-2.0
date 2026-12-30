"""Run BNP writing steps with Claude Code CLI.

Every step runs on Claude Sonnet 5.6, except the Claude Opus comment, which is
written by Claude Opus 5.6 itself.

Each step is a separate non-interactive ``claude -p`` run in the checked-out
repository. The session gets file tools only (no shell, no web, no MCP, no
subagents) and may write only below ``content/``. Verification, commits, and
pushes remain the orchestrator's responsibility.

The model runs on the Claude subscription of the logged-in user (``claude auth
login``). Credentials inherited from ``scripts/.env`` are removed from the
child environment, because they would silently override that login.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
from collections.abc import Callable, Sequence
from pathlib import Path

logger = logging.getLogger(__name__)

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = SCRIPTS_DIR.parent
PROMPTS_DIR = SCRIPTS_DIR / "prompts"

STEPS = ("article", "opus", "gpt", "grok", "social")
MODEL = "claude-sonnet-5-6"
# Steps that do not run on MODEL.
STEP_MODELS = {"opus": "claude-opus-5-6"}
EFFORT = "high"
TOOLS = "Read,Edit,Write,Glob,Grep"

PROMPT_FILES = {
    "article": "01-article.md",
    "opus": "02-comment-opus.md",
    "gpt": "03-comment-gpt.md",
    "grok": "04-comment-grok.md",
    "social": "05-social.md",
}

STEP_TIMEOUTS = {
    "article": 45 * 60,
    "opus": 15 * 60,
    "gpt": 15 * 60,
    "grok": 15 * 60,
    "social": 15 * 60,
}

# Any of these would take precedence over the subscription login.
CREDENTIAL_OVERRIDES = (
    "CLAUDE_CODE_OAUTH_TOKEN",
    "ANTHROPIC_API_KEY",
    "ANTHROPIC_AUTH_TOKEN",
    "ANTHROPIC_BASE_URL",
)


class StepDidNotStart(RuntimeError):
    """Claude Code could not be launched (missing CLI)."""


def load_prompt(step: str, target_date: str) -> str:
    path = PROMPTS_DIR / PROMPT_FILES[step]
    return path.read_text(encoding="utf-8").replace("{date}", target_date)


def _find_claude() -> str:
    """Return the Claude Code executable.

    npm installs a ``claude.cmd`` wrapper on Windows. The real executable is
    preferred, because killing the wrapper on timeout leaves its child running.
    """
    override = os.environ.get("BNP_CLAUDE_BIN", "").strip()
    if override:
        return override
    found = shutil.which("claude")
    if not found:
        raise StepDidNotStart("Claude Code CLI not found on PATH")
    native = (
        Path(found).parent
        / "node_modules" / "@anthropic-ai" / "claude-code" / "bin" / "claude.exe"
    )
    return str(native) if native.is_file() else found


def _permission_rule(path: Path) -> str:
    """Claude Code absolute path rule: ``C:/x`` becomes ``//c/x``."""
    posix = path.as_posix()
    if len(posix) > 1 and posix[1] == ":":
        posix = f"/{posix[0].lower()}{posix[2:]}"
    return f"/{posix}"


def build_settings() -> dict:
    """Allow edits below content/ only and keep credentials unreadable."""
    root = _permission_rule(PROJECT_ROOT)
    return {
        "permissions": {
            "allow": [f"Edit({root}/content/**)"],
            "deny": [f"Read({root}/scripts/**)", f"Read({root}/.git/**)"],
        }
    }


def model_for(step: str) -> str:
    return STEP_MODELS.get(step, MODEL)


def build_command(step: str) -> list[str]:
    """Build the deterministic non-interactive Claude Code command."""
    return [
        _find_claude(),
        "-p",
        "--model", model_for(step),
        "--effort", EFFORT,
        "--restricted",
        "--strict-mcp-config",
        "--tools", TOOLS,
        "--settings", json.dumps(build_settings()),
        "--permission-mode", "dontAsk",
        "--output-format", "text",
        "--no-session-persistence",
    ]


def build_env() -> dict[str, str]:
    return {k: v for k, v in os.environ.items() if k not in CREDENTIAL_OVERRIDES}


def _tail(text: str, limit: int = 1200) -> str:
    compact = text.strip()
    return compact[-limit:] if compact else "(no output)"


def _run_step_once(step: str, target_date: str) -> subprocess.CompletedProcess[str]:
    prompt = load_prompt(step, target_date)
    command = build_command(step)
    logger.info("step=%s model=%s effort=%s backend=claude", step, model_for(step), EFFORT)
    try:
        return subprocess.run(
            command,
            input=prompt,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            cwd=PROJECT_ROOT,
            env=build_env(),
            timeout=STEP_TIMEOUTS[step],
            check=False,
        )
    except FileNotFoundError as exc:
        raise StepDidNotStart(f"Claude Code executable not found: {command[0]}") from exc


def run_steps(
    target_date: str,
    steps: Sequence[str] = STEPS,
    *,
    verify: Callable[[str], bool] | None = None,
    after_step: Callable[[str], None] | None = None,
    attempts: int = 2,
) -> list[str]:
    """Run steps in order and return steps that produced no verified output."""
    unknown = [step for step in steps if step not in PROMPT_FILES]
    if unknown:
        raise ValueError(f"Unknown steps: {unknown}")

    unfinished: list[str] = []
    for step in steps:
        ok = False
        for attempt in range(1, attempts + 1):
            logger.info("=== step %s (attempt %d/%d) ===", step, attempt, attempts)
            try:
                result = _run_step_once(step, target_date)
            except subprocess.TimeoutExpired:
                logger.error("step=%s timed out after %ds", step, STEP_TIMEOUTS[step])
                continue

            if result.stdout.strip():
                logger.info("step=%s said: %s", step, _tail(result.stdout, 500))
            if result.returncode != 0:
                logger.error(
                    "step=%s Claude Code exited %d: %s",
                    step,
                    result.returncode,
                    _tail(result.stderr),
                )
                continue

            if verify is None or verify(step):
                ok = True
                break
            logger.warning(
                "step=%s produced no verifiable output: %s",
                step,
                _tail(result.stderr, 500),
            )

        if ok:
            if after_step is not None:
                after_step(step)
        else:
            unfinished.append(step)

    return unfinished
