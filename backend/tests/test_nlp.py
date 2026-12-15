from app import nlp, questions


def test_filler_and_pace():
    m_spoken = nlp.text_metrics("um I think we basically used uh Python", 6, input_mode="spoken")
    assert m_spoken["filler_count"] == 3 and m_spoken["words"] == 8 and m_spoken["wpm"] == 80.0
    assert m_spoken["hedge_count"] == 1

    m_typed = nlp.text_metrics("um I think we basically used uh Python", 6, input_mode="typed")
    assert m_typed["filler_count"] is None and m_typed["wpm"] is None


def test_pace_scoring():
    assert nlp.score_pace(140) == 100 and nlp.score_pace(60) == 0 and nlp.score_pace(None) is None


def test_resume_parse():
    p = nlp.parse_resume("Jane. 5 years experience. Python, FastAPI, PostgreSQL, Docker. B.Tech Computer Science. 2018 - 2021 at X")
    assert {"python", "fastapi", "postgresql", "docker"} <= set(p["skills"])
    assert p["experience"]["stated_years"] == 5 and p["experience"]["date_range_years"] == 3 and p["education"]


def test_two_distinct_resumes_and_personalized_questions():
    ml_resume = """
    Priya Sharma - Machine Learning Engineer (4 years experience)
    Work Experience
    ML Engineer at VisionLabs | 2022 - Present
    - Built computer vision pipelines using PyTorch and OpenCV.
    - Improved inference latency by 35% on AWS EC2.
    Projects
    MedScan AI: Automated radiology triage using PyTorch and Hugging Face transformers.
    - Achieved 94% accuracy on clinical validation set.
    Education
    M.Tech in Artificial Intelligence, IIT Madras, CGPA: 9.1/10, 2022
    Certifications
    AWS Certified Machine Learning - Amazon Web Services
    Achievements
    Winner of National AI Hackathon 2023
    """
    web_resume = """
    Marcus Chen - Full Stack Developer (3 years experience)
    Work Experience
    Software Engineer at FinFlow | 2021 - 2024
    - Designed React and TypeScript dashboards with Node.js and PostgreSQL APIs.
    - Reduced API p95 latency by 40% using Redis caching and Docker.
    Projects
    LedgerStream: Real-time invoice reconciliation platform built with React, Express, and MongoDB.
    Education
    B.Sc in Software Engineering, University of Waterloo, 2021
    """

    p_ml = nlp.parse_resume(ml_resume)
    p_web = nlp.parse_resume(web_resume)

    s_ml = nlp.basic_summary(p_ml)
    s_web = nlp.basic_summary(p_web)

    assert s_ml != s_web
    assert "pytorch" in p_ml["technical_skills"]["ai_ml_technologies"]
    assert "react" in p_web["technical_skills"]["frameworks"]
    assert p_ml["education_details"][0]["academic_performance"] == "9.1/10"
    assert p_web["certifications"] == []
    assert p_ml["certifications"][0]["issuer"] == "Amazon Web Services"
    assert "Winner of National AI Hackathon 2023" in p_ml["achievements"]

    q_ml = questions.generate("technical", "ai", "medium", 3, p_ml)
    q_web = questions.generate("technical", "web", "medium", 3, p_web)
    assert q_ml[0]["text"] != q_web[0]["text"]
    assert "MedScan AI" in q_ml[0]["text"]
    assert "LedgerStream" in q_web[0]["text"]


def test_two_column_pdf_links_and_fact_grounding():
    import fitz
    from app.routers import resumes as resumes_router

    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_textbox(fitz.Rect(36, 40, 260, 740), "SKILLS\nPython, PyTorch\nEDUCATION\nM.Sc Data Science\nState University | 2024", fontsize=10)
    page.insert_textbox(fitz.Rect(290, 40, 576, 740), "KEY INITIATIVES\nMedVision: Medical imaging tool.\nCERTIFICATIONS\nPMP - Project Management Institute", fontsize=10)
    page.insert_link({"kind": fitz.LINK_URI, "from": fitz.Rect(290, 40, 480, 70), "uri": "https://github.com/example/medvision"})
    pdf_bytes = doc.tobytes()

    text, links, layout = nlp.extract_pdf_content(pdf_bytes)
    assert layout == "two-column"
    assert "https://github.com/example/medvision" in links
    parsed = nlp.parse_resume(text, links=links, layout=layout)
    assert parsed["certifications"] and parsed["certifications"][0]["issuer"] == "Project Management Institute"

    raw = resumes_router.FactsExtractionOut(
        projects=[
            resumes_router.ProjectOut(name="MedVision", objective="Imaging"),
            resumes_router.ProjectOut(name="HallucinatedCryptoBot", objective="Fake"),
        ]
    )
    filtered = resumes_router._filter_grounded_facts(raw, text)
    assert [p.name for p in filtered.projects] == ["MedVision"]


def test_education_no_false_positives_and_multiline_grouping():
    text = """
    Aarav Kumar - Machine Learning & Management Lead
    Education
    B.Tech in Computer Science
    Madras Institute of Technology
    CGPA: 8.7/10 | 2020 - 2024
    """
    p = nlp.parse_resume(text)
    assert "ma" not in p["education"] and "be" not in p["education"] and "me" not in p["education"]
    assert len(p["education_details"]) == 1
    ed = p["education_details"][0]
    assert ed["degree"] == "B.Tech"
    assert ed["specialization"] == "Computer Science"
    assert ed["institution"] == "Madras Institute of Technology"
    assert ed["academic_performance"] == "8.7/10"
    assert ed["graduation_year"] == "2020 - 2024"

    multi_text = """
    Education
    Ph.D. in Computational Biology, Stanford University, 2024
    MA in Economics, Delhi School of Economics, Percentage: 86%, May 2020
    """
    p2 = nlp.parse_resume(multi_text)
    assert len(p2["education_details"]) == 2
    assert p2["education_details"][0]["degree"].lower().startswith("ph.d")
    assert p2["education_details"][1]["degree"] == "MA"
    assert p2["education_details"][1]["academic_performance"] == "86%"
    assert p2["education_details"][1]["graduation_year"] == "May 2020"

