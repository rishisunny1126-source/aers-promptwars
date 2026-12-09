import sqlite3
import re
from pathlib import Path
from contextlib import contextmanager
from .config import DATABASE_PATH, DATABASE_URL, APP_ENV

SCHEMA = '''
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS incidents(
 id TEXT PRIMARY KEY, original_description TEXT NOT NULL, emergency_type TEXT NOT NULL,
 latitude REAL NOT NULL, longitude REAL NOT NULL, address TEXT, affected_people INTEGER,
 injured_people INTEGER, people_trapped INTEGER, priority TEXT NOT NULL, priority_reason TEXT NOT NULL,
 evidence_status TEXT NOT NULL DEFAULT 'UNVERIFIED', status TEXT NOT NULL DEFAULT 'RECEIVED',
 analysis_source TEXT NOT NULL DEFAULT 'deterministic_fallback', created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS requirements(
 id INTEGER PRIMARY KEY AUTOINCREMENT, incident_id TEXT NOT NULL REFERENCES incidents(id),
 resource_type TEXT NOT NULL, requested_quantity REAL, allocated_quantity REAL NOT NULL DEFAULT 0,
 delivered_quantity REAL NOT NULL DEFAULT 0, unit TEXT NOT NULL, requirement_source TEXT NOT NULL,
 verification_status TEXT NOT NULL DEFAULT 'UNVERIFIED'
);
CREATE TABLE IF NOT EXISTS facilities(
 id TEXT PRIMARY KEY, name TEXT NOT NULL, facility_type TEXT NOT NULL, latitude REAL NOT NULL,
 longitude REAL NOT NULL, operational_status TEXT NOT NULL, verification_status TEXT NOT NULL,
 data_source TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS inventory(
 id INTEGER PRIMARY KEY AUTOINCREMENT, facility_id TEXT NOT NULL REFERENCES facilities(id),
 resource_type TEXT NOT NULL, total_quantity REAL NOT NULL CHECK(total_quantity>=0),
 reserved_quantity REAL NOT NULL DEFAULT 0 CHECK(reserved_quantity>=0), unit TEXT NOT NULL,
 UNIQUE(facility_id,resource_type), CHECK(reserved_quantity<=total_quantity)
);
CREATE TABLE IF NOT EXISTS vehicles(
 id TEXT PRIMARY KEY, name TEXT NOT NULL, vehicle_type TEXT NOT NULL, facility_id TEXT REFERENCES facilities(id),
 latitude REAL NOT NULL, longitude REAL NOT NULL, capacity REAL NOT NULL, capacity_unit TEXT NOT NULL,
 operational_status TEXT NOT NULL, current_mission_id TEXT, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS missions(
 id TEXT PRIMARY KEY, incident_id TEXT NOT NULL REFERENCES incidents(id), facility_id TEXT NOT NULL REFERENCES facilities(id),
 vehicle_id TEXT NOT NULL REFERENCES vehicles(id), status TEXT NOT NULL, priority TEXT NOT NULL,
 route_geometry TEXT NOT NULL, route_distance REAL NOT NULL, estimated_duration REAL NOT NULL,
 route_revision INTEGER NOT NULL DEFAULT 1, route_source TEXT NOT NULL, progress REAL NOT NULL DEFAULT 0,
 created_at TEXT NOT NULL, approved_at TEXT, dispatched_at TEXT, completed_at TEXT
);
CREATE TABLE IF NOT EXISTS mission_items(
 id INTEGER PRIMARY KEY AUTOINCREMENT, mission_id TEXT NOT NULL REFERENCES missions(id),
 inventory_id INTEGER NOT NULL REFERENCES inventory(id), resource_type TEXT NOT NULL,
 allocated_quantity REAL NOT NULL, collected_quantity REAL NOT NULL DEFAULT 0,
 delivered_quantity REAL NOT NULL DEFAULT 0, unit TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS hazards(
 id TEXT PRIMARY KEY, hazard_type TEXT NOT NULL, affected_edge_id TEXT NOT NULL,
 latitude REAL, longitude REAL, severity TEXT NOT NULL, status TEXT NOT NULL,
 source TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS agent_events(
 id INTEGER PRIMARY KEY AUTOINCREMENT, incident_id TEXT, mission_id TEXT, agent_name TEXT NOT NULL,
 event_type TEXT NOT NULL, execution_status TEXT NOT NULL, message TEXT NOT NULL,
 structured_payload TEXT, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS deliveries(
 id INTEGER PRIMARY KEY AUTOINCREMENT, mission_id TEXT NOT NULL UNIQUE REFERENCES missions(id),
 confirmation_reference TEXT NOT NULL, confirmed_by TEXT NOT NULL, delivered_items TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS rate_limit_buckets(
 bucket TEXT PRIMARY KEY, window_start REAL NOT NULL, hit_count INTEGER NOT NULL CHECK(hit_count>=0)
);
CREATE TABLE IF NOT EXISTS audit_log(
 id INTEGER PRIMARY KEY AUTOINCREMENT, actor_id TEXT, action TEXT NOT NULL,
 entity_type TEXT NOT NULL, entity_id TEXT, details TEXT NOT NULL DEFAULT '{}',
 ip_hash TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS weather_snapshots(
 id INTEGER PRIMARY KEY AUTOINCREMENT, latitude REAL NOT NULL, longitude REAL NOT NULL,
 weather_payload TEXT NOT NULL, source TEXT NOT NULL, fetched_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_incidents_status ON incidents(status);
CREATE INDEX IF NOT EXISTS idx_missions_status ON missions(status);
CREATE INDEX IF NOT EXISTS idx_inventory_facility ON inventory(facility_id);
CREATE INDEX IF NOT EXISTS idx_events_created ON agent_events(created_at);
'''

