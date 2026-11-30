import urllib.request
import re

url = "http://localhost:8000/live-mock-interview"
req = urllib.request.Request(url, headers={"Accept": "text/html"})
resp = urllib.request.urlopen(req, timeout=10)

print(f"Status: {resp.status}")
assert resp.status == 200, f"Expected 200 OK, got {resp.status}"

html = resp.read().decode("utf-8")
print(f"Page size: {len(html)} bytes")

# Check 1: Old blur backdrop is NOT present on interview-flow-modal
assert "bg-slate-900/60 backdrop-blur-sm" not in html, "ERROR: Old dark blur backdrop still found in HTML!"
print("PASS: No unintended backdrop-blur-sm found on modal overlay.")

# Check 2: modalOverlay has display = 'none' by default
assert 'modalOverlay.style.display = "none"' in html, "ERROR: modalOverlay not hidden by default!"
print("PASS: modalOverlay is explicitly set to display = 'none' on load.")

# Check 3: Clean modal styling without full-page blur
assert 'bg-slate-900/40 items-center justify-center' in html, "ERROR: Clean modal styling not found!"
print("PASS: Modal overlay has clean subtle styling (bg-slate-900/40) without page blur.")

# Check 4: Unstarted state and card controls present
assert 'AI Mock Interview Ready' in html, "ERROR: Unstarted interview state missing!"
assert 'card-start-btn' in html, "ERROR: Start interview button in card missing!"
assert 'showConfigurationModal' in html, "ERROR: Configuration modal handler missing!"
print("PASS: Unstarted state, card action buttons, and configuration triggers are verified.")

# Check 5: All room controls are present
for element_id in [
    "session-timer",
    "pause-btn",
    "skip-btn",
    "finish-btn",
    "interview-active-question-card",
    "interview-progress-bar-container",
    "interview-question-badge",
    "interview-topic-badge",
    "interview-difficulty-badge",
    "interview-question-text",
    "candidate-answer-input",
    "clear-answer-btn",
    "transcript-feed",
    "toggle-mic",
    "toggle-cam",
    "mic-status-label",
    "submit-response-btn",
]:
    assert f'id="{element_id}"' in html or f"id='{element_id}'" in html, f"ERROR: Element #{element_id} not found in HTML!"
    print(f"PASS: Control element #{element_id} verified.")

print("\nALL 21 VERIFICATION CHECKS PASSED SUCCESSFULLY!")

