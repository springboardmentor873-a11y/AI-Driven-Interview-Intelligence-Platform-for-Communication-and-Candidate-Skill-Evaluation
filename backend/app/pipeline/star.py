"""STAR gap detection: which of Situation, Task, Action, Result is present, quoting the candidate."""
from __future__ import annotations

from .evidence import TextIndex

SIGNALS = {
    "situation": ["when i was", "at my", "during", "situation", "in my previous", "in my last", "while working",
                  "the context", "we were", "there was", "back when", "last year", "at the time"],
    "task": ["my role", "responsible", "my task", "the goal", "i needed to", "i had to", "objective", "was asked to",
             "my job was", "i was tasked", "the challenge was", "we needed to"],
    "action": ["i decided", "i built", "i led", "i implemented", "i created", "i spoke", "i organized", "i organised",
               "i set up", "i started", "i worked", "i analysed", "i analyzed", "i proposed", "so i", "i reached out",
               "i designed", "i trained", "i wrote", "i called", "i met", "i changed", "i introduced", "i negotiated"],
    "result": ["as a result", "the result", "outcome", "increased", "reduced", "improved", "percent", "%", "saved",
               "achieved", "grew", "delivered", "the impact", "ended up", "which led to", "we hit", "cut"],
}
MISSING_TEXT = {
    "situation": "No Situation: the answer never sets the scene (where you were, what was happening).",
    "task": "No Task: it is not clear what you personally were responsible for.",
    "action": "No Action: the answer does not say what you specifically did. Use 'I', not only 'we'.",
    "result": "No Result: the answer does not say what changed because of your actions, ideally with a number.",
}


def detect(ix: TextIndex) -> dict:
    out: dict = {}
    sentences = ix.sentence_spans()
    for part, phrases in SIGNALS.items():
        hit = None
        for p in phrases:
            found = ix.find_all(p)
            if found:
                i0, _ = found[0]
                sent = next(((a, b) for a, b in sentences if a <= i0 <= b), (i0, min(len(ix) - 1, i0 + 12)))
                hit = ix.span(sent[0], sent[1], max_words=30)
                hit["signal"] = p
                break
        out[part] = {"present": hit is not None, "evidence": hit}
    present = [k for k, v in out.items() if v["present"]]
    missing = [k for k in SIGNALS if k not in present]
    last = ix.span(max(0, len(ix) - 12), len(ix) - 1) if len(ix) else None
    gaps = []
    for k in missing:
        text = MISSING_TEXT[k]
        if k == "result" and last:
            text += f" Your answer ends with: \"{last['quote']}\"."
        gaps.append({"part": k, "message": text, "evidence": last if k == "result" else None})
    return {"parts": out, "present": present, "missing": missing, "gaps": gaps}
