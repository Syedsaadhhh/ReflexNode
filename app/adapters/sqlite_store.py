"""SQLite persistence repositories for Mission, Event, Action, and Checkpoint."""
import sqlite3
import json
import threading
from typing import Optional, List, Dict, Any
from abc import ABC, abstractmethod
from app.domain.models import Mission, Event, Action, Checkpoint, Award, MissionStatus


class MissionRepository(ABC):
    @abstractmethod
    def save_mission(self, mission: Mission) -> None:
        pass

    @abstractmethod
    def get_mission(self, mission_id: str) -> Optional[Mission]:
        pass

    @abstractmethod
    def compare_and_swap(self, mission: Mission, expected_version: int) -> bool:
        """Atomically saves mission if current world_version equals expected_version."""
        pass


class EventRepository(ABC):
    @abstractmethod
    def append_event(self, event: Event) -> None:
        pass

    @abstractmethod
    def get_events(self, mission_id: str, limit: int = 100) -> List[Event]:
        pass


class ActionRepository(ABC):
    @abstractmethod
    def save_action(self, action: Action) -> None:
        pass

    @abstractmethod
    def get_action_by_idempotency_key(self, idempotency_key: str) -> Optional[Action]:
        pass

    @abstractmethod
    def get_actions_for_award(self, award_id: str) -> List[Action]:
        pass


class CheckpointRepository(ABC):
    @abstractmethod
    def save_checkpoint(self, checkpoint: Checkpoint) -> None:
        pass

    @abstractmethod
    def get_checkpoint(self, mission_id: str) -> Optional[Checkpoint]:
        pass


