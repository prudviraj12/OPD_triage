import argparse
import secrets
import subprocess
import sys

from backend.app.core.config import PROJECT, ROOT, Settings
from ml.inference.model_loader import load_original_lr
from scripts.deployment.start import ensure_project_postgres


def run(*command: str):
    subprocess.run([sys.executable, "-m", *command], cwd=ROOT, check=True)


def main():
    parser = argparse.ArgumentParser(description="Verify the finalized model, migrate and seed the local demonstration.")
    parser.parse_args()
    env_path = PROJECT / ".env"
    if not env_path.exists():
        env_path.write_text(f"DATABASE_URL=\nOPD_SESSION_SECRET={secrets.token_urlsafe(48)}\nOPD_DEMO_ENABLED=1\n", encoding="utf-8")
    settings = Settings.from_env()
    model = settings.model_dir / "h1.joblib"
    if not model.exists():
        # Fresh clone: the model is not in Git. Rebuild it from the official package and keep it
        # only if it matches the pinned fingerprint (ml/training/reproduce.py).
        print("Production model not found; rebuilding it from the official H1 package (a few minutes).", flush=True)
        run("ml.h1", "reproduce")
    load_original_lr(model)
    ensure_project_postgres()
    run("alembic", "upgrade", "head")
    run("backend.app.demo.seed")


if __name__ == "__main__":
    main()
