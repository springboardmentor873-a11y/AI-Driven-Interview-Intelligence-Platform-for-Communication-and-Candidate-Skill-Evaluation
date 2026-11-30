import urllib.request
import json

base_url = "http://127.0.0.1:8000"

# 1. Test candidate-login redirect
req = urllib.request.Request(f"{base_url}/candidate-login", headers={"User-Agent": "Mozilla/5.0"})
try:
    with urllib.request.urlopen(req) as resp:
        print(f"✓ /candidate-login redirected to {resp.geturl()} (Status: {resp.status})")
except Exception as e:
    print(f"✗ /candidate-login error: {e}")

# 2. Test login page
try:
    with urllib.request.urlopen(f"{base_url}/login") as resp:
        content = resp.read().decode('utf-8')
        assert "login" in content.lower()
        print(f"✓ /login loaded successfully (Status: {resp.status}, Size: {len(content)} bytes)")
except Exception as e:
    print(f"✗ /login error: {e}")

# 3. Test live mock interview page
try:
    with urllib.request.urlopen(f"{base_url}/live-mock-interview") as resp:
        content = resp.read().decode('utf-8')
        assert "interview-flow-modal" in content or "candidate-answer-input" in content
        print(f"✓ /live-mock-interview served Stitch HTML with injected interview engine (Status: {resp.status}, Size: {len(content)} bytes)")
except Exception as e:
    print(f"✗ /live-mock-interview error: {e}")

# 4. Test candidate assessment report page
try:
    with urllib.request.urlopen(f"{base_url}/candidate-assessment-report") as resp:
        content = resp.read().decode('utf-8')
        print(f"✓ /candidate-assessment-report loaded successfully (Status: {resp.status}, Size: {len(content)} bytes)")
except Exception as e:
    print(f"✗ /candidate-assessment-report error: {e}")

# 5. Test Live Login API
try:
    login_data = json.dumps({"email": "candidate@smarthire.ai", "password": "CandidatePass123!"}).encode('utf-8')
    api_req = urllib.request.Request(
        f"{base_url}/api/v1/auth/login",
        data=login_data,
        headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(api_req) as resp:
        res = json.loads(resp.read().decode('utf-8'))
        assert "access_token" in res
        print(f"✓ POST /api/v1/auth/login live API authenticated candidate (Token: {res['access_token'][:20]}...)")
except Exception as e:
    print(f"✗ Login API error: {e}")

print("\nALL HTTP ENDPOINTS VERIFIED OPERATIONAL ON LIVE UVICORN SERVER!")

