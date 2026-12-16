"""Demo data, generated through the real pipeline so every screen has data on first load.

3 user roles, 3 job roles (interview templates), 12 candidates with resumes and completed, scored interviews,
plus a practice history for the demo candidate. Answers are typed transcripts with timings estimated from a
speaking rate (there is no audio in seed data); every seeded session carries breakdown["seeded"] = True.
Quality varies per answer, dates are irregular and titles differ, so the data reads like real use.

Run manually with:  python -m app.seed
"""
from __future__ import annotations

import logging
import random
import re

from sqlalchemy.exc import IntegrityError

from .config import settings
from .database import SessionLocal
from .models import Answer, Decision, InterviewSession, InterviewTemplate, PlatformSetting, Question, Resume, ScoreOverride, User, utcnow
from .pipeline import jobs as jobq
from .pipeline import rubric
from .pipeline.worker import build_report
from .security import hash_password
from .services import storage
from .services.resume_parser import build_summary, detect_skills, infer_domain, parse_education, parse_experience

log = logging.getLogger("smarthire.seed")
SEED_PASSWORD = "Candidate@123"

ROLES = [
    {
        "name": "Backend Engineer, first round", "type": "technical", "domain": "python",
        "questions": [
            {"text": "How would you design rate limiting for a public API that serves ten thousand requests per second?",
             "category": "technical", "expected_keywords": ["token bucket|sliding window|leaky bucket", "redis", "429", "per user|per key|per client", "distributed"],
             "ideal_answer": "Use a token bucket or sliding window per API key stored in Redis with atomic operations, return 429 with Retry-After, and handle distributed nodes with a shared store and local burst allowance."},
            {"text": "A database query that used to take 50 milliseconds now takes 4 seconds. Walk me through how you investigate.",
             "category": "technical", "expected_keywords": ["explain|query plan", "index", "data growth|table size", "lock|contention", "monitor|metrics"],
             "ideal_answer": "Check monitoring for when it changed, run EXPLAIN ANALYZE to compare the plan, look for missing or unused indexes, data growth, locks and contention, then fix and verify with metrics."},
            {"text": "Tell me about a time you disagreed with a teammate on a technical decision. What happened?",
             "category": "behavioral", "expected_keywords": ["disagree|disagreement", "data|evidence|benchmark", "listen|perspective", "decide|decision", "result|outcome"],
             "ideal_answer": "Situation and stakes, what each side proposed, how you used data or a benchmark to decide, what you did personally, and the measurable outcome."},
        ],
        "answers": {
            "strong": [
                "First, I would pick the algorithm. For a public API I prefer a token bucket per API key because it allows short bursts but keeps the average rate fixed. I would keep the counters in Redis and update them with a Lua script so the check and the decrement are atomic, which matters when we have many API servers. When a client is over the limit we return 429 with a Retry-After header so well-behaved clients back off. At ten thousand requests per second Redis itself can become a hot spot, so I would shard keys and allow each node a small local allowance that syncs every few hundred milliseconds. Finally I would monitor rejected requests per key, because a spike usually means a client bug rather than abuse.",
                "The first thing I check is monitoring, to see exactly when latency changed and whether it lines up with a deploy or a data load. Then I run explain analyze on the slow query and compare it with the plan from before. In my last job this showed a sequential scan because the planner stopped using an index after the table grew from two million to forty million rows. I also check for lock contention, because a long transaction can block reads. In that case we added a composite index on customer id and created at, and the query went back to about 60 milliseconds. As a result we also added an alert on p95 latency for that endpoint.",
                "In my previous role our team had to choose between keeping a monolith or splitting out the payments service. My teammate wanted to split it immediately. I disagreed because we had no tracing and I thought we would lose visibility. I was responsible for the payments module, so I proposed a two week experiment. I built a benchmark and added tracing first, and we reviewed the numbers together. The data showed the database was the bottleneck, not the code structure. We decided to fix the queries first and split the service later. As a result checkout latency dropped by 35 percent and we split the service three months later with far fewer incidents.",
            ],
            "medium": [
                "So I think I would use Redis to count requests for each user. If they go over the limit we can block them and return an error, I think 429. We could use a fixed window, like one minute windows, and reset the count. If there are many servers they all talk to the same Redis. Maybe we also need some monitoring to see who is getting blocked.",
                "I would look at the query and check if there is an index on the columns in the where clause. Maybe the table got bigger. I would run explain to see what the database is doing and then add an index if it is missing. I would also check the server, like CPU and memory, to see if something else is slow.",
                "We had a disagreement about which framework to use for a new project. I wanted FastAPI and my teammate wanted Django. We discussed it in a meeting and the team lead decided. We went with Django in the end. It was fine and the project was delivered.",
            ],
            "weak": [
                "Um, rate limiting is basically when you limit the rate. You know, so people cannot send too many requests. I guess you can use some library for it. Yeah.",
                "Uh, I would basically restart the database first and see if it is still slow. Um, maybe add more memory. I am not sure, I think it depends.",
                "I don't really disagree with people. Um, I usually just go with what the team says, you know, to avoid problems.",
            ],
        },
    },
    {
        "name": "Data Analyst screen", "type": "technical", "domain": "data_analytics",
        "questions": [
            {"text": "Weekly active users dropped 20 percent last week. How would you investigate?",
             "category": "technical", "expected_keywords": ["data quality|tracking|pipeline", "segment|break down", "seasonality|holiday|external", "funnel", "hypothesis", "root cause"],
             "ideal_answer": "Rule out tracking and pipeline issues first, then segment by platform, region, channel and cohort, check seasonality and external events, form hypotheses and test them to reach a root cause."},
            {"text": "How do you decide between a mean and a median when you report a metric to a business head?",
             "category": "technical", "expected_keywords": ["skew|skewed", "outlier", "distribution", "median", "mean", "context|audience"],
             "ideal_answer": "Look at the distribution; skewed data or outliers make the median more representative, while the mean suits symmetric data or totals. Report the choice and show the distribution when it matters."},
            {"text": "Describe a time your analysis changed a decision someone had already made.",
             "category": "behavioral", "expected_keywords": ["data|analysis", "decision", "stakeholder|manager", "insight", "result|impact"],
             "ideal_answer": "The decision already taken, what the data showed, how you presented it to the stakeholder, what changed, and the measured impact."},
        ],
        "answers": {
            "strong": [
                "First I would rule out a tracking problem, because a 20 percent drop in one week is often an event that stopped firing after a release. I would check event volumes by app version and the data pipeline logs. If the data is sound, I break the drop down by platform, country, acquisition channel and signup cohort to see whether it is concentrated. Then I check seasonality against the same week last year and any external event, such as a holiday. From there I form two or three hypotheses, for example an Android release that broke login, and test each against the funnel. The goal is a root cause with a number attached, not just a description of the drop.",
                "It depends on the distribution, so I always look at it first. For order values in our store the data was heavily skewed, a few corporate orders were fifty times the typical order. The mean was about 4,000 rupees but the median was 1,200, and the median described a normal customer much better. For something like total revenue the mean or the sum is what finance needs. When I present it, I say which one I used and why, and I add a simple histogram if the business head is making a pricing decision, because outliers can change the conclusion.",
                "In my last role the marketing team had already decided to cut our referral programme because it looked expensive per signup. I was asked to prepare the closing report. When I joined the data with six month retention, referred users stayed 40 percent longer than paid users. I built a short dashboard comparing lifetime value by channel and walked the marketing head through it before the budget meeting. They decided to keep the programme and cut a display campaign instead. As a result cost per retained customer fell by 18 percent the next quarter.",
            ],
            "medium": [
                "I would look at the dashboard and see where the drop is coming from. Maybe check by region or by device. It could be a holiday or something. Then I would tell the manager what I found and maybe suggest some actions.",
                "Mean is the average and median is the middle value. If there are outliers the median is better. I usually use the average because people understand it more easily.",
                "Once I showed my manager that one region was performing badly and they decided to look into it. I made a report in Excel with the numbers. They were happy with the report.",
            ],
            "weak": [
                "Um, I would basically check the data again. Maybe it is just a bad week, you know. I guess it will come back up.",
                "Uh, I think mean and median are kind of the same thing, basically. I just use whatever Excel gives.",
                "I am not sure, I don't think I had that. Um, usually people decide before asking me.",
            ],
        },
    },
    {
        "name": "Growth Marketing Associate", "type": "mixed", "domain": "marketing",
        "questions": [
            {"text": "Your cost per lead doubled this month while lead quality fell. What do you do?",
             "category": "technical", "expected_keywords": ["targeting|audience", "creative", "landing page", "funnel|conversion", "channel|reallocate", "test|a/b"],
             "ideal_answer": "Diagnose by channel and campaign, refresh targeting and creatives, fix the landing page, add lead qualification, and move budget through controlled A/B tests."},
            {"text": "Why do you want to work in growth marketing, and why with us?",
             "category": "hr", "expected_keywords": ["growth", "data|experiment", "company|product", "contribute|impact", "learn"],
             "ideal_answer": "A genuine reason grounded in past work, something specific about the company, and what you will contribute early on."},
            {"text": "Tell me about a campaign that did not work. What did you learn?",
             "category": "behavioral", "expected_keywords": ["campaign", "failed|did not work|missed", "learn|lesson", "change|changed", "result|outcome"],
             "ideal_answer": "Own the failure, explain the diagnosis, what you changed in your process and the evidence the lesson stuck."},
        ],
        "answers": {
            "strong": [
                "First I would find where the increase comes from, by channel, campaign and ad set, because a blended number hides the cause. In a previous campaign the jump came from a Meta audience that had been broadened automatically. Then I would look at lead quality with the sales team, for example how many leads reached a qualified call. If quality fell at the same time, the targeting or the promise in the creative is usually wrong. I would tighten the audience, refresh the creative so it sets honest expectations, and check the landing page conversion rate. Then I would move budget step by step through A/B tests rather than all at once, and report cost per qualified lead, not cost per lead.",
                "I want to work in growth because I like work where every idea can be tested and measured. In my last job I ran weekly experiments on our admission funnel and one landing page change raised enquiries by 22 percent, which made the work feel very concrete. With your team, what interests me is that you sell to schools and parents, which is a market I understand from the inside. In the first three months I would like to own one channel end to end and set up a clear testing calendar, so the team learns something every week.",
                "Last year I ran an Instagram campaign for a new school branch that missed its target badly, we got 40 percent of the planned enquiries. I was responsible for the plan. When I analysed it, the creative talked about facilities, but parents in that area cared about safety and transport. I had not spoken to any parents before launching. I changed my process so every campaign starts with five short parent calls. The next campaign used those words in the ads and as a result enquiries were 30 percent above target. I learned to test the message before spending the budget.",
            ],
            "medium": [
                "I would check the campaigns and see which ones are expensive and pause them. Then maybe try new creatives and a new audience. I would also talk to the sales team to understand what is wrong with the leads.",
                "I like marketing and I think growth is an exciting area. Your company is growing fast and I want to learn and grow with the company. I am a hard worker and I will give my best.",
                "We ran a campaign on Google that did not get many leads. We stopped it after two weeks and moved the money to Facebook. I learned that some channels work better than others.",
            ],
            "weak": [
                "Um, I would basically increase the budget, you know, so we get more leads. More leads means more chance. I think that should work.",
                "Uh, I need a job and marketing is kind of interesting. Basically I am open to anything.",
                "Um, I don't think any of my campaigns failed, you know. Everything was okay mostly.",
            ],
        },
    },
]

