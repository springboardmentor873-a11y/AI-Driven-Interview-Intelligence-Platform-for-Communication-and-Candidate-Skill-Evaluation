"""Milestone 3 validation tests: offline grammar, stem keyword relevance, vision edge cases,
criterion applicability/status, and multi-page XML-safe PDF report generation."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import numpy as np

from app import evaluation, nlp, reports, vision


def test_grammar_analyzer_clean_vs_flawed_and_insufficient():
    short = nlp.analyze_grammar("Yes I did.")
    assert short["grammar_score"] is None
    assert short["grammar_method"] == "insufficient_evidence"

    clean = nlp.analyze_grammar(
        "We partitioned the PostgreSQL table by month and added a composite index to reduce query latency."
    )
    assert clean["grammar_method"] == "structural_nlp"
    assert clean["grammar_score"] is not None and clean["grammar_score"] >= 90.0
    assert clean["grammar_issue_count"] == 0

    flawed = nlp.analyze_grammar(
        "He don't know why the the query was slow and we added a index to an table because they was failing."
    )
    assert flawed["grammar_method"] == "structural_nlp"
    assert flawed["grammar_issue_count"] >= 4
    assert flawed["grammar_score"] < clean["grammar_score"]


def test_keyword_relevance_handles_inflections():
    score = nlp.keyword_relevance(
        "We improved query performance by indexing foreign keys and caching frequent lookups.",
        ["index", "query", "cache"],
    )
    assert score is not None and score >= 66.0


def test_vision_edge_cases():
    if not vision.vision_available():
        return
    import cv2

    dark = np.zeros((240, 320, 3), dtype=np.uint8)
    _, buf_dark = cv2.imencode(".jpg", dark)
    res_dark = vision.analyze_frame(buf_dark.tobytes())
    assert res_dark["status"] == "poor_lighting"
    assert res_dark["eye_contact_ratio"] is None

    bright = np.full((240, 320, 3), 180, dtype=np.uint8)
    _, buf_bright = cv2.imencode(".jpg", bright)
    res_blank = vision.analyze_frame(buf_bright.tobytes())
    assert res_blank["status"] == "no_face"
    assert res_blank["attention"] is None

    bad = vision.analyze_frame(b"not-an-image")
    assert bad["status"] == "invalid_image"


def test_criterion_status_typed_vs_spoken_and_pdf_escaping(monkeypatch):
    monkeypatch.setattr(evaluation.providers, "get_llm", lambda: SimpleNamespace(available=lambda: False))
    now = datetime.now(timezone.utc)
    iv = SimpleNamespace(
        id=99,
        type="technical",
        domain="Backend Engineering",
        difficulty="medium",
        started_at=now - timedelta(seconds=120),
        completed_at=now,
        duration_limit_seconds=600,
    )
    m = nlp.text_metrics(
        "PostgreSQL B-tree indexes reduce lookup complexity from O(n) to O(log n) while adding write overhead.",
        duration_s=0.0,
        input_mode="typed",
    )
    t = SimpleNamespace(
        idx=0,
        question="Explain database indexing & trade-offs (<O(n)> vs O(log n)).",
        question_source="template",
        transcript="PostgreSQL B-tree indexes reduce lookup complexity from O(n) to O(log n) while adding write overhead.",
        duration_seconds=0.0,
        metrics=m,
        signals={},
        keywords=["index", "O(log n)", "write"],
    )
    res = evaluation.evaluate(iv, [t])
    assert res["complete"] is False
    st = res["feedback"]["criterion_status"]
    assert st["speaking_pace"] == "inapplicable"
    assert st["filler_word_frequency"] == "inapplicable"
    assert st["grammar_quality"] == "measured"
    assert st["technical_accuracy"] == "unmeasured"

    # Verify PDF generation handles <, >, & without ReportLab XML errors
    user = SimpleNamespace(full_name="Test & Candidate", email="test@example.com")
    ev = SimpleNamespace(
        overall=res["overall"],
        rating=res["rating"],
        coverage=res["coverage"],
        complete=res["complete"],
        categories=res["categories"],
        feedback=res["feedback"],
    )
    pdf_bytes = reports.interview_pdf(user, iv, ev)
    assert pdf_bytes.startswith(b"%PDF-") and len(pdf_bytes) > 1000
