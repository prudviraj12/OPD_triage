"""Measure cold/warm live assessment and authenticated HTTP latency on a disposable database."""

import json
import secrets
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.core.security import PASSWORDS
from backend.app.database import Base
from backend.app.demo.seed import DEMO_USER, seed_catalog
from backend.app.main import create_app
from backend.app.models import User
from backend.app.schemas import IntakeInput
from backend.app.services.assessments.safety_rules import official_row
from ml.data_processing.official_data import LATENCY_REPORT, MODEL
from ml.inference.predictor import decide

DEMO_PASSWORD = secrets.token_urlsafe(16)  # benchmark-only account in a temporary database


def main():
    if not MODEL.exists():
        raise SystemExit("Run train_models.bat first.")
    row = IntakeInput(
        age=32, complaint="Itchy rash on my arm.", vitals={"heart_rate": 78}
    )
    with TemporaryDirectory() as temp:
        app = create_app(
            Settings(
                database_url="sqlite:///" + (Path(temp) / "bench.sqlite3").as_posix(),
                model_dir=MODEL.parent,
            )
        )
        Base.metadata.create_all(app.state.engine)
        with app.state.session_factory.begin() as db:
            seed_catalog(db, "Emergency/Casualty")
            db.add(
                User(
                    username=DEMO_USER,
                    display_name="Benchmark",
                    role="nurse",
                    password_hash=PASSWORDS.hash(DEMO_PASSWORD),
                )
            )
        start = perf_counter()
        model = app.state.models.get()
        cold_load_ms = (perf_counter() - start) * 1000
        raw = official_row(row)
        start = perf_counter()
        decide([raw], lambda: model)
        cold_inference_ms = (perf_counter() - start) * 1000
        warm, api = [], []
        with TestClient(app) as client:
            client.post(
                "/api/auth/login", json=dict(username=DEMO_USER, password=DEMO_PASSWORD)
            ).raise_for_status()
            for _ in range(50):
                start = perf_counter()
                decide([raw], lambda: model)
                warm.append((perf_counter() - start) * 1000)
                visit = client.post(
                    "/api/patients",
                    json={**row.model_dump(mode="json"), "name": "Fictional benchmark"},
                )
                visit.raise_for_status()
                start = perf_counter()
                response = client.post(
                    f"/api/visits/{visit.json()['id']}/assess", json={"revision": 1}
                )
                response.raise_for_status()
                assert (
                    response.json()["assessment"]["source"] == "official_dataset_model"
                )
                api.append((perf_counter() - start) * 1000)
        app.state.engine.dispose()
    summary = lambda values: dict(
        p50=float(np.median(values)), p95=float(np.percentile(values, 95))
    )
    result = dict(
        samples=len(api),
        cold_model_load_ms=cold_load_ms,
        first_inference_ms=cold_inference_ms,
        warm_pipeline_ms=summary(warm),
        authenticated_assessment_http_ms=summary(api),
        scope="Local ASGI TestClient, SQLite, one synthetic routine visit per request. Excludes network transit.",
    )
    LATENCY_REPORT.write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
