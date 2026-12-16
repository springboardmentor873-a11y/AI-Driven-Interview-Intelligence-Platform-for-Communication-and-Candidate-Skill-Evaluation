import io
import itertools
from io import BytesIO

import numpy as np

_counter = itertools.count(1)

RESUME_LINES = [
    "Priya Sharma",
    "priya@example.com | Bengaluru",
    "Summary: Backend developer with 3 years of experience building Python and React applications.",
    "Experience",
    "Software Engineer, Acme Tech Jan 2022 - Present",
    "Built FastAPI microservices on AWS with Docker, PostgreSQL and Redis; reduced latency 40%.",
    "Software Developer Intern, Beta Labs Jun 2021 - Dec 2021",
    "Education",
    "B.Tech Computer Science, National Institute of Technology Karnataka 2021 CGPA 8.4",
    "Skills: Python, JavaScript, React, SQL, Git, Machine Learning, Leadership, Communication",
]
STRONG = ("First, some context. In my previous role I was responsible for the payments API. I decided to profile the "
          "service because latency was high, then I implemented caching with Redis and added indexes to the PostgreSQL "
          "queries. As a result, latency reduced by 40 percent and errors dropped. For example, checkout time improved, "
          "therefore conversion increased. I learned to measure before optimising.")
WEAK = "Um, I think maybe like it is gonna work, you know."


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def make_pdf() -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = 800
    for line in RESUME_LINES:
        c.drawString(40, y, line)
        y -= 18
    c.save()
    return buf.getvalue()


def make_webm(seconds: float = 2.0, freq: float = 220.0) -> bytes:
    """Opus-in-WebM, the format MediaRecorder produces in Chrome."""
    import av

    buf = io.BytesIO()
    with av.open(buf, "w", format="webm") as c:
        st = c.add_stream("libopus", rate=48000)
        st.codec_context.layout = "mono"
        sr = 48000
        t = np.arange(int(sr * seconds)) / sr
        x = (0.3 * np.sin(2 * np.pi * freq * t)).astype(np.float32)
        for i in range(0, len(x), 960):
            fr = av.AudioFrame.from_ndarray(x[i:i + 960].reshape(1, -1), format="flt", layout="mono")
            fr.sample_rate = sr
            fr.pts = i
            for p in st.encode(fr):
                c.mux(p)
        for p in st.encode(None):
            c.mux(p)
    return buf.getvalue()


def split_chunks(data: bytes, n: int) -> list[bytes]:
    size = len(data) // n + 1
    return [data[i:i + size] for i in range(0, len(data), size)]


def segments_for(text: str, wpm: float = 140, start: float = 1.0) -> list[dict]:
    words = text.split()
    dur = len(words) / (wpm / 60)
    return [{"text": text, "t0": start, "t1": start + dur, "confidence": 0.91}]


def new_candidate(client, name: str = "Test Candidate") -> str:
    email = f"cand{next(_counter)}_{abs(hash(name)) % 10000}@example.com"
    r = client.post("/api/auth/register", json={"email": email, "password": "Secret123", "name": name, "consent": True})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


VISION = {"frames": 120, "face_presence_ratio": 0.97, "eye_contact_ratio": 0.72, "head_forward_ratio": 0.9,
          "lookaway_ratio": 0.1, "expressions": {"smiling": 10, "neutral": 100}}


def answer(client, tok: str, sid: int, qid: int, text: str, audio: bytes | None = None, segments: int = 1,
           vision: dict | None = None, typed: bool = False) -> dict:
    a = client.post(f"/api/interviews/{sid}/questions/{qid}/attempt", headers=auth(tok))
    assert a.status_code == 200, a.text
    aid = a.json()["answer_id"]
    manifest = {}
    if audio:
        for seg in range(segments):
            chunks = split_chunks(audio, 3)
            for i, ch in enumerate(chunks):
                r = client.put(f"/api/interviews/{sid}/answers/{aid}/segments/{seg}/chunks/{i}", headers=auth(tok), content=ch)
                assert r.status_code == 200, r.text
            manifest[str(seg)] = len(chunks)
    body = {"manifest": manifest, "duration_sec": max(5.0, len(text.split()) / 2.3), "vision": vision or VISION}
    if typed:
        body["typed_text"] = text
    else:
        body["browser_segments"] = segments_for(text)
    r = client.post(f"/api/interviews/{sid}/answers/{aid}/submit", headers=auth(tok), json=body)
    assert r.status_code == 200, r.text
    return {"answer_id": aid, **r.json()}
