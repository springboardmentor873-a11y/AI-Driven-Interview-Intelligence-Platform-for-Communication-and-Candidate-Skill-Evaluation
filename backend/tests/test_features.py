"""Measured metrics, evidence spans and STAR gap detection (ledger C2-C5, I1, I4, I5)."""
from app.pipeline import features, star
from app.pipeline.evidence import TextIndex
from app.pipeline.stt import transcript_from_segments


def words(text, wpm=120, start=0.5, gaps=None):
    out, t = [], start
    for i, tok in enumerate(text.split()):
        d = 60 / wpm
        out.append({"w": tok, "start": round(t, 2), "end": round(t + d, 2), "p": 0.9})
        t += d + (gaps or {}).get(i, 0)
    return out


def test_wpm_uses_speaking_time_not_wall_time():
    w = words("word " * 60, wpm=120)
    m = features.compute(w, duration=60, word_level=True)
    assert abs(m["wpm"] - 120) < 2 and m["talk_ratio"] < 1


def test_fillers_are_found_with_timestamps():
    w = words("um so basically I built it you know and uh it worked")
    m = features.compute(w, duration=10)
    texts = [f["text"] for f in m["fillers"]]
    assert {"um", "uh", "basically", "you know"} <= set(texts)
    assert all(f["end"] > f["start"] for f in m["fillers"])


def test_like_as_a_verb_is_not_a_filler():
    m = features.compute(words("I like Python and we would like to grow"), duration=5)
    assert not [f for f in m["fillers"] if f["text"] == "like"]


def test_long_pauses_are_located():
    w = words("first part of the answer then after silence it continues", gaps={4: 3.0})
    m = features.compute(w, duration=15)
    assert len(m["long_pauses"]) == 1 and m["long_pauses"][0]["seconds"] >= 3.0
    assert m["pause_distribution"]["2-4s"] == 1


def test_grammar_issues_carry_spans():
    m = features.compute(words("I can able to discuss about the design and revert back later"), duration=6)
    issues = {g["issue"].split(",")[0] for g in m["grammar_issues"]}
    assert any("can able" in g["text"] for g in m["grammar_issues"])
    assert len(m["grammar_issues"]) >= 3 and all("start" in g for g in m["grammar_issues"])
    assert issues


def test_intelligibility_only_from_recogniser_word_confidence():
    w = words("this is a clear answer about caching")
    assert features.compute(w, 5, word_level=True)["intelligibility"] == 0.9
    assert features.compute(w, 5, word_level=False)["intelligibility"] is None


def test_quote_location_exact_and_fuzzy():
    ix = TextIndex(words("we added a composite index on customer id and created at"))
    assert ix.locate_quote("composite index on customer id") == (3, 7)
    assert ix.locate_quote("composite indexes on customer id") is not None  # transcription variant
    assert ix.locate_quote("something the candidate never said at all") is None


def test_star_detection_quotes_the_candidate():
    text = ("In my previous role the release was slipping. My role was to unblock the team. "
            "I decided to split the work and I set up daily check-ins.")
    r = star.detect(TextIndex(words(text)))
    assert r["parts"]["situation"]["present"] and r["parts"]["action"]["present"]
    assert r["missing"] == ["result"]
    gap = r["gaps"][0]
    assert gap["part"] == "result" and "daily check-ins" in gap["message"]


def test_browser_segments_give_approximate_timings():
    t = transcript_from_segments([{"text": "hello there friend", "t0": 1.0, "t1": 2.5, "confidence": 0.9}])
    assert not t.word_level and len(t.words) == 3 and t.words[0]["start"] == 1.0 and t.words[-1]["end"] == 2.5
