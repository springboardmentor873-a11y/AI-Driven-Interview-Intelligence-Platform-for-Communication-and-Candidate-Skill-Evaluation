"""Measured metrics: deterministic, computed from word timings and audio. No model judgement here."""
from __future__ import annotations

from .evidence import TextIndex

WPM_TARGET = (130, 160)
FILLER_SINGLE = {"um", "umm", "uh", "uhh", "uhm", "er", "erm", "ah", "hmm", "mm"}
FILLER_DISCOURSE = ["you know", "i mean", "kind of", "sort of", "basically", "actually", "literally", "like i said"]
HEDGES = ["i think", "i guess", "maybe", "probably", "not sure", "perhaps", "might be", "i don't know",
          "i feel like", "kind of", "sort of"]
STRUCTURE = ["first", "firstly", "second", "secondly", "third", "then", "next", "finally", "for example",
             "for instance", "because", "therefore", "as a result", "in summary", "to summarize", "overall",
             "however", "the reason", "which meant", "so that"]
SLANG = ["gonna", "wanna", "gotta", "dude", "bro", "yaar", "whatever", "damn", "crap", "kinda", "sorta", "stuff like that"]
GRAMMAR = [
    (r"\b(\w+) \1\b", "Repeated word"),
    (r"\bcan able to\b", "Say 'can' or 'am able to', not 'can able to'"),
    (r"\bdiscuss about\b", "'Discuss' takes no 'about'"),
    (r"\b(revert|return|repeat) back\b", "Redundant 'back'"),
    (r"\bcope up with\b", "Say 'cope with'"),
    (r"\bmore (better|worse|easier|faster|bigger|smaller)\b", "Double comparative"),
    (r"\bmost (best|worst)\b", "Double superlative"),
    (r"\bdid(n't| not)? (went|came|saw|did|made|took|gave|wrote)\b", "Past tense after 'did'"),
    (r"\b(he|she|it) don't\b", "Use 'doesn't' with he, she or it"),
    (r"\b(they|we|you) was\b", "Use 'were' with they, we or you"),
    (r"\bi is\b|\bi has\b", "Subject-verb agreement with 'I'"),
    (r"\bmyself (is|am)\b", "Say 'I am', not 'myself is'"),
    (r"\bless (people|students|customers|employees|things)\b", "Use 'fewer' with countable nouns"),
    (r"\bon (tomorrow|yesterday)\b", "Drop 'on' before tomorrow or yesterday"),
    (r"\bthe both\b", "Say 'both', not 'the both'"),
    (r"\bi am having (\d+|one|two|three|four|five) years\b", "Say 'I have N years'"),
]
_REPEAT_OK = {"that", "had", "very", "bye", "no", "so", "really"}
_LIKE_KEEP = {"i", "you", "we", "they", "would", "looks", "look", "feel", "feels", "something", "things",
              "just", "really", "don't", "didn't", "also", "it"}


def _phrase_hits(ix: TextIndex, phrases: list[str], label: str) -> list[dict]:
    out = []
    for p in phrases:
        for i0, i1 in ix.find_all(p):
            out.append({**ix.span(i0, i1), "label": label, "text": p})
    return sorted(out, key=lambda d: d["start"])


def fillers(ix: TextIndex) -> list[dict]:
    out = []
    for i, t in enumerate(ix.tokens):
        if t in FILLER_SINGLE:
            out.append({**ix.span(i, i), "label": "filler", "text": t, "kind": "vocal"})
        elif t == "like" and (i == 0 or ix.tokens[i - 1] not in _LIKE_KEEP) and (i + 1 < len(ix.tokens)):
            out.append({**ix.span(i, i), "label": "filler", "text": "like", "kind": "discourse"})
    for h in _phrase_hits(ix, FILLER_DISCOURSE, "filler"):
        out.append({**h, "kind": "discourse"})
    return sorted(out, key=lambda d: d["start"])


def grammar(ix: TextIndex) -> list[dict]:
    out = []
    for pat, msg in GRAMMAR:
        for i0, i1, text in ix.regex_spans(pat):
            if msg == "Repeated word" and text.split()[0] in _REPEAT_OK:
                continue
            out.append({**ix.span(i0, i1), "label": "grammar", "text": text, "issue": msg})
    return sorted(out, key=lambda d: d["start"])[:15]


def pauses(words: list[dict], vad_segments: list | None, duration: float) -> list[dict]:
    """Silent gaps inside the answer. Uses VAD segments when audio exists, word gaps otherwise."""
    gaps: list[tuple[float, float]] = []
    if vad_segments:
        for (_a0, a1), (b0, _b1) in zip(vad_segments, vad_segments[1:]):
            gaps.append((a1, b0))
    else:
        for a, b in zip(words, words[1:]):
            gaps.append((a["end"], b["start"]))
    out = []
    for s, e in gaps:
        d = round(e - s, 2)
        if d >= 0.5:
            out.append({"start": round(s, 2), "end": round(e, 2), "seconds": d, "label": "pause"})
    return out


def compute(words: list[dict], duration: float, vad: dict | None = None, prosody: dict | None = None,
            word_level: bool = False) -> dict:
    ix = TextIndex(words)
    n = len(words)
    segs = (vad or {}).get("segments") or []
    if segs:
        speaking = sum(b - a for a, b in segs)
        first_speech = segs[0][0]
    elif words:
        span_total = words[-1]["end"] - words[0]["start"]
        long_gaps = sum(max(0.0, b["start"] - a["end"] - 0.5) for a, b in zip(words, words[1:]))
        speaking = max(0.1, span_total - long_gaps)
        first_speech = words[0]["start"]
    else:
        speaking, first_speech = 0.0, None
    duration = max(duration, (words[-1]["end"] if words else 0.0), 0.0)
    wpm = round(n / (speaking / 60), 1) if speaking >= 3 and n else None
    fl = fillers(ix)
    pz = pauses(words, segs, duration)
    long_p = [p for p in pz if p["seconds"] >= 2.0]       # scored (response hesitation)
    marker_p = [p for p in pz if p["seconds"] >= 1.5]     # shown on the replay timeline only
    dist = {"0.5-1s": 0, "1-2s": 0, "2-4s": 0, "4s+": 0}
    for p in pz:
        s = p["seconds"]
        dist["0.5-1s" if s < 1 else "1-2s" if s < 2 else "2-4s" if s < 4 else "4s+"] += 1
    probs = [w["p"] for w in words if w.get("p") is not None]
    return {
        "word_count": n,
        "duration_sec": round(duration, 1),
        "speaking_time_sec": round(speaking, 1),
        "wpm": wpm,
        "wpm_target": list(WPM_TARGET),
        "talk_ratio": round(speaking / duration, 2) if duration > 0 else None,
        "first_speech_sec": round(first_speech, 2) if first_speech is not None else None,
        "fillers": fl,
        "filler_count": len(fl),
        "filler_rate": round(len(fl) / n * 100, 2) if n else None,
        "pauses": pz,
        "long_pauses": long_p,
        "pause_markers": marker_p,
        "pause_distribution": dist,
        "hedges": _phrase_hits(ix, HEDGES, "hedge"),
        "structure_markers": _phrase_hits(ix, STRUCTURE, "structure"),
        "slang": _phrase_hits(ix, SLANG, "slang"),
        "grammar_issues": grammar(ix),
        "intelligibility": round(sum(probs) / len(probs), 3) if probs and word_level else None,
        "vad": {"provider": (vad or {}).get("provider"), "segments": segs} if vad else None,
        "prosody": prosody,
        "word_level": word_level,
        "timing_source": "recogniser" if word_level else ("estimated" if words else None),
    }
