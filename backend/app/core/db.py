import json
import sqlite3
import threading
from pathlib import Path
from typing import Any

from app.core.config import settings


class Database:
    def __init__(self, db_path: str):
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.lock = threading.Lock()

    def init_db(self) -> None:
        with self.lock:
            cur = self.conn.cursor()
            cur.executescript(
                """
                CREATE TABLE IF NOT EXISTS projects (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    repo_path TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'created',
                    total_files INTEGER NOT NULL DEFAULT 0,
                    total_chunks INTEGER NOT NULL DEFAULT 0,
                    user_selected_language TEXT,
                    user_selected_framework TEXT,
                    user_selected_architecture TEXT,
                    detected_primary_language TEXT,
                    detected_framework TEXT,
                    detected_architecture TEXT,
                    detection_confidence REAL,
                    detected_stack_details TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL DEFAULT (datetime('now')),
                    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
                );

                CREATE TABLE IF NOT EXISTS source_files (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_id INTEGER NOT NULL,
                    path TEXT NOT NULL,
                    language TEXT NOT NULL,
                    size_bytes INTEGER NOT NULL,
                    parse_status TEXT NOT NULL,
                    parse_error TEXT,
                    UNIQUE(project_id, path),
                    FOREIGN KEY(project_id) REFERENCES projects(id)
                );

                CREATE TABLE IF NOT EXISTS chunks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_id INTEGER NOT NULL,
                    file_id INTEGER NOT NULL,
                    language TEXT NOT NULL,
                    symbol_name TEXT,
                    symbol_type TEXT NOT NULL,
                    chunk_type TEXT NOT NULL,
                    start_line INTEGER NOT NULL,
                    end_line INTEGER NOT NULL,
                    token_count INTEGER NOT NULL,
                    content TEXT NOT NULL,
                    content_hash TEXT NOT NULL,
                    vector_id INTEGER,
                    FOREIGN KEY(project_id) REFERENCES projects(id),
                    FOREIGN KEY(file_id) REFERENCES source_files(id)
                );

                CREATE TABLE IF NOT EXISTS summaries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_id INTEGER NOT NULL,
                    file_id INTEGER,
                    chunk_id INTEGER,
                    type TEXT NOT NULL,
                    title TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    metadata TEXT NOT NULL DEFAULT '{}',
                    FOREIGN KEY(project_id) REFERENCES projects(id),
                    FOREIGN KEY(file_id) REFERENCES source_files(id),
                    FOREIGN KEY(chunk_id) REFERENCES chunks(id)
                );
                """
            )
            self._migrate_projects_schema(cur)
            self.conn.commit()

    def _migrate_projects_schema(self, cur: sqlite3.Cursor) -> None:
        cur.execute("PRAGMA table_info(projects)")
        rows = cur.fetchall()
        existing_cols = {row["name"] for row in rows}

        migrations = {
            "user_selected_language": "TEXT",
            "user_selected_framework": "TEXT",
            "user_selected_architecture": "TEXT",
            "detected_primary_language": "TEXT",
            "detected_framework": "TEXT",
            "detected_architecture": "TEXT",
            "detection_confidence": "REAL",
            "detected_stack_details": "TEXT NOT NULL DEFAULT '{}'",
        }

        for col, col_type in migrations.items():
            if col not in existing_cols:
                cur.execute(f"ALTER TABLE projects ADD COLUMN {col} {col_type}")

    def _row_to_dict(self, row: sqlite3.Row | None) -> dict[str, Any] | None:
        if row is None:
            return None
        return {k: row[k] for k in row.keys()}

    def create_project(
        self,
        name: str,
        description: str,
        repo_path: str,
        user_selected_language: str | None = None,
        user_selected_framework: str | None = None,
        user_selected_architecture: str | None = None,
    ) -> dict[str, Any]:
        with self.lock:
            cur = self.conn.cursor()
            cur.execute(
                """
                INSERT INTO projects (
                    name,
                    description,
                    repo_path,
                    status,
                    user_selected_language,
                    user_selected_framework,
                    user_selected_architecture
                )
                VALUES (?, ?, ?, 'created', ?, ?, ?)
                """,
                (
                    name,
                    description,
                    repo_path,
                    user_selected_language,
                    user_selected_framework,
                    user_selected_architecture,
                ),
            )
            project_id = cur.lastrowid
            self.conn.commit()
            cur.execute("SELECT * FROM projects WHERE id = ?", (project_id,))
            row = cur.fetchone()
            return self._project_row_to_dict(row)

    def _project_row_to_dict(self, row: sqlite3.Row | None) -> dict[str, Any] | None:
        data = self._row_to_dict(row)
        if data is None:
            return None
        raw_details = data.get("detected_stack_details")
        if isinstance(raw_details, str):
            try:
                data["detected_stack_details"] = json.loads(raw_details or "{}")
            except json.JSONDecodeError:
                data["detected_stack_details"] = {}
        elif raw_details is None:
            data["detected_stack_details"] = {}
        return data

    def update_project(self, project_id: int, **kwargs: Any) -> None:
        if not kwargs:
            return
        cols = []
        vals = []
        for key, val in kwargs.items():
            cols.append(f"{key} = ?")
            if key == "detected_stack_details" and isinstance(val, dict):
                vals.append(json.dumps(val, ensure_ascii=True))
            else:
                vals.append(val)
        cols.append("updated_at = datetime('now')")
        vals.append(project_id)
        query = f"UPDATE projects SET {', '.join(cols)} WHERE id = ?"
        with self.lock:
            cur = self.conn.cursor()
            cur.execute(query, vals)
            self.conn.commit()

    def get_project(self, project_id: int) -> dict[str, Any] | None:
        with self.lock:
            cur = self.conn.cursor()
            cur.execute("SELECT * FROM projects WHERE id = ?", (project_id,))
            row = cur.fetchone()
            return self._project_row_to_dict(row)

    def list_source_files(self, project_id: int) -> list[dict[str, Any]]:
        with self.lock:
            cur = self.conn.cursor()
            cur.execute(
                """
                SELECT *
                FROM source_files
                WHERE project_id = ?
                ORDER BY path ASC, id ASC
                """,
                (project_id,),
            )
            rows = cur.fetchall()
            return [self._row_to_dict(row) for row in rows]

    def get_source_file(self, project_id: int, file_id: int) -> dict[str, Any] | None:
        with self.lock:
            cur = self.conn.cursor()
            cur.execute(
                """
                SELECT *
                FROM source_files
                WHERE project_id = ? AND id = ?
                """,
                (project_id, file_id),
            )
            row = cur.fetchone()
            return self._row_to_dict(row)

    def list_projects(self) -> list[dict[str, Any]]:
        with self.lock:
            cur = self.conn.cursor()
            cur.execute("SELECT * FROM projects ORDER BY id DESC")
            rows = cur.fetchall()
            return [self._project_row_to_dict(row) for row in rows]

    def clear_project_ingestion(self, project_id: int) -> None:
        """
        Clear all ingestion-related data for a project (source files, chunks, summaries).
        Used before reindexing to ensure a clean state.
        """
        with self.lock:
            cur = self.conn.cursor()
            cur.execute("DELETE FROM summaries WHERE project_id = ?", (project_id,))
            cur.execute("DELETE FROM chunks WHERE project_id = ?", (project_id,))
            cur.execute("DELETE FROM source_files WHERE project_id = ?", (project_id,))
            cur.execute(
                "UPDATE projects SET total_files = 0, total_chunks = 0, updated_at = datetime('now') WHERE id = ?",
                (project_id,),
            )
            self.conn.commit()

    def upsert_source_file(
        self,
        project_id: int,
        path: str,
        language: str,
        size_bytes: int,
        parse_status: str,
        parse_error: str | None = None,
    ) -> int:
        with self.lock:
            cur = self.conn.cursor()
            cur.execute(
                """
                INSERT INTO source_files(project_id, path, language, size_bytes, parse_status, parse_error)
                VALUES(?, ?, ?, ?, ?, ?)
                ON CONFLICT(project_id, path)
                DO UPDATE SET
                    language=excluded.language,
                    size_bytes=excluded.size_bytes,
                    parse_status=excluded.parse_status,
                    parse_error=excluded.parse_error
                """,
                (project_id, path, language, size_bytes, parse_status, parse_error),
            )
            if cur.lastrowid:
                file_id = cur.lastrowid
            else:
                cur.execute(
                    "SELECT id FROM source_files WHERE project_id = ? AND path = ?",
                    (project_id, path),
                )
                file_id = cur.fetchone()["id"]
            self.conn.commit()
            return int(file_id)

    def insert_chunk(self, chunk: dict[str, Any]) -> int:
        with self.lock:
            cur = self.conn.cursor()
            cur.execute(
                """
                INSERT INTO chunks(
                    project_id, file_id, language, symbol_name, symbol_type,
                    chunk_type, start_line, end_line, token_count,
                    content, content_hash, vector_id
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    chunk["project_id"],
                    chunk["file_id"],
                    chunk["language"],
                    chunk.get("symbol_name"),
                    chunk["symbol_type"],
                    chunk["chunk_type"],
                    chunk["start_line"],
                    chunk["end_line"],
                    chunk["token_count"],
                    chunk["content"],
                    chunk["content_hash"],
                    chunk.get("vector_id"),
                ),
            )
            chunk_id = cur.lastrowid
            self.conn.commit()
            return int(chunk_id)

    def update_chunk_vector_id(self, chunk_id: int, vector_id: int) -> None:
        with self.lock:
            cur = self.conn.cursor()
            cur.execute("UPDATE chunks SET vector_id = ? WHERE id = ?", (vector_id, chunk_id))
            self.conn.commit()

    def update_project_totals(self, project_id: int) -> None:
        with self.lock:
            cur = self.conn.cursor()
            cur.execute("SELECT COUNT(*) AS c FROM source_files WHERE project_id = ?", (project_id,))
            total_files = cur.fetchone()["c"]
            cur.execute("SELECT COUNT(*) AS c FROM chunks WHERE project_id = ?", (project_id,))
            total_chunks = cur.fetchone()["c"]
            cur.execute(
                """
                UPDATE projects
                SET total_files = ?, total_chunks = ?, updated_at = datetime('now')
                WHERE id = ?
                """,
                (total_files, total_chunks, project_id),
            )
            self.conn.commit()

    def get_chunks_with_file(self, chunk_ids: list[int]) -> list[dict[str, Any]]:
        if not chunk_ids:
            return []
        placeholders = ",".join(["?"] * len(chunk_ids))
        query = f"""
            SELECT
                c.*, sf.path AS file_path
            FROM chunks c
            JOIN source_files sf ON sf.id = c.file_id
            WHERE c.id IN ({placeholders})
        """
        with self.lock:
            cur = self.conn.cursor()
            cur.execute(query, chunk_ids)
            rows = cur.fetchall()
            return [self._row_to_dict(row) for row in rows]

    def get_project_chunks_by_path_patterns(
        self,
        project_id: int,
        patterns: list[str],
        limit: int = 24,
    ) -> list[dict[str, Any]]:
        if not patterns:
            return []

        like_clauses = " OR ".join(["LOWER(sf.path) LIKE ?" for _ in patterns])
        query = f"""
            SELECT
                c.*, sf.path AS file_path
            FROM chunks c
            JOIN source_files sf ON sf.id = c.file_id
            WHERE c.project_id = ?
              AND ({like_clauses})
            ORDER BY c.id ASC
            LIMIT ?
        """
        values = [project_id, *[f"%{p.lower()}%" for p in patterns], limit]
        with self.lock:
            cur = self.conn.cursor()
            cur.execute(query, values)
            rows = cur.fetchall()
            return [self._row_to_dict(row) for row in rows]

    def get_file_chunks(self, project_id: int, file_id: int) -> list[dict[str, Any]]:
        with self.lock:
            cur = self.conn.cursor()
            cur.execute(
                """
                SELECT *
                FROM chunks
                WHERE project_id = ? AND file_id = ?
                ORDER BY id ASC
                """,
                (project_id, file_id),
            )
            rows = cur.fetchall()
            return [self._row_to_dict(row) for row in rows]

    def insert_summary(
        self,
        project_id: int,
        summary_type: str,
        title: str,
        summary: str,
        metadata: dict[str, Any] | None = None,
        file_id: int | None = None,
        chunk_id: int | None = None,
    ) -> int:
        with self.lock:
            cur = self.conn.cursor()
            cur.execute(
                """
                INSERT INTO summaries(project_id, file_id, chunk_id, type, title, summary, metadata)
                VALUES(?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    project_id,
                    file_id,
                    chunk_id,
                    summary_type,
                    title,
                    summary,
                    json.dumps(metadata or {}, ensure_ascii=True),
                ),
            )
            summary_id = cur.lastrowid
            self.conn.commit()
            return int(summary_id)

    def get_file_summary(self, project_id: int, file_id: int) -> dict[str, Any] | None:
        with self.lock:
            cur = self.conn.cursor()
            cur.execute(
                """
                SELECT *
                FROM summaries
                WHERE project_id = ? AND file_id = ? AND type = 'file'
                ORDER BY id ASC
                LIMIT 1
                """,
                (project_id, file_id),
            )
            row = cur.fetchone()
            if row is None:
                return None
            data = self._row_to_dict(row)
            data["metadata"] = json.loads(data.get("metadata") or "{}")
            return data

    def upsert_file_summary(
        self,
        project_id: int,
        file_id: int,
        title: str,
        summary: str,
        metadata: dict[str, Any] | None = None,
    ) -> int:
        existing = self.get_file_summary(project_id, file_id)
        if existing:
            with self.lock:
                cur = self.conn.cursor()
                cur.execute(
                    """
                    UPDATE summaries
                    SET title = ?, summary = ?, metadata = ?
                    WHERE id = ?
                    """,
                    (title, summary, json.dumps(metadata or {}, ensure_ascii=True), existing["id"]),
                )
                self.conn.commit()
                return int(existing["id"])

        return self.insert_summary(
            project_id=project_id,
            summary_type="file",
            title=title,
            summary=summary,
            metadata=metadata or {},
            file_id=file_id,
        )

    def list_summaries(self, project_id: int) -> list[dict[str, Any]]:
        with self.lock:
            cur = self.conn.cursor()
            cur.execute("SELECT * FROM summaries WHERE project_id = ? ORDER BY id ASC", (project_id,))
            rows = cur.fetchall()
            result: list[dict[str, Any]] = []
            for row in rows:
                data = self._row_to_dict(row)
                data["metadata"] = json.loads(data.get("metadata") or "{}")
                result.append(data)
            return result


db = Database(settings.sqlite_path)
db.init_db()
