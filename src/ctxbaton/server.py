"""
MCP server — thin wrapper around the same logic the CLI uses.
Start with: ctxbaton serve
"""

from __future__ import annotations

import json
import os
from typing import Optional

from mcp.server.fastmcp import FastMCP

from . import db, embeddings
from .snapshots import save_snapshot, list_snapshots, get_snapshot

_project_path = os.environ.get("MEMORY_PROJECT", os.getcwd())
db.init(_project_path)

mcp = FastMCP("ctxbaton")


@mcp.tool()
def get_context() -> dict:
    """Full project context snapshot for resuming work cold."""
    from .snapshots import last_snapshot
    spec      = db.list_memories(type="spec",    limit=1)
    todos     = db.list_memories(type="todo",    status="pending",     limit=20)
    todos    += db.list_memories(type="todo",    status="in_progress", limit=20)
    handoff   = db.list_memories(type="handoff", limit=1)
    decisions = db.list_memories(type="decision", limit=5)
    snap      = last_snapshot()
    return {
        "spec":      spec[0]    if spec    else None,
        "todos":     todos,
        "handoff":   handoff[0] if handoff else None,
        "decisions": decisions,
        "snapshot":  {k: snap[k] for k in ("id","timestamp","git_hash","git_branch") if snap} if snap else None,
    }


@mcp.tool()
def replay(snapshot_id: Optional[str] = None) -> dict:
    """
    Reconstruct what happened since a snapshot — git diff, todo changes,
    memories added. Call with no args to replay from the last snapshot.
    """
    import subprocess
    from .snapshots import _read_all, _current_todos, _compute_diff

    snaps = _read_all()
    if not snaps:
        return {"error": "No snapshots found"}

    anchor = get_snapshot(snapshot_id) if snapshot_id else snaps[-1]
    if not anchor:
        return {"error": f"Snapshot {snapshot_id} not found"}

    cwd        = anchor.get("cwd", os.getcwd())
    since_hash = anchor.get("git_hash")

    git_diff = None
    if since_hash:
        try:
            r = subprocess.run(
                ["git", "diff", "--stat", f"{since_hash}..HEAD"],
                cwd=cwd, capture_output=True, text=True, timeout=10
            )
            git_diff = r.stdout.strip() if r.returncode == 0 else None
        except Exception:
            pass

    todo_diff = _compute_diff(
        anchor.get("todos_state", []),
        _current_todos(),
    )

    memories_since = [
        m for m in db.list_memories(limit=50)
        if m["created_at"] > anchor["timestamp"]
    ]

    return {
        "anchor":          {"id": anchor["id"], "timestamp": anchor["timestamp"], "git_hash": since_hash},
        "git_diff_stat":   git_diff,
        "todo_changes":    todo_diff,
        "memories_added":  memories_since,
        "snapshots_since": len([s for s in snaps if s["timestamp"] > anchor["timestamp"]]),
    }


@mcp.tool()
def search_memories(
    query: str,
    type: Optional[str] = None,
    limit: int = 20,
    threshold: float = 0.3,
) -> list[dict]:
    """Semantic search across memories."""
    candidates = db.get_memories_with_embeddings()
    if type:
        candidates = [c for c in candidates if c["type"] == type]
    return embeddings.rank_by_similarity(query, candidates, top_k=limit, threshold=threshold)


@mcp.tool()
def save_memory(
    content: str,
    type: str = "general",
    summary: Optional[str] = None,
    status: Optional[str] = None,
    tags: Optional[list[str]] = None,
    agent: Optional[str] = None,
    session_id: Optional[str] = None,
) -> dict:
    """Save a structured memory to the current project."""
    import uuid
    if type not in db.MEMORY_TYPES:
        return {"error": f"Invalid type. Must be one of: {', '.join(sorted(db.MEMORY_TYPES))}"}
    if type == "todo" and not status:
        status = "pending"
    embedding = embeddings.embed(f"{summary or ''} {content}".strip())
    return db.insert_memory(
        id=str(uuid.uuid4()), content=content, summary=summary, type=type,
        status=status, tags=tags or [], agent=agent, session_id=session_id,
        embedding=embedding,
    )


@mcp.tool()
def list_memories(
    type: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 30,
) -> list[dict]:
    """List memories with optional filters."""
    return db.list_memories(type=type, status=status, limit=limit)


@mcp.tool()
def update_todo_status(id: str, status: str) -> dict:
    """Update todo status: pending | in_progress | done"""
    if status not in db.TODO_STATUSES:
        return {"error": f"Invalid status. Must be one of: {', '.join(sorted(db.TODO_STATUSES))}"}
    return db.update_memory(id=id, status=status) or {"error": f"Memory {id} not found"}


@mcp.tool()
def delete_memory(id: str) -> dict:
    """Delete a memory by ID."""
    return {"deleted": db.delete_memory(id), "id": id}
