@echo off
REM Daily pipeline via Claude Code CLI (collect -> inbox -> agents -> social)
REM OpenCode, Codex and Cursor fallbacks remain available as
REM scripts\run_opencode_daily.py, run_codex_daily.py and run_cursor_daily.py.

cd /d C:\PV\BNP-2.0

call venv\Scripts\activate.bat
cd scripts
python run_claude_daily.py
set PIPELINE_EXIT=%ERRORLEVEL%
cd ..

exit /b %PIPELINE_EXIT%
