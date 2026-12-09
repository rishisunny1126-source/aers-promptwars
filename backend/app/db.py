import sqlite3
from pathlib import Path
from contextlib import contextmanager
from .config import DATABASE_PATH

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
CREATE TABLE IF NOT EXISTS weather_snapshots(
 id INTEGER PRIMARY KEY AUTOINCREMENT, latitude REAL NOT NULL, longitude REAL NOT NULL,
 weather_payload TEXT NOT NULL, source TEXT NOT NULL, fetched_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_incidents_status ON incidents(status);
CREATE INDEX IF NOT EXISTS idx_missions_status ON missions(status);
CREATE INDEX IF NOT EXISTS idx_inventory_facility ON inventory(facility_id);
CREATE INDEX IF NOT EXISTS idx_events_created ON agent_events(created_at);
'''

@contextmanager
def connect():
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
    with connect() as conn:
        conn.executescript(SCHEMA)
