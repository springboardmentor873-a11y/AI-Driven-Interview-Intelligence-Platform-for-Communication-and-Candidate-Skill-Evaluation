import os
import subprocess
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from app.web_routes import LIVE_INTERVIEW_SCRIPT

script = LIVE_INTERVIEW_SCRIPT.replace("<script>", "").replace("</script>", "")
js_file = os.path.abspath(os.path.join(os.path.dirname(__file__), "live_script_check.js"))

with open(js_file, "w", encoding="utf-8") as f:
    f.write(script)

print(f"Extracted JS script to {js_file} ({len(script)} bytes)")

try:
    res = subprocess.run(["node", "--check", js_file], capture_output=True, text=True)
    if res.returncode == 0:
        print("✓ JavaScript syntax check passed with 0 errors (node --check)!")
    else:
        print(f"✗ JavaScript syntax error:\n{res.stderr}")
except Exception as e:
    print(f"Could not run node: {e}")

