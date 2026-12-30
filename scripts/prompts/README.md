# Daily pipeline prompts

These are the prompts for the active daily pipeline, run as local Claude Code
CLI agents by `scripts/run_claude_daily.py`. The writing steps use
`claude-sonnet-5-6` (Claude Sonnet 5.6 through the Claude subscription) with
`high` effort; the Claude Opus comment is written by `claude-opus-5-6`.

The ChatGPT and Grok comment prompts deliberately keep their public personas.
The underlying model is Claude Sonnet, but the published discussion
continues to appear as distinct model voices.

The previous OpenCode runner (`opencode-go/deepseek-v4.1-flash`) remains
available as `scripts/run_opencode_daily.py`; it stopped in December 2026 when
the OpenCode Go subscription ended. The Codex runner (`gpt-5.6-terra`) remains available as
`scripts/run_codex_daily.py`; it stopped on 2026-09-28 when the Codex usage
limit ran out. The local Cursor SDK runner remains available as
`scripts/run_cursor_daily.py`, and the older cloud Cursor Automations are kept
under `scripts/automations/` as a further fallback.

## Why local agents instead of cloud Automations

The Automations chain kept breaking in ways the orchestrator could not
control:

- Cloud agents worked in a clone and pushed to `cursor/...` branches, so the
  next step could not see the previous step's output on `main`.
- A step that finished with nothing done looked like a success.
- Ordering depended on cron timing rather than actual completion.

Local agents run against one working copy and never touch git. The
orchestrator verifies every step on disk and commits it. A step either produces
its expected output or the run is reported as failed.

The whole day goes to `main` in one push after the last step, and the social
posts wait until the site serves the new article. Every push to `main` is a
Vercel deployment that stores a full copy of the site for the retention period,
so pushing each step separately filled the plan's Deployment Storage.

## Steps

| Step | Prompt | Runtime model | Published voice/output |
| --- | --- | --- | --- |
| `article` | `01-article.md` | `claude-sonnet-5-6` | CS+EN article, Claude Sonnet editorial voice |
| `opus` | `02-comment-opus.md` | `claude-opus-5-6` | `aiComments` → Claude Opus |
| `gpt` | `03-comment-gpt.md` | `claude-sonnet-5-6` | `aiComments` → ChatGPT persona |
| `grok` | `04-comment-grok.md` | `claude-sonnet-5-6` | `aiComments` → Grok 4.5 persona |
| `social` | `05-social.md` | `claude-sonnet-5-6` | `content/social-drafts/{date}/drafts.md` |

Model selection and permissions live in `scripts/claude_pipeline/agent_runner.py`.

## Prompt conventions

- `{date}` is replaced with the target date (`YYYY-MM-DD`) before sending.
- Every prompt has an idempotent Guard section.
- Prompts forbid git. Committing and pushing is the orchestrator's job.

## Claude Code setup

Install Claude Code CLI on Windows and sign in once with `claude auth login`.
The login expires after a while; renew it the same way.

The runner ignores user and project settings (`--restricted`), loads no MCP
servers and gives the session only the Read, Edit, Write, Glob and Grep tools.
Writes are allowed only below `content/`, and `scripts/` (including `.env`) and
`.git/` are unreadable. `CLAUDE_CODE_OAUTH_TOKEN` and `ANTHROPIC_*` credentials
from `scripts/.env` are not passed on, so they cannot override the login. Set
`BNP_CLAUDE_BIN` to use another executable.

## OpenCode setup (fallback)

Install OpenCode CLI in WSL and sign in to OpenCode Go once:

```bash
curl -fsSL https://opencode.ai/install | bash
opencode auth login
```

The runner does not depend on the user's global OpenCode configuration: it
passes `OPENCODE_CONFIG=scripts/opencode_pipeline/opencode.json`, runs with
`--pure` (no external plugins) and selects the `bnp-writer` agent and model
explicitly. That agent may only read, list, search and edit files inside the
project. Shell, web access and paths outside the project are denied, so the
"never run git" rule in the prompts is also enforced.

Install the Python dependencies on Windows:

```powershell
pip install -r scripts/requirements.txt
```

## Running

```bash
# Full pipeline for today
python scripts/run_claude_daily.py

# Re-run selected comments for a date without publishing
python scripts/run_claude_daily.py --date 2026-07-29 --skip-collect --skip-social --steps opus,gpt,grok

# Collectors only
python scripts/run_claude_daily.py --collect-only

# Preserved fallbacks
python scripts/run_opencode_daily.py
python scripts/run_codex_daily.py
python scripts/run_cursor_daily.py
```

Each step gets `--attempts` tries (default 2). A step that produces nothing is
logged, the pipeline continues, and the process exits non-zero.

## Windows / WSL deployment

The scheduled task, Python collectors and Claude Code run on Windows. The
fallback OpenCode runner invokes `/home/pavel/.opencode/bin/opencode` through `wsl.exe`, and
OpenCode edits the same checkout through `/mnt/c`.

For a different server layout, set one or more of:

- `BNP_OPENCODE_WSL_USER`
- `BNP_OPENCODE_WSL_DISTRO`
- `BNP_OPENCODE_PROJECT_ROOT`
- `BNP_OPENCODE_BIN`
