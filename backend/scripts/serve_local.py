"""Runs SmartHire AI on this computer in the background (started with pythonw.exe on Windows).

There is no console window to close or freeze. Everything the server prints goes to logs/server.log,
and the process id is kept in logs/server.pid so "Stop SmartHire" can end it.
"""
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
os.chdir(BACKEND)
sys.path.insert(0, str(BACKEND))
LOGS = BACKEND / "logs"
LOGS.mkdir(exist_ok=True)

# pythonw has no console: send stdout and stderr to the log file before anything prints
_log = open(LOGS / "server.log", "a", buffering=1, encoding="utf-8", errors="replace")  # noqa: SIM115 (stays open for the process lifetime)
sys.stdout = sys.stderr = _log

PORT = int(os.environ.get("SMARTHIRE_PORT", "8000"))


def main() -> None:
    import logging

    import uvicorn

    (LOGS / "server.pid").write_text(str(os.getpid()))
    handler = RotatingFileHandler(LOGS / "server.log", maxBytes=2_000_000, backupCount=2, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    logging.basicConfig(level=logging.INFO, handlers=[handler], force=True)
    print(f"Starting SmartHire AI on http://localhost:{PORT}", flush=True)
    try:
        from app.main import app

        uvicorn.run(app, host="127.0.0.1", port=PORT, log_config=None, access_log=False)
    except BaseException:
        import traceback

        traceback.print_exc()
        raise
    finally:
        try:
            (LOGS / "server.pid").unlink()
        except OSError:
            pass


if __name__ == "__main__":
    main()
