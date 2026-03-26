#!/bin/bash
# ctxbaton Stop hook
# Fires after every Claude turn. Saves a snapshot: git hash, todo diff, transcript path.
# No tokens required. Runs in milliseconds.
#
# Claude Code passes hook data as JSON on stdin:
#   { "session_id": "...", "cwd": "...", "transcript_path": "...", "hook_event_name": "Stop" }

set -euo pipefail

# Find ctxbaton — prefer project venv, fall back to PATH
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
VENV_BIN="$PROJECT_DIR/.venv/bin/ctxbaton"

if [ -x "$VENV_BIN" ]; then
  MCP_MEMORY="$VENV_BIN"
elif command -v ctxbaton &>/dev/null; then
  MCP_MEMORY="ctxbaton"
elif command -v uvx &>/dev/null; then
  MCP_MEMORY="uvx --from $PROJECT_DIR ctxbaton"
else
  echo '{"error": "ctxbaton not found"}' >&2
  exit 0  # don't block Claude on failure
fi

# Read stdin (hook JSON) and pipe to snapshot save
# MEMORY_PROJECT tells the CLI which DB to use
INPUT=$(cat)
CWD=$(echo "$INPUT" | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('cwd',''))" 2>/dev/null || echo "")
export MEMORY_PROJECT="${CWD:-$(pwd)}"

echo "$INPUT" | $MCP_MEMORY snapshot save 2>/dev/null || true

# Always exit 0 — never block Claude
exit 0
