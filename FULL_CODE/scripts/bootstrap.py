import argparse
import secrets
import subprocess
import sys

from backend.app.config import ROOT, PROJECT, Settings
from .start import ensure_project_postgres


def run(*command: str):
    subprocess.run([sys.executable, "-m", *command], cwd=ROOT, check=True)


def main():
    parser = argparse.ArgumentParser(description="Migrate, train and seed the local demonstration.")
    parser.add_argument("--retrain", action="store_true")
    args = parser.parse_args()
    env_path = PROJECT / ".env"
    if not env_path.exists():
        env_path.write_text(f"DATABASE_URL=\nOPD_SESSION_SECRET={secrets.token_urlsafe(48)}\nOPD_DEMO_ENABLED=1\n", encoding="utf-8")
    settings = Settings.from_env()
    ensure_project_postgres()
    run("alembic", "upgrade", "head")
    if args.retrain or not (settings.model_dir / "h1.joblib").is_file():
        run("ml.h1", "train")
    run("backend.app.demo.seed")


if __name__ == "__main__":
    main()
