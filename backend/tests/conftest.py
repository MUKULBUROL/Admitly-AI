import os
import sys
import pytest

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)


@pytest.fixture
def temp_store(tmp_path):
    from app.db.store import AdmitlyStore

    db_file = str(tmp_path / "test_admitly.db")
    store = AdmitlyStore(db_path=db_file)
    yield store
    store.close()
