"""Anchored rubric. Each judged competency has a behavioural anchor for every level, stored in the database.

Levels map to scores: 1 -> 0, 2 -> 25, 3 -> 50, 4 -> 75, 5 -> 100.
"""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from ..models import Competency

RUBRIC_VERSION = "2026.12"
LEVEL_TO_SCORE = {1: 0.0, 2: 25.0, 3: 50.0, 4: 75.0, 5: 100.0}
ALL = ["hr", "technical", "behavioral", "aptitude"]

COMPETENCIES: list[dict[str, Any]] = [
    {
        "key": "technical_accuracy", "name": "Technical accuracy", "category": "technical",
        "parameter": "technical_accuracy", "applies_to": ["technical"],
        "description": "Are the facts, definitions and claims in the answer correct?",
        "anchors": {
            "1": "States things that are wrong, or does not attempt the technical content.",
            "2": "Mostly vague; at least one clear error or a key concept confused with another.",
            "3": "Broadly correct but shallow; no errors on the core point, some imprecise wording.",
            "4": "Correct and precise on the core point, uses correct terms, no material errors.",
            "5": "Correct, precise and complete, including edge cases or limits of the approach.",
        },
    },
    {
        "key": "problem_solving", "name": "Problem solving", "category": "technical",
        "parameter": "problem_solving", "applies_to": ["technical", "behavioral", "aptitude"],
        "description": "Does the candidate reason through the problem: assumptions, options, trade-offs, steps?",
        "anchors": {
            "1": "No reasoning shown; a bare claim or no answer.",
            "2": "One step or one option, no justification.",
            "3": "A clear approach with some justification, but no alternatives or trade-offs.",
            "4": "States assumptions or constraints, compares at least two options, justifies the choice.",
            "5": "Structured reasoning with trade-offs, risks and how the outcome would be verified.",
        },
    },
    {
        "key": "domain_knowledge", "name": "Domain knowledge", "category": "technical",
        "parameter": "domain_knowledge", "applies_to": ["technical"],
        "description": "Depth beyond definitions: when it fails, how it is measured, real usage.",
        "anchors": {
            "1": "No domain content.",
            "2": "Definitions only, generic language.",
            "3": "Correct domain vocabulary used in context.",
            "4": "Shows practical experience: tools, failure modes or measurements from real work.",
            "5": "Expert depth: nuanced trade-offs, limits, and how practice differs from theory.",
        },
    },
    {
        "key": "answer_completeness", "name": "Answer completeness", "category": "technical",
        "parameter": "answer_completeness", "applies_to": ALL,
        "description": "Does the answer address every part of the question and land on a conclusion?",
        "anchors": {
            "1": "Does not address the question.",
            "2": "Addresses one part; stops before reaching a point.",
            "3": "Addresses the main part; misses a secondary part or the conclusion.",
            "4": "Addresses all parts and ends with a clear point or outcome.",
            "5": "All parts covered with an example and a clear outcome or recommendation.",
        },
    },
    {
        "key": "response_organization", "name": "Response organisation", "category": "professionalism",
        "parameter": "response_organization", "applies_to": ALL,
        "description": "Is the answer structured so a listener can follow it (signposting, order, STAR for stories)?",
        "anchors": {
            "1": "No discernible structure; ideas are disconnected.",
            "2": "Some order, but the listener has to work to follow it.",
            "3": "A recognisable order (beginning, middle, end) without signposting.",
            "4": "Clear structure with signposts ('first', 'as a result') or a complete STAR story.",
            "5": "Tight structure: headline first, supporting points, explicit close.",
        },
    },
    {
        "key": "professional_communication", "name": "Professional communication", "category": "professionalism",
        "parameter": "professional_communication", "applies_to": ALL,
        "description": "Register and tone suited to an interview: respectful, precise, free of slang.",
        "anchors": {
            "1": "Inappropriate or offensive language.",
            "2": "Frequent slang or overly casual phrasing.",
            "3": "Mostly appropriate with occasional casual phrasing.",
            "4": "Consistently professional and courteous.",
            "5": "Professional, precise and confident throughout, adapts register to the question.",
        },
    },
]


def ensure_rubric(db: Session) -> None:
    """Insert or update the shipped rubric. Recruiter edits to anchors are kept unless the version changes."""
    existing = {c.key: c for c in db.query(Competency).all()}
    for spec in COMPETENCIES:
        row = existing.get(spec["key"])
        if row is None:
            db.add(Competency(**spec, rubric_version=RUBRIC_VERSION))
        elif row.rubric_version != RUBRIC_VERSION:
            for k, v in spec.items():
                setattr(row, k, v)
            row.rubric_version = RUBRIC_VERSION
    db.commit()


def for_category(db: Session, question_category: str) -> list[Competency]:
    rows = db.query(Competency).filter(Competency.active.is_(True)).all()
    return [c for c in rows if question_category in (c.applies_to or [])]


def as_dict(c: Competency) -> dict:
    return {"key": c.key, "name": c.name, "category": c.category, "parameter": c.parameter,
            "applies_to": c.applies_to, "description": c.description, "anchors": c.anchors,
            "rubric_version": c.rubric_version}
