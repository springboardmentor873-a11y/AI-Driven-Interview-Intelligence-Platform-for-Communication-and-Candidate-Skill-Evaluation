from app.services.resume_parser import analyze_resume
from app.services.question_generator import generate_questions, TYPES, DIFFICULTIES

SAMPLE = """PRIYA S
SUMMARY
Final year CSE student
EDUCATION
B.Tech in Computer Science and Engineering
Example Institute of Technology, Mysuru
2023 - 2027  CGPA: 8.9
EXPERIENCE
Python Developer Intern - Acme Labs
Jun 2025 - Aug 2025
- Built FastAPI services with PostgreSQL and Docker
PROJECTS
LoanLens - credit risk prediction
Built with scikit-learn, Pandas and XGBoost.
Pariksha AI
SKILLS
Python, C++, JavaScript, React, Machine Learning, Git, Tailwind CSS
"""


def test_skill_detection_is_precise():
    r = analyze_resume(SAMPLE)
    flat = set(r["all_skills"])
    assert {"Python", "C++", "JavaScript", "React", "FastAPI", "PostgreSQL", "Docker", "scikit-learn"} <= flat
    assert "Java" not in flat      # "JavaScript" must not trigger Java
    assert "SQL" not in flat       # "PostgreSQL" must not trigger SQL
    assert r["source"] == "rule-based"


def test_experience_education_projects():
    r = analyze_resume(SAMPLE)
    assert r["experience"]["level"] == "fresher" and r["experience"]["total_years"] < 0.5
    assert r["experience"]["entries"][0]["title"].startswith("Python Developer Intern")
    edu = r["education"][0]
    assert "B.Tech" in edu["degree"] and "Institute" in edu["institution"] and edu["score"] == "CGPA 8.9"
    assert "LoanLens - credit risk prediction" in r["projects"]
    assert r["summary"]


def test_empty_resume_is_safe():
    r = analyze_resume("")
    assert r["all_skills"] == [] and r["suggested_domain"] == "general"


def test_every_type_and_difficulty_returns_requested_count_without_duplicates():
    parsed = analyze_resume(SAMPLE)
    for t in TYPES:
        for d in DIFFICULTIES:
            for n in (3, 8, 15):
                qs = generate_questions(t, d, "general", n, parsed, seed=7)
                assert len(qs) == n, (t, d, n, len(qs))
                assert len({q["text"] for q in qs}) == n
                assert all(q["time_limit_seconds"] > 0 and q["text"] for q in qs)


def test_technical_questions_use_resume_skills_and_projects():
    parsed = analyze_resume(SAMPLE)
    qs = generate_questions("technical", "medium", "general", 6, parsed, seed=1)
    assert "LoanLens" in qs[0]["text"]                       # project question first
    cats = {q["category"] for q in qs}
    assert {"Python", "React"} & cats


def test_domain_changes_technical_focus():
    qs = generate_questions("technical", "easy", "cloud and devops", 4, None, seed=1)
    assert {q["category"] for q in qs} & {"Docker", "AWS", "Git"}


def test_seed_is_deterministic():
    a = generate_questions("hr", "medium", "general", 5, None, seed=3)
    b = generate_questions("hr", "medium", "general", 5, None, seed=3)
    assert a == b
