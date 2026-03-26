# ctxbaton v2

Persistent agent memory with semantic search. One DB per project, stored in
userspace — mirroring Anthropic's own convention for project-scoped files.

## Requirements

- Python 3.11+
- [uv](https://docs.astral.sh/uv/)

## Install

```bash
uv sync
```

On first use the embedding model (BAAI/bge-small-en-v1.5, ~40MB) is
downloaded to `~/.cache/fastembed/` automatically.

## Storage

Each project gets its own DB:

```
~/.ctxbaton/projects/-Users-you-dev-myproject/memories.db
```

The path mirrors the project path with `/` replaced by `-`, same convention
Claude Code uses for its own project files.

Override the project path with the `MEMORY_PROJECT` env var (defaults to cwd).

---

## Register as MCP server

The key is passing `MEMORY_PROJECT` so the server opens the right DB.

### Claude Code (CLI)

Run this from inside your project directory:

```bash
claude mcp add memory \
  --env MEMORY_PROJECT=$(pwd) \
  uv -- --directory /Users/toffe/dev/ai/graceful.ai/ctxbaton run ctxbaton
```

Or add it to `.claude/settings.json` in your project:

```json
{
  "mcpServers": {
    "memory": {
      "command": "uv",
      "args": ["--directory", "/Users/toffe/dev/ai/graceful.ai/ctxbaton", "run", "ctxbaton"],
      "env": { "MEMORY_PROJECT": "/absolute/path/to/your/project" }
    }
  }
}
```

### Claude Desktop

`~/Library/Application Support/Claude/claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "memory": {
      "command": "uv",
      "args": ["--directory", "/Users/toffe/dev/ai/graceful.ai/ctxbaton", "run", "ctxbaton"],
      "env": { "MEMORY_PROJECT": "/absolute/path/to/your/project" }
    }
  }
}
```

### OpenCode

```json
{
  "mcp": {
    "servers": {
      "memory": {
        "command": "uv",
        "args": ["--directory", "/Users/toffe/dev/ai/graceful.ai/ctxbaton", "run", "ctxbaton"],
        "env": { "MEMORY_PROJECT": "/absolute/path/to/your/project" }
      }
    }
  }
}
```

---

## Tools

| Tool | Description |
|------|-------------|
| `save_memory` | Save a memory to the current project |
| `search_memories` | Semantic search, returns results with `_score` |
| `list_memories` | List by type / status / agent / session |
| `get_context` | Full snapshot: spec + open todos + handoff + decisions |
| `update_todo_status` | Mark a todo `pending` / `in_progress` / `done` |
| `get_memory` | Fetch one memory by ID |
| `update_memory` | Edit content, summary, type, or tags |
| `delete_memory` | Delete by ID |

## Memory types

| Type | Purpose |
|------|---------|
| `spec` | Current goal or plan |
| `todo` | Task with status (pending / in_progress / done) |
| `decision` | Architecture or design choice with rationale |
| `handoff` | State snapshot when switching agents or sessions |
| `progress` | What has been completed |
| `general` | Anything else |

## Cross-agent session continuity

Pass `agent` (e.g. `"claude"`, `"opencode"`) and `session_id` when saving.
To resume in a different agent, call `get_context()` — it returns the active
spec, open todos, latest handoff, and recent decisions in one call.
