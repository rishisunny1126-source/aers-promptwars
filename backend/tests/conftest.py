import sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    import app.db as db
    monkeypatch.setattr(db, 'DATABASE_PATH', str(tmp_path/'test.db'))
    db.init_db()
    from app.engine import seed
    seed()