S, M, W = "strong", "medium", "weak"
# (name, job role, answer level per question, days ago). Uneven on purpose: strong on one question, thin on another.
CANDIDATES = [
    ("Aarav Mehta", 0, [S, S, M], 13), ("Ishita Rao", 0, [M, S, W], 11), ("Kabir Nair", 0, [W, M, W], 9), ("Meera Iyer", 0, [M, M, S], 4),
    ("Rohan Gupta", 1, [S, M, S], 12), ("Sana Qureshi", 1, [M, W, M], 8), ("Vikram Singh", 1, [W, W, M], 6), ("Ananya Das", 1, [S, S, S], 2),
    ("Neha Kulkarni", 2, [S, M, S], 10), ("Arjun Reddy", 2, [M, M, W], 7), ("Priya Menon", 2, [W, M, W], 5), ("Farhan Ali", 2, [M, S, M], 1),
]
# The demo candidate's own practice: irregular gaps, a dip in the middle, different rounds.
PRACTICE = [
    (0, [W, W, M], 38, "Backend practice, APIs"),
    (0, [M, W, M], 31, "Debugging drill"),
    (1, [M, M, W], 24, "SQL and metrics warm-up"),
    (0, [W, M, M], 17, "Backend practice, APIs"),
    (0, [S, M, M], 9, "System design, rate limits"),
    (0, [S, S, M], 2, "Backend Engineer mock"),
]

