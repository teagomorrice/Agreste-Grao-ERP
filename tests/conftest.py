from __future__ import annotations

import pytest

from src.database.connection import build_engine, set_engine
from src.database.migrations import apply_schema, apply_seed_demo

@pytest.fixture()
def erp_db(tmp_path):
    db_file = tmp_path / "test_erp.db"
    engine = build_engine(f"sqlite:///{db_file.as_posix()}")
    set_engine(engine)
    apply_schema(engine)
    apply_seed_demo(engine)
    yield engine
    engine.dispose()
    set_engine(None)