class _CompatRow:
    """Small sqlite3.Row-compatible mapping/index interface for psycopg tuples."""
    def __init__(self, columns, values):
        self._columns = list(columns)
        self._values = tuple(values)
        self._mapping = dict(zip(self._columns, self._values))

    def __getitem__(self, key):
        if isinstance(key, (int, slice)):
            return self._values[key]
        return self._mapping[key]

    def keys(self):
        return self._columns

    def __iter__(self):
        return iter(self._values)

    def __len__(self):
        return len(self._values)

class _CompatCursor:
    def __init__(self, cursor=None):
        self._cursor = cursor

    def _wrap(self, row):
        if row is None:
            return None
        description = self._cursor.description or ()
        columns = [getattr(item, "name", item[0]) for item in description]
        return _CompatRow(columns, row)

    def fetchone(self):
        return self._wrap(self._cursor.fetchone()) if self._cursor else None

    def fetchall(self):
        return [self._wrap(row) for row in self._cursor.fetchall()] if self._cursor else []

    def __iter__(self):
        if not self._cursor:
            return iter(())
        return (self._wrap(row) for row in self._cursor)

    @property
    def rowcount(self):
        return self._cursor.rowcount if self._cursor else -1

class _PostgresCompatConnection:
    """Adapt the project's small sqlite-style DB API to PostgreSQL/psycopg 3."""
    def __init__(self, raw):
        self.raw = raw

    @staticmethod
    def _sql(statement):
        statement = statement.strip()
        if statement.upper().startswith("PRAGMA "):
            return None
        statement = re.sub(r"^BEGIN\s+IMMEDIATE$", "BEGIN", statement, flags=re.IGNORECASE)
        # The repository uses positional '?' parameters and does not embed literal '?' in SQL.
        return statement.replace("?", "%s")

    def execute(self, statement, params=()):
        sql = self._sql(statement)
        if sql is None:
            return _CompatCursor()
        return _CompatCursor(self.raw.execute(sql, params or ()))

    def executescript(self, script):
        postgres_schema = script.replace("PRAGMA foreign_keys=ON;", "")
        postgres_schema = postgres_schema.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "BIGSERIAL PRIMARY KEY")
        for statement in postgres_schema.split(";"):
            if statement.strip():
                self.execute(statement)

    def commit(self):
        self.raw.execute("COMMIT")

    def rollback(self):
        self.raw.execute("ROLLBACK")

@contextmanager
def connect():
    if DATABASE_URL:
        import psycopg
        raw = psycopg.connect(DATABASE_URL, autocommit=True, prepare_threshold=None)
        try:
            yield _PostgresCompatConnection(raw)
        finally:
            raw.close()
        return

    path = Path(DATABASE_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=15, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=15000")
    try:
        yield conn
    finally:
        conn.close()

def init_db():
    """Initialize local schemas or verify the externally migrated production schema."""
    if APP_ENV.lower() == "production":
        if not DATABASE_URL:
            raise RuntimeError(
                "AERS production requires DATABASE_URL (PostgreSQL). "
                "SQLite is only supported for local development and tests."
            )

        required_tables = {
            "incidents",
            "requirements",
            "facilities",
            "inventory",
            "vehicles",
            "missions",
            "mission_items",
            "hazards",
            "agent_events",
            "deliveries",
            "weather_snapshots",
            "rate_limit_buckets",
            "audit_log",
        }

        with connect() as connection:
            rows = connection.execute(
                """
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = ?
                """,
                ("public",),
            ).fetchall()

        existing_tables = {row["table_name"] for row in rows}
        missing_tables = sorted(required_tables - existing_tables)
        if missing_tables:
            missing = ", ".join(missing_tables)
            raise RuntimeError(
                "Production database schema is incomplete. "
                f"Apply the Supabase migrations before deploying. Missing: {missing}"
            )
        return

    with connect() as connection:
        connection.executescript(SCHEMA)
