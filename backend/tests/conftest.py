import sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    import app.db as db
    monkeypatch.setattr(db, "DATABASE_PATH", str(tmp_path / "test.db"))
    db.init_db()

    # DATABASE_URL selects PostgreSQL in the deployment integration job.
    # Clear each table in FK-safe order so every test starts with a clean dataset.
    tables = [
        "deliveries",
        "mission_items",
        "missions",
        "requirements",
        "hazards",
        "agent_events",
        "incidents",
        "inventory",
        "vehicles",
        "facilities",
        "weather_snapshots",
        "rate_limit_buckets",
        "audit_log",
    ]
    with db.connect() as connection:
        for table in tables:
            connection.execute(f"DELETE FROM {table}")

    from app.engine import seed
    seed()
    yield
