import urllib.request

req = urllib.request.Request("http://127.0.0.1:8000/live-mock-interview", headers={"User-Agent": "Mozilla/5.0"})
with urllib.request.urlopen(req) as resp:
    html = resp.read().decode('utf-8')

with open("scratch/live_page_rendered.html", "w", encoding="utf-8") as f:
    f.write(html)

print(f"Dumped live HTML: {len(html)} bytes")

