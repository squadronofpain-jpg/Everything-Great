import sqlite3
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import DB_PATH, ensure_dirs
from .security import redact_secrets


class StudioStore:
    """Persistent SQLite store for tasks, memories, cron jobs, and events."""

    def __init__(self, db_path: Optional[Path] = None) -> None:
        ensure_dirs()
        self.db_path = Path(db_path or DB_PATH)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    task_id TEXT PRIMARY KEY,
                    prompt TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    model TEXT,
                    status TEXT NOT NULL,
                    result TEXT,
                    created_at REAL NOT NULL,
                    finished_at REAL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS memories (
                    id TEXT PRIMARY KEY,
                    scope TEXT NOT NULL,
                    key TEXT NOT NULL,
                    content TEXT NOT NULL,
                    updated_at REAL NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS cron_jobs (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    interval_seconds INTEGER NOT NULL,
                    prompt TEXT NOT NULL,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    last_run_at REAL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts REAL NOT NULL,
                    level TEXT NOT NULL,
                    message TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def create_task(self, prompt: str, mode: str = "auto", model: Optional[str] = None) -> str:
        task_id = str(uuid.uuid4())
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO tasks (task_id, prompt, mode, model, status, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (task_id, redact_secrets(prompt), mode, model, "queued", time.time()),
            )
            conn.commit()
        return task_id

    def update_task(self, task_id: str, status: str, result: Optional[str] = None) -> None:
        finished = time.time() if status in ("done", "error", "cancelled") else None
        clean_result = redact_secrets(result) if result is not None else None
        with self._connect() as conn:
            conn.execute(
                "UPDATE tasks SET status = ?, result = COALESCE(?, result), finished_at = COALESCE(?, finished_at) WHERE task_id = ?",
                (status, clean_result, finished, task_id),
            )
            conn.commit()

    def list_tasks(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM tasks ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(r) for r in rows]

    def set_memory(self, scope: str, key: str, content: str) -> str:
        mid = str(uuid.uuid4())
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO memories (id, scope, key, content, updated_at) VALUES (?, ?, ?, ?, ?)",
                (mid, scope, key, redact_secrets(content), time.time()),
            )
            conn.commit()
        return mid

    def list_memories(self, scope: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            if scope:
                rows = conn.execute(
                    "SELECT * FROM memories WHERE scope = ? ORDER BY updated_at DESC", (scope,)
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM memories ORDER BY updated_at DESC").fetchall()
        return [dict(r) for r in rows]

    def upsert_cron_job(self, name: str, interval_seconds: int, prompt: str, enabled: bool = True) -> str:
        jid = str(uuid.uuid4())
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO cron_jobs (id, name, interval_seconds, prompt, enabled) VALUES (?, ?, ?, ?, ?)",
                (jid, name, max(60, int(interval_seconds)), prompt, 1 if enabled else 0),
            )
            conn.commit()
        return jid

    def list_cron_jobs(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM cron_jobs ORDER BY name ASC").fetchall()
        return [dict(r) for r in rows]

    def mark_cron_run(self, job_id: str) -> None:
        with self._connect() as conn:
            conn.execute("UPDATE cron_jobs SET last_run_at = ? WHERE id = ?", (time.time(), job_id))
            conn.commit()

    def log_event(self, level: str, message: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO events (ts, level, message) VALUES (?, ?, ?)",
                (time.time(), level, redact_secrets(message)),
            )
            conn.commit()

    def list_events(self, limit: int = 80) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM events ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(r) for r in rows]
