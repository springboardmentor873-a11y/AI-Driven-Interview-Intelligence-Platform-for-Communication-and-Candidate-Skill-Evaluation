import os
import sys
import subprocess
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))
os.chdir(BACKEND_DIR)

from fastapi.testclient import TestClient
from app.main import app
from app.web_routes import LIVE_INTERVIEW_SCRIPT

# 1. Check JS syntax
js = LIVE_INTERVIEW_SCRIPT.split("<script>", 1)[1].rsplit("</script>", 1)[0]
tmp = BACKEND_DIR / "scratch" / "_check_webcam.js"
tmp.write_text(js, encoding="utf-8")
try:
    r = subprocess.run(["node", "--check", str(tmp)], capture_output=True, text=True)
    assert r.returncode == 0, f"JS syntax error: {r.stderr}"
    print("PASS: LIVE_INTERVIEW_SCRIPT passed node --check")
finally:
    tmp.unlink(missing_ok=True)

# 2. Verify live HTML page contains real <video> & NO static candidate photo
with TestClient(app) as client:
    resp = client.get("/live-mock-interview")
    assert resp.status_code == 200
    html = resp.text
    assert 'id="candidate-webcam-video"' in html
    assert 'id="candidate-cam-loading"' in html
    assert 'id="candidate-cam-status"' in html
    assert 'id="candidate-cam-switch-btn"' in html
    assert 'alt="Candidate Video Preview"' not in html
    assert "AB6AXuDqrmk4DAN4jQGryDvTu9DR1Mq6m" not in html
    assert "startCandidateWebcam" in html
    assert "stopCandidateWebcam" in html
    assert "switchCandidateCamera" in html
    assert "videoEl.srcObject = stream" in html
    assert "await videoEl.play()" in html
    assert "audio: false" in html
    print("PASS: /live-mock-interview serves real <video> webcam element & ZERO static candidate photo")
