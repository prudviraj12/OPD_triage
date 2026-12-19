import os
import shutil
import socket
import subprocess
import sys
from time import sleep

from backend.app.core.config import ROOT, WORK, Settings


def ensure_project_postgres():
    bin_path = os.getenv("OPD_PROJECT_PG_BIN")
    if not bin_path:
        return
    from pathlib import Path

    executable = str(Path(bin_path) / "pg_ctl.exe")
    data = WORK / "pgdata"
    if not (data / "PG_VERSION").is_file():
        raise SystemExit("The project PostgreSQL directory is missing. Check DATABASE_URL in .env.")
    arguments = [executable, "status", "-D", str(data)]
    if subprocess.run(arguments, capture_output=True).returncode:
        subprocess.run([
            executable, "start", "-D", str(data), "-o", "-p 55432 -h 127.0.0.1",
            "-l", str(WORK / "pg-demo.log"), "-w",
        ], check=True)


def check_port(port: int, variable: str):
    try:
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", port))
    except OSError:
        raise SystemExit(f"Port {port} is in use. Set {variable} in .env or stop the process using the port.") from None


def demo_password():
    """The local demo password for the one-click demo sign-in: OPD_DEMO_PASSWORD, or the one
    setup generated in .opd/demo-credentials.txt. None when neither exists."""
    configured = os.getenv("OPD_DEMO_PASSWORD", "").strip()
    if configured:
        return configured
    credentials = WORK / "demo-credentials.txt"
    if credentials.is_file():
        for line in credentials.read_text(encoding="utf-8").splitlines():
            if line.startswith("password: "):
                return line.removeprefix("password: ").strip()
    return None


def main():
    settings = Settings.from_env()
    api_port = int(os.getenv("OPD_API_PORT", "8000"))
    frontend_port = int(os.getenv("OPD_FRONTEND_PORT", "5173"))
    check_port(api_port, "OPD_API_PORT")
    check_port(frontend_port, "OPD_FRONTEND_PORT")
    from importlib.util import find_spec
    missing = [name for name in ("uvicorn", "fastapi", "sqlalchemy", "multipart", "sklearn", "joblib")
               if not find_spec(name)]
    if missing:
        raise SystemExit(f"Missing {', '.join(missing)}. Run setup.bat.")
    if not (settings.model_dir / "h1.joblib").is_file():
        raise SystemExit("Restore the approved h1.joblib or correct OPD_MODEL_DIR before startup.")
    from backend.app.services.ocr.document_reader import DocumentReader
    from backend.app.services.speech.transcriber import Transcriber
    ocr = DocumentReader().status()
    if not ocr["available"]:
        print(f"OCR unavailable. {ocr['reason']} Run setup_intake.bat and restart.", flush=True)
    speech = Transcriber()
    try:
        speech.local_model()
    except (ImportError, OSError, RuntimeError, ValueError):
        print("Voice unavailable. Check OPD_WHISPER_MODEL and run setup_intake.bat.", flush=True)
    else:
        if not speech.status()["available"]:
            print(speech.status()["reason"], flush=True)
    if settings.nlp_path and not (settings.nlp_path / "model.safetensors").exists():
        print("Check OPD_NLP_PATH or run setup_nlp.bat.", flush=True)
    ensure_project_postgres()
    node = shutil.which("node")
    if not node or not (ROOT / "frontend" / "node_modules" / "vite" / "bin" / "vite.js").is_file():
        raise SystemExit("Run setup.bat to install the local frontend dependencies.")
    print(f"Dashboard http://127.0.0.1:{frontend_port}  |  API docs http://127.0.0.1:{api_port}/docs", flush=True)
    commands = [
        ([sys.executable, "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", str(api_port)], ROOT),
        ([node, "node_modules/vite/bin/vite.js", "--host", "127.0.0.1", "--port", str(frontend_port), "--strictPort"], ROOT / "frontend"),
    ]
    frontend_env = dict(os.environ)
    password = demo_password() if settings.demo_enabled else None
    if password:
        frontend_env["VITE_OPD_DEMO_PASSWORD"] = password
    else:
        frontend_env.pop("VITE_OPD_DEMO_PASSWORD", None)
    processes = []
    try:
        for command, directory in commands:
            env = frontend_env if directory != ROOT else None
            processes.append(subprocess.Popen(command, cwd=directory, env=env))
        while all(process.poll() is None for process in processes):
            sleep(0.4)
        raise SystemExit("An application process exited. Review its output above.")
    except KeyboardInterrupt:
        pass
    finally:
        for process in processes:
            if process.poll() is None:
                if os.name == "nt":
                    subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], stdout=subprocess.DEVNULL)
                else:
                    process.terminate()
                process.wait(timeout=15)


if __name__ == "__main__":
    main()
