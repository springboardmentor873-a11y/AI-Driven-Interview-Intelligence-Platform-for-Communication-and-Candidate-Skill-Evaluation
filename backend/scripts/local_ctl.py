"""Helper for the Windows launchers: check, wait for, and stop the background server.

  local_ctl.py running   exit 0 if SmartHire answers on the port
  local_ctl.py wait      wait up to 90 s for it to answer; on failure print the end of the log
  local_ctl.py stop      stop the background server
"""
import os
import signal
import sys
import time
import urllib.request
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
LOGS = BACKEND / "logs"
PORT = int(os.environ.get("SMARTHIRE_PORT", "8000"))
URL = f"http://127.0.0.1:{PORT}/api/health"


def running() -> bool:
    try:
        with urllib.request.urlopen(URL, timeout=2) as r:
            return r.status == 200 and b"ok" in r.read()
    except Exception:
        return False


def tail(n: int = 25) -> str:
    try:
        lines = (LOGS / "server.log").read_text(encoding="utf-8", errors="replace").splitlines()
        return "\n".join(lines[-n:])
    except OSError:
        return "(no log file yet)"


def main() -> int:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "running"
    if cmd == "running":
        return 0 if running() else 1
    if cmd == "wait":
        for _ in range(90):
            if running():
                return 0
            time.sleep(1)
        print("SmartHire did not start. Last lines of the log:\n")
        print(tail())
        print(f"\nFull log: {LOGS / 'server.log'}")
        return 1
    if cmd == "stop":
        pid_file = LOGS / "server.pid"
        if pid_file.exists():
            try:
                os.kill(int(pid_file.read_text().strip()), signal.SIGTERM)
            except (OSError, ValueError):
                pass
            pid_file.unlink(missing_ok=True)
        for _ in range(10):
            if not running():
                print("SmartHire has stopped.")
                return 0
            time.sleep(0.5)
        print("SmartHire is still answering. It may have been started another way; restart the computer to stop it.")
        return 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
