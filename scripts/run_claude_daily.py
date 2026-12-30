#!/usr/bin/env python3
"""Primary BNP daily pipeline: collectors + Claude Code CLI + social publishing.

The orchestration and verification logic is shared with the preserved Cursor
runner. Only the agent backend changes: the writing steps use Claude Sonnet
5.6 (the Claude Opus comment uses Opus 5.6) through Claude Code CLI and the
Claude subscription.
"""

from claude_pipeline import agent_runner
from run_cursor_daily import main


if __name__ == "__main__":
    main(agent_backend=agent_runner, pipeline_name="Claude")
