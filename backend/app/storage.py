from __future__ import annotations

import json
import hashlib
import os
import re
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "supply_demand.sqlite3"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso_now() -> str:
    return utc_now().isoformat()


def _json_default(value: Any) -> str:
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


def dumps(value: Any) -> str:
    return json.dumps(value, default=_json_default, separators=(",", ":"))


def loads(value: str | None, default: Any) -> Any:
    if not value:
        return default
    return json.loads(value)


class Storage:
    def __init__(self, db_path: str | Path | None = None) -> None:
        configured_path = db_path or os.getenv("SUPPLY_DEMAND_DB_PATH")
        self.db_path = Path(configured_path) if configured_path else DEFAULT_DB_PATH
        self._lock = threading.Lock()

    def initialize(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    request_json TEXT NOT NULL,
                    progress_json TEXT NOT NULL DEFAULT '{}',
                    error TEXT,
                    analysis_id TEXT
                );

                CREATE TABLE IF NOT EXISTS analyses (
                    id TEXT PRIMARY KEY,
                    job_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    title TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    request_json TEXT NOT NULL,
                    data_json TEXT NOT NULL,
                    FOREIGN KEY(job_id) REFERENCES jobs(id)
                );

                CREATE TABLE IF NOT EXISTS agent_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    agent TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    message TEXT NOT NULL,
                    payload_json TEXT,
                    FOREIGN KEY(job_id) REFERENCES jobs(id)
                );

                CREATE TABLE IF NOT EXISTS thesis_watches (
                    id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    name TEXT NOT NULL,
                    active INTEGER NOT NULL DEFAULT 1,
                    cadence TEXT NOT NULL,
                    config_json TEXT NOT NULL,
                    last_run_at TEXT,
                    last_analysis_id TEXT
                );

                CREATE TABLE IF NOT EXISTS alerts (
                    id TEXT PRIMARY KEY,
                    watch_id TEXT,
                    analysis_id TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'open',
                    category TEXT NOT NULL,
                    entity_name TEXT NOT NULL,
                    title TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    why TEXT NOT NULL,
                    score INTEGER NOT NULL,
                    fingerprint TEXT NOT NULL UNIQUE,
                    evidence_json TEXT NOT NULL DEFAULT '[]',
                    payload_json TEXT NOT NULL DEFAULT '{}',
                    FOREIGN KEY(watch_id) REFERENCES thesis_watches(id),
                    FOREIGN KEY(analysis_id) REFERENCES analyses(id)
                );

                CREATE TABLE IF NOT EXISTS source_events (
                    id TEXT PRIMARY KEY,
                    watch_id TEXT,
                    analysis_id TEXT,
                    created_at TEXT NOT NULL,
                    occurred_at TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    source TEXT NOT NULL,
                    source_url TEXT,
                    title TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    score INTEGER NOT NULL,
                    fingerprint TEXT NOT NULL UNIQUE,
                    entities_json TEXT NOT NULL DEFAULT '[]',
                    relationships_json TEXT NOT NULL DEFAULT '[]',
                    interpretation_json TEXT NOT NULL DEFAULT '{}',
                    evidence_json TEXT NOT NULL DEFAULT '[]',
                    FOREIGN KEY(watch_id) REFERENCES thesis_watches(id),
                    FOREIGN KEY(analysis_id) REFERENCES analyses(id)
                );

                CREATE TABLE IF NOT EXISTS decisions (
                    id TEXT PRIMARY KEY,
                    entity_name TEXT NOT NULL,
                    entity_type TEXT NOT NULL,
                    status TEXT NOT NULL,
                    conviction INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    current_version INTEGER NOT NULL DEFAULT 1,
                    latest_analysis_id TEXT,
                    latest_alert_id TEXT
                );

                CREATE TABLE IF NOT EXISTS decision_versions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    decision_id TEXT NOT NULL,
                    version_number INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    status TEXT NOT NULL,
                    conviction INTEGER NOT NULL,
                    recommendation TEXT NOT NULL,
                    thesis TEXT NOT NULL,
                    rationale TEXT NOT NULL,
                    next_action TEXT NOT NULL,
                    note TEXT,
                    evidence_json TEXT NOT NULL DEFAULT '[]',
                    risks_json TEXT NOT NULL DEFAULT '[]',
                    people_json TEXT NOT NULL DEFAULT '[]',
                    source_json TEXT NOT NULL DEFAULT '{}',
                    FOREIGN KEY(decision_id) REFERENCES decisions(id),
                    UNIQUE(decision_id, version_number)
                );

                CREATE TABLE IF NOT EXISTS app_config (
                    key TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    config_json TEXT NOT NULL DEFAULT '{}'
                );

                CREATE TABLE IF NOT EXISTS canvas_entity_versions (
                    id TEXT PRIMARY KEY,
                    canvas_id TEXT NOT NULL,
                    version_number INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    analysis_id TEXT,
                    job_id TEXT,
                    kind TEXT NOT NULL,
                    entity_count INTEGER NOT NULL,
                    edge_count INTEGER NOT NULL,
                    checksum TEXT NOT NULL,
                    entities_json TEXT NOT NULL DEFAULT '[]',
                    edges_json TEXT NOT NULL DEFAULT '[]',
                    metadata_json TEXT NOT NULL DEFAULT '{}',
                    FOREIGN KEY(analysis_id) REFERENCES analyses(id),
                    FOREIGN KEY(job_id) REFERENCES jobs(id),
                    UNIQUE(canvas_id, version_number)
                );

                CREATE TABLE IF NOT EXISTS entity_feedback (
                    id TEXT PRIMARY KEY,
                    canvas_id TEXT NOT NULL,
                    entity_id TEXT NOT NULL,
                    entity_type TEXT NOT NULL,
                    entity_label TEXT NOT NULL,
                    sentiment TEXT NOT NULL,
                    note TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    analysis_id TEXT,
                    source_json TEXT NOT NULL DEFAULT '{}',
                    FOREIGN KEY(analysis_id) REFERENCES analyses(id),
                    UNIQUE(canvas_id, entity_id)
                );

                CREATE INDEX IF NOT EXISTS idx_jobs_created_at ON jobs(created_at DESC);
                CREATE INDEX IF NOT EXISTS idx_events_job_id ON agent_events(job_id, id);
                CREATE INDEX IF NOT EXISTS idx_analyses_created_at ON analyses(created_at DESC);
                CREATE INDEX IF NOT EXISTS idx_watches_updated_at ON thesis_watches(updated_at DESC);
                CREATE INDEX IF NOT EXISTS idx_alerts_created_at ON alerts(created_at DESC);
                CREATE INDEX IF NOT EXISTS idx_alerts_status ON alerts(status, created_at DESC);
                CREATE INDEX IF NOT EXISTS idx_source_events_created_at ON source_events(created_at DESC);
                CREATE INDEX IF NOT EXISTS idx_source_events_watch ON source_events(watch_id, created_at DESC);
                CREATE INDEX IF NOT EXISTS idx_decisions_updated_at ON decisions(updated_at DESC);
                CREATE INDEX IF NOT EXISTS idx_decision_versions_decision ON decision_versions(decision_id, version_number DESC);
                CREATE INDEX IF NOT EXISTS idx_app_config_updated_at ON app_config(updated_at DESC);
                CREATE INDEX IF NOT EXISTS idx_canvas_entity_versions_canvas ON canvas_entity_versions(canvas_id, version_number DESC);
                CREATE INDEX IF NOT EXISTS idx_canvas_entity_versions_analysis ON canvas_entity_versions(analysis_id);
                CREATE INDEX IF NOT EXISTS idx_entity_feedback_canvas ON entity_feedback(canvas_id, updated_at DESC);
                CREATE INDEX IF NOT EXISTS idx_entity_feedback_sentiment ON entity_feedback(sentiment, updated_at DESC);
                """
            )

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, check_same_thread=False, timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout = 15000")
        return conn

    def create_job(self, request: dict[str, Any]) -> dict[str, Any]:
        job_id = f"job_{uuid.uuid4().hex[:12]}"
        timestamp = iso_now()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO jobs (id, status, created_at, updated_at, request_json, progress_json)
                VALUES (?, 'queued', ?, ?, ?, '{}')
                """,
                (job_id, timestamp, timestamp, dumps(request)),
            )
        self.add_event(job_id, "orchestrator", "queued", "Analysis queued.", {"request": request})
        return self.get_job(job_id) or {}

    def update_job(
        self,
        job_id: str,
        *,
        status: str | None = None,
        progress: dict[str, Any] | None = None,
        error: str | None = None,
        analysis_id: str | None = None,
    ) -> None:
        fields: list[str] = ["updated_at = ?"]
        values: list[Any] = [iso_now()]

        if status is not None:
            fields.append("status = ?")
            values.append(status)
        if progress is not None:
            fields.append("progress_json = ?")
            values.append(dumps(progress))
        if error is not None:
            fields.append("error = ?")
            values.append(error)
        if analysis_id is not None:
            fields.append("analysis_id = ?")
            values.append(analysis_id)

        values.append(job_id)
        with self._lock, self._connect() as conn:
            conn.execute(f"UPDATE jobs SET {', '.join(fields)} WHERE id = ?", values)

    def fail_incomplete_jobs(self, reason: str) -> list[str]:
        timestamp = iso_now()
        progress = {"stage": "interrupted", "percent": 100}
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id FROM jobs
                WHERE status IN ('queued', 'running')
                ORDER BY created_at DESC
                """
            ).fetchall()
            job_ids = [str(row["id"]) for row in rows]
            if job_ids:
                conn.execute(
                    """
                    UPDATE jobs
                    SET status = 'failed', updated_at = ?, progress_json = ?, error = ?
                    WHERE status IN ('queued', 'running')
                    """,
                    (timestamp, dumps(progress), reason),
                )
        for job_id in job_ids:
            self.add_event(
                job_id,
                "orchestrator",
                "interrupted",
                reason,
                {"interrupted_at": timestamp},
            )
        return job_ids

    def add_event(
        self,
        job_id: str,
        agent: str,
        event_type: str,
        message: str,
        payload: dict[str, Any] | None = None,
    ) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO agent_events (job_id, timestamp, agent, event_type, message, payload_json)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (job_id, iso_now(), agent, event_type, message, dumps(payload) if payload else None),
            )

    def create_analysis(
        self,
        *,
        job_id: str,
        title: str,
        summary: str,
        request: dict[str, Any],
        data: dict[str, Any],
    ) -> dict[str, Any]:
        analysis_id = f"analysis_{uuid.uuid4().hex[:12]}"
        timestamp = iso_now()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO analyses (id, job_id, created_at, title, summary, request_json, data_json)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (analysis_id, job_id, timestamp, title, summary, dumps(request), dumps(data)),
            )
        return self.get_analysis(analysis_id) or {}

    def update_analysis_data(self, analysis_id: str, data: dict[str, Any]) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "UPDATE analyses SET data_json = ? WHERE id = ?",
                (dumps(data), analysis_id),
            )
        return self.get_analysis(analysis_id)

    def create_canvas_entity_version(
        self,
        *,
        canvas_id: str,
        analysis_id: str | None,
        job_id: str | None,
        kind: str,
        entities: list[dict[str, Any]],
        edges: list[dict[str, Any]],
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        version_id = f"canvas_{uuid.uuid4().hex[:12]}"
        timestamp = iso_now()
        clean_entities = [entity for entity in entities if isinstance(entity, dict)]
        clean_edges = [edge for edge in edges if isinstance(edge, dict)]
        canonical_payload = json.dumps(
            {"entities": clean_entities, "edges": clean_edges},
            default=_json_default,
            separators=(",", ":"),
            sort_keys=True,
        )
        checksum = hashlib.sha256(canonical_payload.encode("utf-8")).hexdigest()
        with self._lock, self._connect() as conn:
            row = conn.execute(
                """
                SELECT COALESCE(MAX(version_number), 0) + 1 AS next_version
                FROM canvas_entity_versions
                WHERE canvas_id = ?
                """,
                (canvas_id,),
            ).fetchone()
            version_number = int(row["next_version"] if row is not None else 1)
            conn.execute(
                """
                INSERT INTO canvas_entity_versions
                (
                    id, canvas_id, version_number, created_at, analysis_id, job_id,
                    kind, entity_count, edge_count, checksum,
                    entities_json, edges_json, metadata_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    version_id,
                    canvas_id,
                    version_number,
                    timestamp,
                    analysis_id,
                    job_id,
                    kind,
                    len(clean_entities),
                    len(clean_edges),
                    checksum,
                    dumps(clean_entities),
                    dumps(clean_edges),
                    dumps(metadata or {}),
                ),
            )
        return self.get_canvas_entity_version(canvas_id, version_number) or {}

    def get_canvas_entity_version(
        self,
        canvas_id: str,
        version_number: int,
        *,
        include_payload: bool = True,
    ) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM canvas_entity_versions
                WHERE canvas_id = ? AND version_number = ?
                """,
                (canvas_id, version_number),
            ).fetchone()
        if row is None:
            return None
        return self._canvas_entity_version_from_row(row, include_payload=include_payload)

    def latest_canvas_entity_version(
        self,
        canvas_id: str = "network_ecosystem",
        *,
        include_payload: bool = True,
    ) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM canvas_entity_versions
                WHERE canvas_id = ?
                ORDER BY version_number DESC
                LIMIT 1
                """,
                (canvas_id,),
            ).fetchone()
        if row is None:
            return None
        return self._canvas_entity_version_from_row(row, include_payload=include_payload)

    def list_canvas_entity_versions(
        self,
        canvas_id: str = "network_ecosystem",
        *,
        limit: int = 20,
        include_payload: bool = False,
    ) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM canvas_entity_versions
                WHERE canvas_id = ?
                ORDER BY version_number DESC
                LIMIT ?
                """,
                (canvas_id, limit),
            ).fetchall()
        return [
            self._canvas_entity_version_from_row(row, include_payload=include_payload)
            for row in rows
        ]

    def canvas_entity_version_for_analysis(
        self,
        analysis_id: str,
        *,
        include_payload: bool = False,
    ) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM canvas_entity_versions
                WHERE analysis_id = ?
                ORDER BY version_number DESC
                LIMIT 1
                """,
                (analysis_id,),
            ).fetchone()
        if row is None:
            return None
        return self._canvas_entity_version_from_row(row, include_payload=include_payload)

    def upsert_entity_feedback(
        self,
        *,
        canvas_id: str,
        entity_id: str,
        entity_type: str,
        entity_label: str,
        sentiment: str,
        note: str = "",
        analysis_id: str | None = None,
        source: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        feedback_id = f"feedback_{uuid.uuid4().hex[:12]}"
        timestamp = iso_now()
        clean_sentiment = sentiment if sentiment in {"up", "down", "neutral"} else "neutral"
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO entity_feedback
                (
                    id, canvas_id, entity_id, entity_type, entity_label,
                    sentiment, note, created_at, updated_at, analysis_id, source_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(canvas_id, entity_id) DO UPDATE SET
                    entity_type = excluded.entity_type,
                    entity_label = excluded.entity_label,
                    sentiment = excluded.sentiment,
                    note = excluded.note,
                    updated_at = excluded.updated_at,
                    analysis_id = COALESCE(excluded.analysis_id, entity_feedback.analysis_id),
                    source_json = excluded.source_json
                """,
                (
                    feedback_id,
                    canvas_id,
                    entity_id,
                    entity_type,
                    entity_label,
                    clean_sentiment,
                    note.strip(),
                    timestamp,
                    timestamp,
                    analysis_id,
                    dumps(source or {}),
                ),
            )
        return self.get_entity_feedback(canvas_id, entity_id) or {}

    def get_entity_feedback(self, canvas_id: str, entity_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM entity_feedback
                WHERE canvas_id = ? AND entity_id = ?
                """,
                (canvas_id, entity_id),
            ).fetchone()
        if row is None:
            return None
        return self._entity_feedback_from_row(row)

    def list_entity_feedback(
        self,
        canvas_id: str = "network_ecosystem",
        *,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM entity_feedback
                WHERE canvas_id = ?
                ORDER BY updated_at DESC
                LIMIT ?
                """,
                (canvas_id, limit),
            ).fetchall()
        return [self._entity_feedback_from_row(row) for row in rows]

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
            if row is None:
                return None
            return self._job_from_row(row, self.list_events(job_id))

    def list_jobs(self, limit: int = 25) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [self._job_from_row(row, self.list_events(row["id"])) for row in rows]

    def get_app_config(self, key: str, default: dict[str, Any] | None = None) -> dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM app_config WHERE key = ?", (key,)).fetchone()
        if row is not None:
            return self._app_config_from_row(row)
        timestamp = iso_now()
        return {
            "key": key,
            "created_at": timestamp,
            "updated_at": timestamp,
            "config": default or {},
        }

    def upsert_app_config(self, key: str, config: dict[str, Any]) -> dict[str, Any]:
        timestamp = iso_now()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO app_config (key, created_at, updated_at, config_json)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    updated_at = excluded.updated_at,
                    config_json = excluded.config_json
                """,
                (key, timestamp, timestamp, dumps(config)),
            )
        return self.get_app_config(key, config)

    def has_active_watch_job(self, watch_id: str) -> bool:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT request_json FROM jobs
                WHERE status IN ('queued', 'running')
                ORDER BY created_at DESC
                LIMIT 50
                """
            ).fetchall()
        for row in rows:
            request = loads(row["request_json"], {})
            if request.get("kind") == "watchtower" and request.get("watch_id") == watch_id:
                return True
        return False

    def list_events(self, job_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM agent_events
                WHERE job_id = ?
                ORDER BY id ASC
                """,
                (job_id,),
            ).fetchall()
        return [self._event_from_row(row) for row in rows]

    def get_analysis(self, analysis_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM analyses WHERE id = ?", (analysis_id,)).fetchone()
            if row is None:
                return None
            return self._analysis_from_row(row)

    def list_analyses(self, limit: int = 25) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM analyses ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [self._analysis_from_row(row) for row in rows]

    def latest_analysis(self) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM analyses ORDER BY created_at DESC LIMIT 1"
            ).fetchone()
            if row is None:
                return None
            return self._analysis_from_row(row)

    def latest_analysis_by_kind(self, kind: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM analyses
                WHERE json_extract(request_json, '$.kind') = ?
                ORDER BY created_at DESC
                LIMIT 1
                """,
                (kind,),
            ).fetchone()
        if row is not None:
            return self._analysis_from_row(row)

        for analysis in self.list_analyses(limit=300):
            data = analysis.get("data", {})
            if isinstance(data, dict) and data.get("kind") == kind:
                return analysis
        return None

    def create_watch(self, config: dict[str, Any]) -> dict[str, Any]:
        watch_id = f"watch_{uuid.uuid4().hex[:10]}"
        timestamp = iso_now()
        name = str(config.get("name") or "Untitled thesis watch").strip()
        cadence = str(config.get("cadence") or "daily").strip()
        active = 1 if config.get("active", True) else 0
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO thesis_watches
                (id, created_at, updated_at, name, active, cadence, config_json)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (watch_id, timestamp, timestamp, name, active, cadence, dumps(config)),
            )
        return self.get_watch(watch_id) or {}

    def get_watch(self, watch_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM thesis_watches WHERE id = ?", (watch_id,)).fetchone()
            if row is None:
                return None
            return self._watch_from_row(row)

    def list_watches(self, limit: int = 25) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM thesis_watches ORDER BY updated_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [self._watch_from_row(row) for row in rows]

    def list_due_watches(self, interval_seconds: int, limit: int = 10) -> list[dict[str, Any]]:
        now = utc_now()
        due: list[dict[str, Any]] = []
        for watch in self.list_watches(limit=100):
            if not watch["active"] or watch["cadence"] == "manual":
                continue
            if self.has_active_watch_job(watch["id"]):
                continue
            last_run_at = watch.get("last_run_at")
            if not last_run_at:
                due.append(watch)
                continue
            try:
                last_run = datetime.fromisoformat(str(last_run_at).replace("Z", "+00:00"))
            except ValueError:
                due.append(watch)
                continue
            if (now - last_run).total_seconds() >= interval_seconds:
                due.append(watch)
        return due[:limit]

    def update_watch_run(
        self,
        watch_id: str,
        *,
        last_analysis_id: str | None = None,
        active: bool | None = None,
    ) -> None:
        fields: list[str] = ["updated_at = ?", "last_run_at = ?"]
        timestamp = iso_now()
        values: list[Any] = [timestamp, timestamp]
        if last_analysis_id is not None:
            fields.append("last_analysis_id = ?")
            values.append(last_analysis_id)
        if active is not None:
            fields.append("active = ?")
            values.append(1 if active else 0)
        values.append(watch_id)
        with self._lock, self._connect() as conn:
            conn.execute(f"UPDATE thesis_watches SET {', '.join(fields)} WHERE id = ?", values)

    def create_alert(self, alert: dict[str, Any]) -> dict[str, Any] | None:
        alert_id = f"alert_{uuid.uuid4().hex[:12]}"
        timestamp = iso_now()
        fingerprint = str(alert.get("fingerprint") or alert_id)
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO alerts
                (
                    id, watch_id, analysis_id, created_at, updated_at, severity, status,
                    category, entity_name, title, summary, why, score, fingerprint,
                    evidence_json, payload_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    alert_id,
                    alert.get("watch_id"),
                    alert.get("analysis_id"),
                    timestamp,
                    timestamp,
                    alert.get("severity", "medium"),
                    alert.get("status", "open"),
                    alert.get("category", "signal"),
                    alert.get("entity_name", "Unknown"),
                    alert.get("title", "Untitled alert"),
                    alert.get("summary", ""),
                    alert.get("why", ""),
                    int(alert.get("score", 0)),
                    fingerprint,
                    dumps(alert.get("evidence", [])),
                    dumps(alert.get("payload", {})),
                ),
            )
            row = conn.execute("SELECT * FROM alerts WHERE fingerprint = ?", (fingerprint,)).fetchone()
        return self._alert_from_row(row) if row else None

    def list_alerts(
        self,
        *,
        limit: int = 50,
        status: str | None = None,
    ) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if status:
                rows = conn.execute(
                    "SELECT * FROM alerts WHERE status = ? ORDER BY created_at DESC LIMIT ?",
                    (status, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM alerts ORDER BY created_at DESC LIMIT ?",
                    (limit,),
                ).fetchall()
        return [self._alert_from_row(row) for row in rows]

    def update_alert_status(self, alert_id: str, status: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "UPDATE alerts SET status = ?, updated_at = ? WHERE id = ?",
                (status, iso_now(), alert_id),
            )
            row = conn.execute("SELECT * FROM alerts WHERE id = ?", (alert_id,)).fetchone()
        return self._alert_from_row(row) if row else None

    def create_source_event(self, event: dict[str, Any]) -> dict[str, Any] | None:
        event_id = f"src_{uuid.uuid4().hex[:12]}"
        timestamp = iso_now()
        fingerprint = str(event.get("fingerprint") or event_id)
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO source_events
                (
                    id, watch_id, analysis_id, created_at, occurred_at, event_type,
                    source, source_url, title, summary, score, fingerprint,
                    entities_json, relationships_json, interpretation_json, evidence_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event_id,
                    event.get("watch_id"),
                    event.get("analysis_id"),
                    timestamp,
                    event.get("occurred_at") or timestamp,
                    event.get("event_type", "signal"),
                    event.get("source", "Watchtower"),
                    event.get("source_url", ""),
                    event.get("title", "Untitled source event"),
                    event.get("summary", ""),
                    int(event.get("score", 0)),
                    fingerprint,
                    dumps(event.get("entities", [])),
                    dumps(event.get("relationships", [])),
                    dumps(event.get("interpretation", {})),
                    dumps(event.get("evidence", [])),
                ),
            )
            row = conn.execute("SELECT * FROM source_events WHERE fingerprint = ?", (fingerprint,)).fetchone()
        return self._source_event_from_row(row) if row else None

    def list_source_events(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM source_events ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [self._source_event_from_row(row) for row in rows]

    def list_people_index(self, limit: int = 200) -> list[dict[str, Any]]:
        people: dict[str, dict[str, Any]] = {}
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, title, summary, score, entities_json, interpretation_json, evidence_json
                FROM source_events
                ORDER BY created_at DESC
                """
            ).fetchall()

        for row in rows:
            interpretation = loads(row["interpretation_json"], {})
            for entity in loads(row["entities_json"], []):
                if entity.get("type") != "person":
                    continue
                name = self._clean_person_name(str(entity.get("name") or ""))
                if not name:
                    continue
                key = self._stable_person_key(name)
                current = people.setdefault(
                    key,
                    {
                        "id": key,
                        "name": name,
                        "role": str(entity.get("role") or "Person mentioned"),
                        "organization": str(entity.get("organization") or ""),
                        "gravity": 0,
                        "why": "",
                        "next_action": "",
                        "source_count": 0,
                        "article_ids": [],
                        "evidence": [],
                    },
                )
                current["role"] = current["role"] or str(entity.get("role") or "")
                current["organization"] = current["organization"] or str(entity.get("organization") or "")
                current["gravity"] = max(int(current["gravity"]), int(row["score"] or 0))
                current["why"] = current["why"] or str(
                    entity.get("gravity_signal")
                    or interpretation.get("why_vc_cares")
                    or row["summary"]
                    or ""
                )
                current["next_action"] = current["next_action"] or str(
                    interpretation.get("next_question") or ""
                )
                current["article_ids"] = self._dedupe_strings(
                    [*current["article_ids"], str(row["id"])],
                    50,
                )
                current["evidence"] = self._dedupe_strings(
                    [
                        *current["evidence"],
                        str(entity.get("reason_mentioned") or ""),
                        *[str(item) for item in loads(row["evidence_json"], [])[:2]],
                    ],
                    8,
                )
                current["source_count"] = len(current["article_ids"])

        return sorted(
            people.values(),
            key=lambda person: (int(person["gravity"]), int(person["source_count"])),
            reverse=True,
        )[:limit]

    def _clean_person_name(self, value: str) -> str:
        clean = re.sub(r"\s+", " ", value).strip()
        if "." in clean:
            pieces = [piece.strip() for piece in clean.split(".") if piece.strip()]
            clean = pieces[-1] if pieces else clean
        clean = re.sub(
            r"\b(Co-founder|Founder|CEO|CTO|Chief Executive Officer|Chief Technology Officer)\b.*$",
            "",
            clean,
            flags=re.IGNORECASE,
        ).strip()
        lowered = clean.lower()
        blocked_terms = [
            "startup",
            "company",
            "defense",
            "technology",
            "university",
            "events",
            "ventures",
            "deep tech",
            "dinner",
            "conference",
            "summit",
            "forum",
        ]
        if (
            not clean
            or lowered == "unnamed founder"
            or len(clean.split()) < 2
            or len(clean.split()) > 4
            or any(term in lowered for term in blocked_terms)
        ):
            return ""
        return clean

    def _stable_person_key(self, name: str) -> str:
        clean = "_".join(part for part in re.split(r"[^a-z0-9]+", name.lower()) if part)
        return f"person_{clean or 'unknown'}"

    def _dedupe_strings(self, values: list[str], limit: int) -> list[str]:
        seen = set()
        result = []
        for value in values:
            clean = str(value).strip()
            if not clean or clean.lower() in seen:
                continue
            seen.add(clean.lower())
            result.append(clean)
            if len(result) >= limit:
                break
        return result

    def create_decision(self, payload: dict[str, Any]) -> dict[str, Any]:
        decision_id = f"decision_{uuid.uuid4().hex[:12]}"
        timestamp = iso_now()
        status = str(payload.get("status") or "investigating")
        conviction = int(payload.get("conviction", payload.get("score", 50)))
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO decisions
                (
                    id, entity_name, entity_type, status, conviction, created_at,
                    updated_at, current_version, latest_analysis_id, latest_alert_id
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
                """,
                (
                    decision_id,
                    payload.get("entity_name", "Unknown"),
                    payload.get("entity_type", "company"),
                    status,
                    conviction,
                    timestamp,
                    timestamp,
                    payload.get("analysis_id"),
                    payload.get("alert_id"),
                ),
            )
            self._insert_decision_version(conn, decision_id, 1, payload, status, conviction)
        return self.get_decision(decision_id) or {}

    def update_decision(self, decision_id: str, payload: dict[str, Any]) -> dict[str, Any] | None:
        current = self.get_decision(decision_id)
        if current is None:
            return None
        version_number = int(current["current_version"]) + 1
        status = str(payload.get("status") or current["status"])
        conviction = int(payload.get("conviction", current["conviction"]))
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                UPDATE decisions
                SET status = ?, conviction = ?, updated_at = ?, current_version = ?,
                    latest_analysis_id = COALESCE(?, latest_analysis_id),
                    latest_alert_id = COALESCE(?, latest_alert_id)
                WHERE id = ?
                """,
                (
                    status,
                    conviction,
                    iso_now(),
                    version_number,
                    payload.get("analysis_id"),
                    payload.get("alert_id"),
                    decision_id,
                ),
            )
            self._insert_decision_version(conn, decision_id, version_number, payload, status, conviction)
        return self.get_decision(decision_id)

    def _insert_decision_version(
        self,
        conn: sqlite3.Connection,
        decision_id: str,
        version_number: int,
        payload: dict[str, Any],
        status: str,
        conviction: int,
    ) -> None:
        conn.execute(
            """
            INSERT INTO decision_versions
            (
                decision_id, version_number, created_at, status, conviction,
                recommendation, thesis, rationale, next_action, note,
                evidence_json, risks_json, people_json, source_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                decision_id,
                version_number,
                iso_now(),
                status,
                conviction,
                payload.get("recommendation", ""),
                payload.get("thesis", ""),
                payload.get("rationale", ""),
                payload.get("next_action", ""),
                payload.get("note"),
                dumps(payload.get("evidence", [])),
                dumps(payload.get("risks", [])),
                dumps(payload.get("people", [])),
                dumps(payload.get("source", {})),
            ),
        )

    def get_decision(self, decision_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM decisions WHERE id = ?", (decision_id,)).fetchone()
            if row is None:
                return None
            versions = conn.execute(
                "SELECT * FROM decision_versions WHERE decision_id = ? ORDER BY version_number DESC",
                (decision_id,),
            ).fetchall()
        return self._decision_from_row(row, [self._decision_version_from_row(version) for version in versions])

    def list_decisions(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM decisions ORDER BY updated_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [self.get_decision(row["id"]) or {} for row in rows]

    def _job_from_row(self, row: sqlite3.Row, events: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "id": row["id"],
            "status": row["status"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "request": loads(row["request_json"], {}),
            "progress": loads(row["progress_json"], {}),
            "error": row["error"],
            "analysis_id": row["analysis_id"],
            "events": events,
        }

    def _event_from_row(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "job_id": row["job_id"],
            "timestamp": row["timestamp"],
            "agent": row["agent"],
            "event_type": row["event_type"],
            "message": row["message"],
            "payload": loads(row["payload_json"], None),
        }

    def _analysis_from_row(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "job_id": row["job_id"],
            "created_at": row["created_at"],
            "title": row["title"],
            "summary": row["summary"],
            "request": loads(row["request_json"], {}),
            "data": loads(row["data_json"], {}),
        }

    def _canvas_entity_version_from_row(
        self,
        row: sqlite3.Row,
        *,
        include_payload: bool = True,
    ) -> dict[str, Any]:
        record = {
            "id": row["id"],
            "canvas_id": row["canvas_id"],
            "version_number": row["version_number"],
            "created_at": row["created_at"],
            "analysis_id": row["analysis_id"],
            "job_id": row["job_id"],
            "kind": row["kind"],
            "entity_count": row["entity_count"],
            "edge_count": row["edge_count"],
            "checksum": row["checksum"],
            "metadata": loads(row["metadata_json"], {}),
            "entities": [],
            "edges": [],
        }
        if include_payload:
            record["entities"] = loads(row["entities_json"], [])
            record["edges"] = loads(row["edges_json"], [])
        return record

    def _entity_feedback_from_row(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "canvas_id": row["canvas_id"],
            "entity_id": row["entity_id"],
            "entity_type": row["entity_type"],
            "entity_label": row["entity_label"],
            "sentiment": row["sentiment"],
            "note": row["note"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "analysis_id": row["analysis_id"],
            "source": loads(row["source_json"], {}),
        }

    def _app_config_from_row(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "key": row["key"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "config": loads(row["config_json"], {}),
        }

    def _watch_from_row(self, row: sqlite3.Row) -> dict[str, Any]:
        config = loads(row["config_json"], {})
        return {
            "id": row["id"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "name": row["name"],
            "active": bool(row["active"]),
            "cadence": row["cadence"],
            "config": config,
            "last_run_at": row["last_run_at"],
            "last_analysis_id": row["last_analysis_id"],
        }

    def _alert_from_row(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "watch_id": row["watch_id"],
            "analysis_id": row["analysis_id"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "severity": row["severity"],
            "status": row["status"],
            "category": row["category"],
            "entity_name": row["entity_name"],
            "title": row["title"],
            "summary": row["summary"],
            "why": row["why"],
            "score": row["score"],
            "fingerprint": row["fingerprint"],
            "evidence": loads(row["evidence_json"], []),
            "payload": loads(row["payload_json"], {}),
        }

    def _source_event_from_row(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "watch_id": row["watch_id"],
            "analysis_id": row["analysis_id"],
            "created_at": row["created_at"],
            "occurred_at": row["occurred_at"],
            "event_type": row["event_type"],
            "source": row["source"],
            "source_url": row["source_url"],
            "title": row["title"],
            "summary": row["summary"],
            "score": row["score"],
            "fingerprint": row["fingerprint"],
            "entities": loads(row["entities_json"], []),
            "relationships": loads(row["relationships_json"], []),
            "interpretation": loads(row["interpretation_json"], {}),
            "evidence": loads(row["evidence_json"], []),
        }

    def _decision_from_row(
        self,
        row: sqlite3.Row,
        versions: list[dict[str, Any]],
    ) -> dict[str, Any]:
        return {
            "id": row["id"],
            "entity_name": row["entity_name"],
            "entity_type": row["entity_type"],
            "status": row["status"],
            "conviction": row["conviction"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "current_version": row["current_version"],
            "latest_analysis_id": row["latest_analysis_id"],
            "latest_alert_id": row["latest_alert_id"],
            "versions": versions,
        }

    def _decision_version_from_row(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "decision_id": row["decision_id"],
            "version_number": row["version_number"],
            "created_at": row["created_at"],
            "status": row["status"],
            "conviction": row["conviction"],
            "recommendation": row["recommendation"],
            "thesis": row["thesis"],
            "rationale": row["rationale"],
            "next_action": row["next_action"],
            "note": row["note"],
            "evidence": loads(row["evidence_json"], []),
            "risks": loads(row["risks_json"], []),
            "people": loads(row["people_json"], []),
            "source": loads(row["source_json"], {}),
        }
