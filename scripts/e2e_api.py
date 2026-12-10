import os
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn

from backend.app.config import WORK
from .bootstrap import run


def main():
    WORK.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="browser-", dir=WORK) as directory:
        path = (Path(directory) / "e2e.sqlite3").as_posix()
        os.environ.update({
            "DATABASE_URL": f"sqlite:///{path}", "OPD_DEMO_ENABLED": "1", "OPD_DEMO_PASSWORD": "TriageDemo!26",
            "OPD_API_PORT": "8001", "OPD_FRONTEND_PORT": "5174", "OPD_NLP_PATH": "", "OPD_PROJECT_PG_BIN": "",
        })
        run("scripts.bootstrap")
        uvicorn.run("backend.app.main:app", host="127.0.0.1", port=8001)


if __name__ == "__main__":
    main()
