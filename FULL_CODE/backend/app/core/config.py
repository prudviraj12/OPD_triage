import os
import re
import secrets
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[3]  # FULL_CODE
PROJECT = ROOT.parent if ROOT.name == "FULL_CODE" else ROOT
WORK = PROJECT / ".opd"
_PROCESS_SECRET = secrets.token_urlsafe(40)
RULES_PATH = Path(__file__).resolve().parents[1] / "services" / "assessments" / "demo_rules.json"


@dataclass(frozen=True, slots=True)
class Settings:
    database_url: str
    secret: str = _PROCESS_SECRET
    model_dir: Path = ROOT / "ml" / "saved_models"
    rules_path: Path = RULES_PATH
    nlp_path: Path | None = None
    secure_cookie: bool = False
    cookie_hours: int = 8
    origins: tuple[str, ...] = (
        "http://localhost:5173", "http://127.0.0.1:5173",
        "http://localhost:8000", "http://127.0.0.1:8000",
    )
    demo_enabled: bool = True
    ai_warmup: bool = False  # preload the speech model at startup (off in tests)

    @classmethod
    def from_env(cls) -> "Settings":
        load_dotenv(PROJECT / ".env")
        WORK.mkdir(exist_ok=True)
        nlp_path = os.getenv("OPD_NLP_PATH")
        if nlp_path and Path(nlp_path).parts[:1] == (".opd",):
            nlp_path = PROJECT / nlp_path
        frontend_port = os.getenv("OPD_FRONTEND_PORT", "5173")
        api_port = os.getenv("OPD_API_PORT", "8000")
        local_origins = ",".join(
            f"http://{host}:{port}"
            for host in ("localhost", "127.0.0.1")
            for port in (frontend_port, api_port)
        )
        origins = [value.strip() for value in os.getenv("OPD_ORIGINS", local_origins).split(",") if value.strip()]
        tunnel = os.getenv("OPD_TUNNEL_ORIGIN", "").strip().rstrip("/").lower()
        if tunnel:
            if not re.fullmatch(r"https://[a-z0-9-]+[.][a-z0-9-]+[.]devtunnels[.]ms", tunnel):
                raise ValueError("OPD_TUNNEL_ORIGIN must be an exact HTTPS Dev Tunnels origin without a path")
            origins.append(tunnel)
        return cls(
            database_url=os.getenv("DATABASE_URL") or f"sqlite:///{(WORK / 'demo.sqlite3').as_posix()}",
            secret=os.getenv("OPD_SESSION_SECRET") or _PROCESS_SECRET,
            model_dir=Path(os.getenv("OPD_MODEL_DIR") or ROOT / "ml" / "saved_models"),
            rules_path=Path(os.getenv("OPD_RULES_PATH") or RULES_PATH),
            nlp_path=Path(nlp_path) if nlp_path else None,
            # Dev Tunnels terminates TLS and can rewrite Origin to http://localhost.
            secure_cookie=bool(tunnel) or os.getenv("OPD_SECURE_COOKIE") == "1",
            origins=tuple(dict.fromkeys(origins)),
            demo_enabled=os.getenv("OPD_DEMO_ENABLED", "1") == "1",
            ai_warmup=os.getenv("OPD_AI_WARMUP", "1") == "1",
        )
