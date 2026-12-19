import os
import secrets
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn

from backend.app.core.config import WORK
from scripts.setup.bootstrap import run


def main():
    WORK.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="browser-", dir=WORK) as directory:
        path = (Path(directory) / "e2e.sqlite3").as_posix()
        os.environ.update({
            "DATABASE_URL": f"sqlite:///{path}", "OPD_DEMO_ENABLED": "1", "OPD_DEMO_PASSWORD": os.environ.get("OPD_DEMO_PASSWORD") or secrets.token_urlsafe(16),
            "OPD_TUNNEL_ORIGIN": "", "OPD_API_PORT": "8001", "OPD_FRONTEND_PORT": "5174", "OPD_NLP_PATH": "", "OPD_PROJECT_PG_BIN": "",
        })
        run("scripts.setup.bootstrap")
        uvicorn.run("backend.app.main:app", host="127.0.0.1", port=8001)


if __name__ == "__main__":
    main()
