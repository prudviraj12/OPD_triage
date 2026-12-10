from types import SimpleNamespace

import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.database import Base
from backend.app.demo.seed import DEMO_PASSWORD, DEMO_USER, seed_catalog
from backend.app.main import create_app
from backend.app.models import User
from backend.app.routes.auth import PASSWORDS


class FixedClassifier:
    def predict_proba(self, _):
        return np.array([[0.04, 0.04, 0.04, 0.85, 0.03]])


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
    classifier = FixedClassifier()
    application.state.models = SimpleNamespace(get=lambda: {
        "triage": classifier, "department": classifier, "triage_labels": [1, 2, 3, 4, 5],
        "department_labels": ["General Medicine", "Pulmonology", "Orthopaedics", "Dermatology", "Emergency Medicine"],
        "thresholds": {"triage": 0.55, "department": 0.55},
        "source": "synthetic", "ranges": {"age": (18, 85)},
    })
    return application


@pytest.fixture
def client(app):
    with TestClient(app) as browser:
        assert login(browser).status_code == 200
        yield browser
