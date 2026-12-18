import os
import secrets
from types import SimpleNamespace

import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.core.security import PASSWORDS
from backend.app.database import Base
from backend.app.demo.seed import DEMO_USER, seed_catalog
from backend.app.main import create_app
from backend.app.models import User

# Random for every test session; no password is stored in the repository.
# Kept in the environment so every import of this module (conftest and tests.conftest) agrees.
DEMO_PASSWORD = os.environ.setdefault("OPD_TEST_DEMO_PASSWORD", secrets.token_urlsafe(16))


def login(client, username=DEMO_USER):
    return client.post("/api/auth/login", json={"username": username, "password": DEMO_PASSWORD})


@pytest.fixture(scope="session")
def password_hash():
    return PASSWORDS.hash(DEMO_PASSWORD)


@pytest.fixture
def app(tmp_path, password_hash):
    settings = Settings(
        database_url=f"sqlite:///{(tmp_path / 'opd.sqlite3').as_posix()}",
        model_dir=tmp_path / "models",
    )
    application = create_app(settings)
    Base.metadata.create_all(application.state.engine)
    with application.state.session_factory.begin() as db:
        seed_catalog(db, application.state.rules.emergency_department)
        db.add_all([
            User(username=DEMO_USER, display_name="Demo Nurse", role="nurse", password_hash=password_hash),
            User(username="observer", display_name="Demo Observer", role="observer", password_hash=password_hash),
        ])
    class Head:
        def __init__(self,labels,scores):
            self.classes_ = np.array(labels)
            self.scores = np.array([scores])
        def predict_proba(self,x):
            return np.repeat(self.scores,len(x),axis=0)
    model = SimpleNamespace(matrix=lambda rows,audits:rows,
        level=Head(range(1,6),[0.01,0.01,0.02,0.95,0.01]),
        department=Head(["Dermatology","General Medicine"],[0.95,0.05]),
        emergency=Head([0,1],[0.99,0.01]),flags=Head([],[]),codes=[],
        emergency_threshold=0.2,flag_threshold=0.4)
    application.state.models = SimpleNamespace(get=lambda:model)
    return application


@pytest.fixture
def client(app):
    with TestClient(app) as browser:
        assert login(browser).status_code == 200
        yield browser
