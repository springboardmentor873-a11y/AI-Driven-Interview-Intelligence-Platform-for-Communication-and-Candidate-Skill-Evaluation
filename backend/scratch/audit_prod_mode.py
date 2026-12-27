import os
import sys
from collections import Counter
from pathlib import Path

os.environ["ENVIRONMENT"] = "production"
os.environ["LOG_LEVEL"] = "INFO"

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))
os.chdir(BACKEND_DIR)

from app.main import app
from scratch import test_comprehensive_suite as suite


def check_routes():
    seen = Counter()
    for r in app.routes:
        path = getattr(r, "path", None)
        methods = tuple(sorted(getattr(r, "methods", set()) - {"HEAD", "OPTIONS"}))
        if path and methods:
            seen[(methods, path)] += 1
    dups = {k: v for k, v in seen.items() if v > 1}
    print(f"TOTAL_ROUTES={len(seen)}, DUPLICATE_ROUTES={len(dups)}")
    if dups:
        print("DUPLICATES:", dups)
    assert len(dups) == 0, f"Duplicate routes detected: {dups}"


if __name__ == "__main__":
    check_routes()
    suite.run_suite()