class SQLiteStore(MissionRepository, EventRepository, ActionRepository, CheckpointRepository):
    """Thread-safe SQLite implementation of domain repositories."""

    def __init__(self, db_path: str = ":memory:"):
        self.db_path = db_path
        self._lock = threading.Lock()
        # For in-memory databases, keep a dedicated connection alive so schema persists
        if self.db_path == ":memory:":
            self._persistent_conn = sqlite3.connect(":memory:", check_same_thread=False)
            self._persistent_conn.row_factory = sqlite3.Row
        else:
            self._persistent_conn = None
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        if self._persistent_conn is not None:
            return self._persistent_conn
        conn = sqlite3.connect(self.db_path, timeout=30.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA busy_timeout = 30000;")
        except Exception:
            pass
        return conn

    def _init_db(self):
        with self._lock:
            conn = self._get_connection()
            with conn:
                if self.db_path != ":memory:":
                    try:
                        conn.execute("PRAGMA journal_mode = WAL;")
                    except Exception:
                        pass
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS missions (
                        id TEXT PRIMARY KEY,
                        deadline REAL,
                        status TEXT,
                        world_version INTEGER,
                        required_predicates TEXT,
                        optional_features TEXT,
                        current_revision TEXT,
                        last_good_revision TEXT,
                        data_json TEXT
                    )
                """)
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS events (
                        id TEXT PRIMARY KEY,
                        type TEXT,
                        mission_id TEXT,
                        payload TEXT,
                        created_at REAL,
                        trace_id TEXT
                    )
                """)
                conn.execute("""
                    CREATE INDEX IF NOT EXISTS idx_events_mission_created 
                    ON events (mission_id, created_at)
                """)
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS actions (
                        id TEXT PRIMARY KEY,
                        award_id TEXT,
                        actor_agent_id TEXT,
                        tool TEXT,
                        args_hash TEXT,
                        idempotency_key TEXT UNIQUE,
                        status TEXT,
                        before_json TEXT,
                        after_json TEXT,
                        receipt_json TEXT
                    )
                """)
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS checkpoints (
                        mission_id TEXT PRIMARY KEY,
                        last_event_id TEXT,
                        pending_action_ids TEXT,
                        completed_idempotency_keys TEXT,
                        updated_at REAL
                    )
                """)
            if self._persistent_conn is None:
                conn.close()

    def save_mission(self, mission: Mission) -> None:
        with self._lock:
            conn = self._get_connection()
            try:
                with conn:
                    conn.execute("""
                        INSERT INTO missions (
                            id, deadline, status, world_version, required_predicates,
                            optional_features, current_revision, last_good_revision, data_json
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(id) DO UPDATE SET
                            deadline=excluded.deadline,
                            status=excluded.status,
                            world_version=excluded.world_version,
                            required_predicates=excluded.required_predicates,
                            optional_features=excluded.optional_features,
                            current_revision=excluded.current_revision,
                            last_good_revision=excluded.last_good_revision,
                            data_json=excluded.data_json
                    """, (
                        mission.id,
                        mission.deadline,
                        mission.status.value,
                        mission.world_version,
                        json.dumps(mission.required_predicates),
                        json.dumps(mission.optional_features),
                        mission.current_revision,
                        mission.last_good_revision,
                        mission.model_dump_json(),
                    ))
            finally:
                if self._persistent_conn is None:
                    conn.close()

    def get_mission(self, mission_id: str) -> Optional[Mission]:
        with self._lock:
            conn = self._get_connection()
            try:
                cursor = conn.execute("SELECT data_json FROM missions WHERE id = ?", (mission_id,))
                row = cursor.fetchone()
                if row:
                    return Mission.model_validate_json(row["data_json"])
                return None
            finally:
                if self._persistent_conn is None:
                    conn.close()

    def compare_and_swap(self, mission: Mission, expected_version: int) -> bool:
        with self._lock:
            conn = self._get_connection()
            try:
                with conn:
                    cursor = conn.execute(
                        "SELECT world_version FROM missions WHERE id = ?",
                        (mission.id,)
                    )
                    row = cursor.fetchone()
                    if row is None:
                        # Insert new
                        conn.execute("""
                            INSERT INTO missions (
                                id, deadline, status, world_version, required_predicates,
                                optional_features, current_revision, last_good_revision, data_json
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """, (
                            mission.id,
                            mission.deadline,
                            mission.status.value,
                            mission.world_version,
                            json.dumps(mission.required_predicates),
                            json.dumps(mission.optional_features),
                            mission.current_revision,
                            mission.last_good_revision,
                            mission.model_dump_json(),
                        ))
                        return True
                    
                    current_ver = row["world_version"]
                    if current_ver != expected_version:
                        return False
                    
                    conn.execute("""
                        UPDATE missions SET
                            deadline=?,
                            status=?,
                            world_version=?,
                            required_predicates=?,
                            optional_features=?,
                            current_revision=?,
                            last_good_revision=?,
                            data_json=?
                        WHERE id=? AND world_version=?
                    """, (
                        mission.deadline,
                        mission.status.value,
                        mission.world_version,
                        json.dumps(mission.required_predicates),
                        json.dumps(mission.optional_features),
                        mission.current_revision,
                        mission.last_good_revision,
                        mission.model_dump_json(),
                        mission.id,
                        expected_version,
                    ))
                    return True
            finally:
                if self._persistent_conn is None:
                    conn.close()

    def append_event(self, event: Event) -> None:
        with self._lock:
            conn = self._get_connection()
            try:
                with conn:
                    conn.execute("""
                        INSERT OR REPLACE INTO events (id, type, mission_id, payload, created_at, trace_id)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (
                        event.id,
                        event.type,
                        event.mission_id,
                        json.dumps(event.payload),
                        event.created_at,
                        event.trace_id,
                    ))
            finally:
                if self._persistent_conn is None:
                    conn.close()

    def get_events(self, mission_id: str, limit: int = 200) -> List[Event]:
        with self._lock:
            conn = self._get_connection()
            try:
                cursor = conn.execute("""
                    SELECT id, type, mission_id, payload, created_at, trace_id
                    FROM events
                    WHERE mission_id = ?
                    ORDER BY created_at ASC
                    LIMIT ?
                """, (mission_id, limit))
                events = []
                for row in cursor.fetchall():
                    events.append(Event(
                        id=row["id"],
                        type=row["type"],
                        mission_id=row["mission_id"],
                        payload=json.loads(row["payload"]),
                        created_at=row["created_at"],
                        trace_id=row["trace_id"],
                    ))
                return events
            finally:
                if self._persistent_conn is None:
                    conn.close()

    def save_action(self, action: Action) -> None:
        with self._lock:
            conn = self._get_connection()
            try:
                with conn:
                    conn.execute("""
                        INSERT INTO actions (
                            id, award_id, actor_agent_id, tool, args_hash,
                            idempotency_key, status, before_json, after_json, receipt_json
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(idempotency_key) DO UPDATE SET
                            status=excluded.status,
                            after_json=excluded.after_json,
                            receipt_json=excluded.receipt_json
                    """, (
                        action.id,
                        action.award_id,
                        action.actor_agent_id,
                        action.tool,
                        action.args_hash,
                        action.idempotency_key,
                        action.status.value,
                        json.dumps(action.before),
                        json.dumps(action.after),
                        json.dumps(action.receipt),
                    ))
            finally:
                if self._persistent_conn is None:
                    conn.close()

    def get_action_by_idempotency_key(self, idempotency_key: str) -> Optional[Action]:
        with self._lock:
            conn = self._get_connection()
            try:
                cursor = conn.execute("""
                    SELECT id, award_id, actor_agent_id, tool, args_hash,
                           idempotency_key, status, before_json, after_json, receipt_json
                    FROM actions
                    WHERE idempotency_key = ?
                """, (idempotency_key,))
                row = cursor.fetchone()
                if row:
                    return Action(
                        id=row["id"],
                        award_id=row["award_id"],
                        actor_agent_id=row["actor_agent_id"],
                        tool=row["tool"],
                        args_hash=row["args_hash"],
                        idempotency_key=row["idempotency_key"],
                        status=row["status"],
                        before=json.loads(row["before_json"]) if row["before_json"] else {},
                        after=json.loads(row["after_json"]) if row["after_json"] else {},
                        receipt=json.loads(row["receipt_json"]) if row["receipt_json"] else {},
                    )
                return None
            finally:
                if self._persistent_conn is None:
                    conn.close()

    def get_actions_for_award(self, award_id: str) -> List[Action]:
        with self._lock:
            conn = self._get_connection()
            try:
                cursor = conn.execute("""
                    SELECT id, award_id, actor_agent_id, tool, args_hash,
                           idempotency_key, status, before_json, after_json, receipt_json
                    FROM actions
                    WHERE award_id = ?
                """, (award_id,))
                actions = []
                for row in cursor.fetchall():
                    actions.append(Action(
                        id=row["id"],
                        award_id=row["award_id"],
                        actor_agent_id=row["actor_agent_id"],
                        tool=row["tool"],
                        args_hash=row["args_hash"],
                        idempotency_key=row["idempotency_key"],
                        status=row["status"],
                        before=json.loads(row["before_json"]) if row["before_json"] else {},
                        after=json.loads(row["after_json"]) if row["after_json"] else {},
                        receipt=json.loads(row["receipt_json"]) if row["receipt_json"] else {},
                    ))
                return actions
            finally:
                if self._persistent_conn is None:
                    conn.close()

    def save_checkpoint(self, checkpoint: Checkpoint) -> None:
        with self._lock:
            conn = self._get_connection()
            try:
                with conn:
                    conn.execute("""
                        INSERT INTO checkpoints (
                            mission_id, last_event_id, pending_action_ids,
                            completed_idempotency_keys, updated_at
                        ) VALUES (?, ?, ?, ?, ?)
                        ON CONFLICT(mission_id) DO UPDATE SET
                            last_event_id=excluded.last_event_id,
                            pending_action_ids=excluded.pending_action_ids,
                            completed_idempotency_keys=excluded.completed_idempotency_keys,
                            updated_at=excluded.updated_at
                    """, (
                        checkpoint.mission_id,
                        checkpoint.last_event_id,
                        json.dumps(checkpoint.pending_action_ids),
                        json.dumps(checkpoint.completed_idempotency_keys),
                        checkpoint.updated_at,
                    ))
            finally:
                if self._persistent_conn is None:
                    conn.close()

    def get_checkpoint(self, mission_id: str) -> Optional[Checkpoint]:
        with self._lock:
            conn = self._get_connection()
            try:
                cursor = conn.execute("""
                    SELECT mission_id, last_event_id, pending_action_ids,
                           completed_idempotency_keys, updated_at
                    FROM checkpoints
                    WHERE mission_id = ?
                """, (mission_id,))
                row = cursor.fetchone()
                if row:
                    return Checkpoint(
                        mission_id=row["mission_id"],
                        last_event_id=row["last_event_id"],
                        pending_action_ids=json.loads(row["pending_action_ids"]),
                        completed_idempotency_keys=json.loads(row["completed_idempotency_keys"]),
                        updated_at=row["updated_at"],
                    )
                return None
            finally:
                if self._persistent_conn is None:
                    conn.close()
