import json
import os
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

MEMORY_TYPES = {"general", "spec", "todo", "decision", "handoff", "progress"}
TODO_STATUSES = {"pending", "in_progress", "done"}

_db_path: Optional[Path] = None


def path_to_safe(project_path: str) -> str:
    """Mirror Anthropic's convention: /Users/foo/bar -> -Users-foo-bar"""
    return project_path.replace("/", "-")


def resolve_db_path(project_path: str) -> Path:
    safe = path_to_safe(project_path)
    return Path.home() / ".ctxbaton" / "projects" / safe / "memories.db"


def init(project_path: str) -> None:
    global _db_path
    _db_path = resolve_db_path(project_path)
    _db_path.parent.mkdir(parents=True, exist_ok=True)
    with _connect() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS memories (
                id          TEXT PRIMARY KEY,
                content     TEXT NOT NULL,
                summary     TEXT,
                type        TEXT NOT NULL DEFAULT 'general',
                status      TEXT,
                tags        TEXT NOT NULL DEFAULT '[]',
                agent       TEXT,
                session_id  TEXT,
                embedding   TEXT,
                created_at  TEXT NOT NULL,
                updated_at  TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_type       ON memories(type);
            CREATE INDEX IF NOT EXISTS idx_status     ON memories(status);
            CREATE INDEX IF NOT EXISTS idx_agent      ON memories(agent);
            CREATE INDEX IF NOT EXISTS idx_session_id ON memories(session_id);
            CREATE INDEX IF NOT EXISTS idx_created_at ON memories(created_at DESC);
        """)


def _connect() -> sqlite3.Connection:
    if not _db_path:
        raise RuntimeError("DB not initialised — call db.init(project_path) first")
    conn = sqlite3.connect(_db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    d["tags"] = json.loads(d["tags"] or "[]")
    d.pop("embedding", None)
    return d


def insert_memory(
    id: str,
    content: str,
    summary: Optional[str] = None,
    type: str = "general",
    status: Optional[str] = None,
    tags: Optional[list[str]] = None,
    agent: Optional[str] = None,
    session_id: Optional[str] = None,
    embedding: Optional[list[float]] = None,
) -> dict[str, Any]:
    now = datetime.utcnow().isoformat()
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO memories
                (id, content, summary, type, status, tags, agent, session_id, embedding, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                id,
                content,
                summary,
                type,
                status,
                json.dumps(tags or []),
                agent,
                session_id,
                json.dumps(embedding) if embedding else None,
                now,
                now,
            ),
        )
    return get_memory(id)  # type: ignore[return-value]


def get_memory(id: str) -> Optional[dict[str, Any]]:
    with _connect() as conn:
        row = conn.execute("SELECT * FROM memories WHERE id = ?", (id,)).fetchone()
    return _row_to_dict(row) if row else None


def list_memories(
    type: Optional[str] = None,
    status: Optional[str] = None,
    tags: Optional[list[str]] = None,
    agent: Optional[str] = None,
    session_id: Optional[str] = None,
    limit: int = 30,
) -> list[dict[str, Any]]:
    conditions: list[str] = []
    params: list[Any] = []

    if type:        conditions.append("type = ?");        params.append(type)
    if status:      conditions.append("status = ?");      params.append(status)
    if agent:       conditions.append("agent = ?");       params.append(agent)
    if session_id:  conditions.append("session_id = ?");  params.append(session_id)

    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    params.append(limit)

    with _connect() as conn:
        rows = conn.execute(
            f"SELECT * FROM memories {where} ORDER BY created_at DESC LIMIT ?", params
        ).fetchall()

    results = [_row_to_dict(r) for r in rows]
    if tags:
        results = [m for m in results if all(t in m["tags"] for t in tags)]
    return results


def get_memories_with_embeddings() -> list[dict[str, Any]]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM memories WHERE embedding IS NOT NULL ORDER BY created_at DESC"
        ).fetchall()
    results = []
    for row in rows:
        d = dict(row)
        d["tags"] = json.loads(d["tags"] or "[]")
        d["embedding"] = json.loads(d["embedding"]) if d["embedding"] else None
        results.append(d)
    return results


def update_memory(
    id: str,
    content: Optional[str] = None,
    summary: Optional[str] = None,
    type: Optional[str] = None,
    status: Optional[str] = None,
    tags: Optional[list[str]] = None,
    embedding: Optional[list[float]] = None,
) -> Optional[dict[str, Any]]:
    existing = get_memory(id)
    if not existing:
        return None
    with _connect() as conn:
        current_emb = conn.execute(
            "SELECT embedding FROM memories WHERE id = ?", (id,)
        ).fetchone()["embedding"]
        conn.execute(
            """
            UPDATE memories SET
                content = ?, summary = ?, type = ?, status = ?,
                tags = ?, embedding = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                content if content is not None else existing["content"],
                summary if summary is not None else existing["summary"],
                type if type is not None else existing["type"],
                status if status is not None else existing["status"],
                json.dumps(tags) if tags is not None else json.dumps(existing["tags"]),
                json.dumps(embedding) if embedding is not None else current_emb,
                datetime.utcnow().isoformat(),
                id,
            ),
        )
    return get_memory(id)


def delete_memory(id: str) -> bool:
    with _connect() as conn:
        result = conn.execute("DELETE FROM memories WHERE id = ?", (id,))
    return result.rowcount > 0