RESUME = """{name}
{city} | {email}
Summary: {years} years of experience as {title}.
Experience
{title}, {company} Jan {start} - Present
{line}
Education
{degree}, {school} {grad}
Skills: {skills}
"""
RESUME_FACTS = [
    ("Backend Engineer", "Python, FastAPI, PostgreSQL, Redis, Docker, AWS, Git", "B.Tech Computer Science", "Built REST API microservices; reduced p95 latency by 30%."),
    ("Data Analyst", "SQL, Python, Pandas, Power BI, Excel, Statistics, Tableau", "B.Sc Statistics", "Built weekly KPI dashboards used by the leadership team."),
    ("Marketing Associate", "Digital Marketing, SEO, Google Analytics, HubSpot, CRM, Market Research, Excel", "MBA Marketing", "Ran Meta and Google campaigns for school admissions."),
]
CITIES = ["Bengaluru", "Pune", "Hyderabad", "Chennai", "Gurugram", "Kochi"]
SCHOOLS = ["National Institute of Technology Karnataka", "University of Pune", "Osmania University",
           "Anna University", "Delhi University", "Christ University"]


def _segments(text: str, wpm: float, latency: float, rng: random.Random, conf: float) -> list[dict]:
    parts = [p.strip() for p in re.split(r"(?<=[.?!])\s+", text) if p.strip()]
    t = latency
    out = []
    for p in parts:
        dur = len(p.split()) / (wpm / 60)
        out.append({"text": p, "t0": round(t, 2), "t1": round(t + dur, 2), "confidence": round(min(0.98, conf + rng.uniform(-0.04, 0.04)), 3)})
        t += dur + rng.uniform(0.3, 1.4)
    return out


