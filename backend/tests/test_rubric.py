import pytest
from app.rubric import PARAMS, WEIGHTS, combine, rating


def test_weights_match_pdf():
    assert WEIGHTS == {"communication": 30, "confidence": 25, "technical_relevance": 30, "professionalism": 15}


def test_parameters_match_pdf():
    assert len(PARAMS["communication"]) == 5 and len(PARAMS["confidence"]) == 5
    assert len(PARAMS["technical_relevance"]) == 5 and len(PARAMS["professionalism"]) == 4


@pytest.mark.parametrize("s,r", [(100, "Excellent"), (90, "Excellent"), (89.9, "Good"), (75, "Good"), (74.9, "Average"),
                                 (60, "Average"), (59.9, "Needs Improvement"), (40, "Needs Improvement"), (39.9, "Poor"), (0, "Poor")])
def test_rating_bands(s, r): assert rating(s) == r


def test_overall_formula_exact():
    r = combine({"communication": 80, "confidence": 60, "technical_relevance": 70, "professionalism": 100})
    assert r["overall"] == round(80 * .30 + 60 * .25 + 70 * .30 + 100 * .15, 1) == 75.0
    assert r["complete"] and r["coverage"] == 1.0 and r["rating"] == "Good"


def test_partial_is_flagged_not_hidden():
    r = combine({"communication": 80, "confidence": None, "technical_relevance": 70, "professionalism": 100})
    assert not r["complete"] and r["coverage"] == 0.75


def test_no_data_gives_no_score():
    assert combine({k: None for k in WEIGHTS})["overall"] is None
