"""Every scoring formula in the spec, including boundary values (ledger F1-F6, I1, I4, L2)."""
from types import SimpleNamespace

import pytest

from app.pipeline import scoring as sc
from app.pipeline.judge import combine_runs
from app.pipeline.rubric import LEVEL_TO_SCORE


def q(category="technical", **kw):
    return SimpleNamespace(category=category, time_limit_sec=120, expected_keywords=kw.get("kw", []),
                           correct_answer=kw.get("correct"), text="q", ideal_answer="", difficulty="medium")


def words_for(text, wpm=140, start=1.0, p=0.9):
    toks = text.split()
    step = 60 / wpm
    return [{"w": t, "start": round(start + i * step, 2), "end": round(start + (i + 1) * step, 2), "p": p} for i, t in enumerate(toks)]


# ----- F5: overall formula -----------------------------------------------------------

def test_weights_are_the_spec_weights():
    assert sc.WEIGHTS == {"communication": 0.30, "confidence": 0.25, "technical": 0.30, "professionalism": 0.15}
    assert abs(sum(sc.WEIGHTS.values()) - 1.0) < 1e-9


@pytest.mark.parametrize("c,cf,t,p,expected", [
    (80, 70, 60, 50, 67.0),          # 24 + 17.5 + 18 + 7.5
    (100, 100, 100, 100, 100.0),
    (0, 0, 0, 0, 0.0),
    (90, 0, 0, 0, 27.0),
    (0, 100, 0, 0, 25.0),
    (0, 0, 100, 0, 30.0),
    (0, 0, 0, 100, 15.0),
])
def test_overall_formula(c, cf, t, p, expected):
    r = sc.overall_score({"communication": c, "confidence": cf, "technical": t, "professionalism": p})
    assert r["overall"] == expected and r["status"] == "ok" and r["partial"] is False


def test_overall_partial_redistributes_missing_weight():
    r = sc.overall_score({"communication": 80, "confidence": None, "technical": 60, "professionalism": 50})
    expected = (80 * 0.30 + 60 * 0.30 + 50 * 0.15) / 0.75
    assert r["overall"] == round(expected, 1) and r["partial"] is True and r["missing"] == ["confidence"]
    assert abs(sum(r["weights_used"].values()) - 1) < 1e-9


def test_overall_abstains_with_fewer_than_three_categories():
    r = sc.overall_score({"communication": 80, "confidence": None, "technical": 60, "professionalism": None})
    assert r["overall"] is None and r["status"] == "insufficient"


# ----- F6: rating bands at every edge -------------------------------------------------

@pytest.mark.parametrize("score,band", [
    (100, "Excellent"), (90, "Excellent"), (89.5, "Excellent"), (89.49, "Good"),
    (75, "Good"), (74.5, "Good"), (74.49, "Average"), (60, "Average"), (59.5, "Average"),
    (59.49, "Needs Improvement"), (40, "Needs Improvement"), (39.5, "Needs Improvement"),
    (39.49, "Poor"), (0, "Poor"), (None, None),
])
def test_rating_bands(score, band):
    assert sc.rating_for(score) == band


# ----- F1-F4: categories from their parameters ------------------------------------------

def test_category_parameters_match_spec():
    assert sc.CATEGORY_PARAMETERS["communication"] == ["speech_clarity", "grammar_quality", "filler_words", "speaking_pace", "response_completeness"]
    assert sc.CATEGORY_PARAMETERS["confidence"] == ["eye_contact", "facial_engagement", "response_hesitation", "speaking_confidence", "attention_level"]
    assert sc.CATEGORY_PARAMETERS["technical"] == ["technical_accuracy", "keyword_relevance", "problem_solving", "domain_knowledge", "answer_completeness"]
    assert sc.CATEGORY_PARAMETERS["professionalism"] == ["time_management", "response_organization", "professional_communication", "interview_etiquette"]


def test_category_needs_two_parameters_with_evidence():
    assert sc.category_score({"a": {"score": 80}, "b": {"score": None}}) is None
    assert sc.category_score({"a": {"score": 80}, "b": {"score": 60}, "c": {"score": None}}) == 70.0


@pytest.mark.parametrize("wpm,expected", [(130, 100.0), (160, 100.0), (145, 100.0), (129, 98.4), (161, 98.4), (100, 52.0), (60, 0.0)])
def test_speaking_pace_curve(wpm, expected):
    m = {"wpm": wpm, "wpm_target": [130, 160], "speaking_time_sec": 30, "word_level": True}
    p = sc.measured_parameters(q(), words_for("word " * 40), m, {}, 30)["speaking_pace"]
    assert p["score"] == expected


@pytest.mark.parametrize("rate,expected", [(0, 100.0), (2, 100.0), (3, 93.0), (10, 44.0), (20, 0.0)])
def test_filler_curve(rate, expected):
    m = {"filler_rate": rate, "fillers": [], "grammar_issues": []}
    assert sc.measured_parameters(q(), words_for("word " * 40), m, {}, 30)["filler_words"]["score"] == expected


def test_short_answer_abstains_on_language_parameters():
    params = sc.measured_parameters(q(), words_for("yes I did that"), {"filler_rate": 0}, {}, 4)
    for k in ("grammar_quality", "filler_words", "speaking_confidence"):
        assert params[k]["score"] is None and params[k]["status"] == "insufficient"


