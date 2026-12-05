
import re
from collections import Counter


FILLER_WORDS = [
    "um",
    "uh",
    "umm",
    "uhh",
    "erm",
    "hmm",
    "you know",
    "i mean",
    "basically",
    "actually",
    "literally",
    "kind of",
    "sort of",
    "like",
]


def detect_filler_words(transcript: str) -> dict:
    if not transcript or not transcript.strip():
        return {
            "total_filler_words": 0,
            "filler_word_counts": {},
            "detected_filler_words": [],
        }

    detected = []

    for phrase in FILLER_WORDS:
        pattern = (
            r"(?<!\w)"
            + re.escape(phrase)
            + r"(?!\w)"
        )

        for match in re.finditer(
            pattern,
            transcript,
            flags=re.IGNORECASE,
        ):
            detected.append({
                "word": match.group().lower(),
                "position": match.start(),
            })

    detected.sort(key=lambda item: item["position"])

    counts = Counter(
        item["word"] for item in detected
    )

    return {
        "total_filler_words": len(detected),
        "filler_word_counts": dict(counts),
        "detected_filler_words": detected,
    }