def _vision(rng: random.Random, quality: str, camera: bool) -> dict:
    if not camera:
        return {"frames": 0}
    base = {"strong": 0.8, "medium": 0.62, "weak": 0.45}[quality]
    return {"frames": 240, "face_presence_ratio": round(min(1, base + 0.18 + rng.uniform(-0.03, 0.03)), 3),
            "eye_contact_ratio": round(min(1, base + rng.uniform(-0.08, 0.08)), 3),
            "head_forward_ratio": round(min(1, base + 0.12 + rng.uniform(-0.05, 0.05)), 3),
            "lookaway_ratio": round(max(0, 1 - base - 0.1 + rng.uniform(-0.05, 0.05)), 3)}


def _interview(db, user: User, template: InterviewTemplate | None, role: dict, quality: str | list[str], rng: random.Random,
               assigned_by: int | None, mode: str, days_ago: int, title: str | None = None) -> InterviewSession:
    """quality is one level for the whole round, or one level per question (real rounds are uneven)."""
    from datetime import timedelta

    levels = quality if isinstance(quality, list) else [quality] * len(role["questions"])
    quality = max(set(levels), key=levels.count)
    when = utcnow() - timedelta(days=days_ago, hours=rng.randint(0, 8), minutes=rng.randint(0, 59))
    s = InterviewSession(user_id=user.id, template_id=template.id if template else None, assigned_by=assigned_by,
                         title=title or role["name"], interview_type=role["type"], domain=role["domain"], difficulty="medium",
                         time_per_question=150, mode=mode, status="in_progress", consent_at=when,
                         consent_version=settings.consent_version, started_at=when, created_at=when,
                         breakdown={"question_source": "template", "seeded": True},
                         integrity={"events": [], "camera_consented": True})
    db.add(s)
    db.flush()
    wpm = {"strong": rng.uniform(132, 156), "medium": rng.uniform(112, 170), "weak": rng.uniform(92, 118)}[quality]
    camera = rng.random() > 0.2
    for i, q in enumerate(role["questions"]):
        qq = Question(session_id=s.id, order=i, text=q["text"], category=q["category"], skill=role["domain"],
                      difficulty="medium", expected_keywords=q["expected_keywords"], ideal_answer=q["ideal_answer"],
                      time_limit_sec=150)
        db.add(qq)
        db.flush()
        level = levels[i]
        text = role["answers"][level][i]
        latency = {"strong": rng.uniform(0.8, 2.0), "medium": rng.uniform(1.5, 3.5), "weak": rng.uniform(3, 6.5)}[level]
        segs = _segments(text, wpm, latency, rng, {"strong": 0.92, "medium": 0.88, "weak": 0.82}[level])
        a = Answer(question_id=qq.id, session_id=s.id, status="processing", browser_segments=segs,
                   transcript=text, duration_sec=round(segs[-1]["t1"] + rng.uniform(1, 3), 1),
                   vision_metrics=_vision(rng, quality, camera), created_at=when)
        db.add(a)
        db.flush()
        jobq.enqueue(db, "answer", answer_id=a.id)
    s.report_status = "processing"
    s.completed_at = when + timedelta(minutes=rng.randint(9, 16))  # kept by the worker, so history shows real dates
    db.commit()
    jobq.enqueue(db, "session_report", session_id=s.id)
    return s