def test_camera_off_abstains_on_camera_parameters():
    params = sc.measured_parameters(q(), words_for("word " * 40), {"filler_rate": 0}, {"frames": 0}, 30)
    for k in ("eye_contact", "facial_engagement", "attention_level"):
        assert params[k]["score"] is None


def test_every_scored_parameter_cites_evidence():
    m = {"filler_rate": 1, "fillers": [], "grammar_issues": [], "hedges": [], "wpm": 140, "wpm_target": [130, 160],
         "speaking_time_sec": 20, "first_speech_sec": 1.0, "long_pauses": [], "word_level": True}
    vision = {"frames": 100, "face_presence_ratio": 0.9, "eye_contact_ratio": 0.7, "head_forward_ratio": 0.8}
    params = sc.measured_parameters(q(), words_for("word " * 60), m, vision, 40)
    for k, p in params.items():
        if p["score"] is not None:
            assert p["evidence"], f"{k} has a score but no evidence"
            assert all("start" in e and "end" in e for e in p["evidence"])


def test_expression_never_changes_a_score():
    """Fairness (L2): the expression signal is informational and has zero weight."""
    m = {"filler_rate": 1, "fillers": [], "grammar_issues": [], "hedges": [], "wpm": 140, "speaking_time_sec": 20,
         "first_speech_sec": 1.0, "long_pauses": []}
    base = {"frames": 100, "face_presence_ratio": 0.9, "eye_contact_ratio": 0.7, "head_forward_ratio": 0.8, "lookaway_ratio": 0.1}
    a = sc.measured_parameters(q(), words_for("word " * 60), m, {**base, "expressions": {"smiling": 90}}, 40)
    b = sc.measured_parameters(q(), words_for("word " * 60), m, {**base, "expressions": {"tense": 90}}, 40)
    assert {k: v["score"] for k, v in a.items()} == {k: v["score"] for k, v in b.items()}


def test_aptitude_accuracy_is_measured_against_the_key():
    good = sc.aptitude_accuracy(q("aptitude", correct="16"), words_for("total work is 96 worker days so sixteen days"))
    bad = sc.aptitude_accuracy(q("aptitude", correct="16"), words_for("I think it is 18 days"))
    assert good["score"] == 100 and bad["score"] == 0 and good["evidence"]


# ----- rubric levels, consistency check ------------------------------------------------

def test_level_mapping():
    assert LEVEL_TO_SCORE == {1: 0.0, 2: 25.0, 3: 50.0, 4: 75.0, 5: 100.0}
    assert sc.level_to_score(3.5) == 62.5


def _run(level, ev=True):
    return {"level": level, "evidence": [{"i0": 0, "i1": 3, "start": 0, "end": 1, "quote": "x"}] if ev else [], "rationale": "r"}


def test_runs_that_agree_are_confident():
    merged, low = combine_runs([{"k": _run(4)}, {"k": _run(4)}], ["k"])
    assert not low and merged["k"]["score"] == 75.0 and merged["k"]["status"] == "ok"


def test_runs_one_level_apart_average_and_stay_confident():
    merged, low = combine_runs([{"k": _run(3)}, {"k": _run(4)}], ["k"])
    assert not low and merged["k"]["score"] == 62.5


def test_runs_more_than_one_level_apart_are_low_confidence():
    merged, low = combine_runs([{"k": _run(2)}, {"k": _run(4)}], ["k"])
    assert low and merged["k"]["status"] == "low_confidence" and merged["k"]["run_levels"] == [2, 4]


def test_no_verifiable_evidence_abstains():
    merged, low = combine_runs([{"k": {"level": None, "evidence": [], "reason": "quotes not found"}}], ["k"])
    assert merged["k"]["level"] is None and merged["k"]["status"] == "insufficient"


def test_aggregate_counts_follow_ups_at_half_weight_and_applies_category_override():
    def item(score, fu=False):
        params = {"x": {"score": score}, "y": {"score": score}}
        return {"is_followup": fu, "scores": {"categories": {c: {"score": score, "parameters": params} for c in sc.WEIGHTS}}}
    agg = sc.aggregate([item(80), item(40, fu=True)])
    assert agg["communication"] == round((80 + 40 * 0.5) / 1.5, 1)
    agg2 = sc.aggregate([item(80)], category_overrides={"communication": 50})
    assert agg2["communication"] == 50 and agg2["overridden"]["communication"] == {"ai": 80.0, "human": 50}


def test_typed_answer_abstains_on_speech_timing():
    """A typed answer has no speech, so pace and hesitation must abstain rather than use interpolated timings."""
    from types import SimpleNamespace

    from app.pipeline.scoring import measured_parameters
    words = [{"w": f"word{i}", "start": i * 0.4, "end": i * 0.4 + 0.3, "p": None} for i in range(40)]
    q = SimpleNamespace(category="hr", expected_keywords=[], time_limit_sec=120)
    spoken = measured_parameters(q, words, {"wpm": 140, "first_speech_sec": 0.5, "long_pauses": []}, {}, 16.0)
    typed = measured_parameters(q, words, {"wpm": 140, "first_speech_sec": 0.0, "long_pauses": [], "typed": True}, {}, 16.0)
    assert spoken["speaking_pace"]["score"] is not None and spoken["response_hesitation"]["score"] is not None
    assert typed["speaking_pace"]["score"] is None
    assert typed["response_hesitation"]["score"] is None
    assert typed["grammar_quality"]["score"] is not None  # text-based measures still apply
