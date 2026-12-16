import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Ensure backend root is on sys.path
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.database.seed import seed_database
from app.database.session import Base, get_db
from app.main import app
from app.ai.risk_predictor import risk_predictor


@pytest.fixture(scope="session")
def test_db_engine(tmp_path_factory):
    db_file = tmp_path_factory.mktemp("db") / "test_evacuation.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    import app.models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = TestingSessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()

    risk_predictor.ensure_models_ready()
    return engine, TestingSessionLocal


@pytest.fixture()
def client(test_db_engine):
    _, TestingSessionLocal = test_db_engine

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