def _resume(db, user: User, facts: tuple, rng: random.Random) -> None:
    title, skills, degree, line = facts
    years = rng.randint(2, 7)
    text = RESUME.format(name=user.name, city=rng.choice(CITIES), email=user.email, years=years, title=title,
                         company=rng.choice(["Nimbus Systems", "Kite Labs", "BrightPath Education", "UrbanNest", "Finlytics"]),
                         start=2026 - years, line=line, degree=degree, school=rng.choice(SCHOOLS), grad=2026 - years - 1, skills=skills)
    key = f"resumes/{user.id}/seed_resume.txt"
    storage.save(key, text.encode(), "text/plain")
    sk = detect_skills(text)
    edu = parse_education(text)
    exp, yrs = parse_experience(text)
    db.add(Resume(user_id=user.id, filename="resume.txt", path=key, text=text, candidate_name=user.name, skills=sk,
                  technologies=[t for c, ts in sk.items() if c not in ("Soft Skills", "Business & Management") for t in ts],
                  education=edu, experience=exp, experience_years=yrs, primary_domain=infer_domain(sk),
                  summary=build_summary(user.name, yrs, sk, edu), parser="offline"))


def run() -> dict:
    rng = random.Random(42)
    previous = settings.llm_provider
    settings.llm_provider = "offline"  # seed data is scored by the rule engine: fast, free and reproducible
    try:
        with SessionLocal() as db:
            rubric.ensure_rubric(db)
            recruiter = db.query(User).filter(User.email == "recruiter@smarthire.ai").first()
            admin = db.query(User).filter(User.role == "admin").first()
            if recruiter is None:
                recruiter = User(email="recruiter@smarthire.ai", name="Kunal Bose", role="recruiter",
                                 hashed_password=hash_password("Recruiter@123"), consent_at=utcnow())
                db.add(recruiter)
                db.flush()
            templates = []
            for role in ROLES:
                t = InterviewTemplate(created_by=recruiter.id, name=role["name"], interview_type=role["type"],
                                      domain=role["domain"], difficulty="medium", num_questions=len(role["questions"]),
                                      time_per_question=150, custom_questions=role["questions"],
                                      description="Fixed questions, used for calibration.")
                db.add(t)
                templates.append(t)
            db.flush()
            sessions = []
            for name, role_i, quality, days_ago in CANDIDATES:
                email = name.lower().replace(" ", ".") + "@example.com"
                u = db.query(User).filter(User.email == email).first()
                if u is None:
                    u = User(email=email, name=name, role="candidate", hashed_password=hash_password(SEED_PASSWORD), consent_at=utcnow())
                    db.add(u)
                    db.flush()
                from datetime import timedelta
                u.created_at = utcnow() - timedelta(days=days_ago + rng.randint(1, 21), hours=rng.randint(0, 20))
                u.last_login = utcnow() - timedelta(days=max(0, days_ago - rng.randint(0, 3)), hours=rng.randint(1, 9))
                _resume(db, u, RESUME_FACTS[role_i], rng)
                sessions.append(_interview(db, u, templates[role_i], ROLES[role_i], quality, rng, recruiter.id, "assessment",
                                           days_ago=days_ago))
            demo = db.query(User).filter(User.email == "candidate@smarthire.ai").first()
            if demo is not None:
                _resume(db, demo, RESUME_FACTS[0], rng)
                for role_i, q, days, title in PRACTICE:
                    sessions.append(_interview(db, demo, None, ROLES[role_i], q, rng, None, "practice", days, title))
            db.commit()
            jobq.drain_for_tests(db)
            # A human override and decision so the audit trail and versioning have data
            first = db.get(InterviewSession, sessions[1].id)
            if first and first.report_status == "ready":
                db.add(ScoreOverride(session_id=first.id, target="category.communication", old_value=first.communication_score,
                                     new_value=min(100.0, (first.communication_score or 60) + 6), reason_code="transcription_error",
                                     note="Two technical terms were mis-transcribed.", user_id=recruiter.id, version=1))
                db.add(Decision(session_id=sessions[0].id, decision="advance", user_id=recruiter.id,
                                note="Clear on rate limiting and debugging. Move to system design."))
                db.commit()
                build_report(db, first, with_feedback=False)
            ready = db.query(InterviewSession).filter(InterviewSession.report_status == "ready").count()
            log.info("Seeded %s interviews (%s ready)", len(sessions), ready)
            return {"interviews": len(sessions), "ready": ready, "candidates": len(CANDIDATES), "admin": admin.email if admin else None}
    finally:
        settings.llm_provider = previous


def seed_if_empty() -> None:
    """Seeds once per database. Safe with several workers: the first to insert the marker row wins."""
    with SessionLocal() as db:
        if db.get(PlatformSetting, "seeded") is not None:
            return
        try:
            db.add(PlatformSetting(key="seeded", value={"at": utcnow().isoformat()}))
            db.commit()
        except IntegrityError:
            return
    try:
        run()
    except Exception as exc:
        log.warning("Demo seed failed: %s", exc)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(run())
