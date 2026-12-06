import re


def evaluate_spoken_clarity(word_details):
    """
    Compute a practice-only pronunciation & spoken clarity score (0-100)
    from local Whisper word-level acoustic probabilities and CMUdict lexical coverage.
    Returns None when word-level acoustic details are unavailable.
    """
    if not word_details:
        return None

    try:
        import pronouncing
    except ImportError:
        pronouncing = None

    probabilities = []
    alpha_words = []
    for item in word_details:
        prob = item.get("probability")
        if prob is not None:
            probabilities.append(max(0.0, min(1.0, float(prob))))
        raw_word = str(item.get("word") or "")
        cleaned = re.sub(r"[^a-zA-Z']", "", raw_word).strip("'").lower()
        if len(cleaned) >= 2:
            alpha_words.append(cleaned)

    if not probabilities:
        return None

    mean_acoustic = (sum(probabilities) / len(probabilities)) * 100.0
    if pronouncing is not None and alpha_words:
        recognized = sum(1 for w in alpha_words if pronouncing.phones_for_word(w))
        lexical_coverage = (recognized / len(alpha_words)) * 100.0
        score = mean_acoustic * 0.65 + lexical_coverage * 0.35
    else:
        lexical_coverage = None
        score = mean_acoustic

    return {
        "pronunciation_supported": True,
        "pronunciation_score": round(max(0.0, min(100.0, score)), 2),
        "mean_word_confidence": round(mean_acoustic, 2),
        "lexical_coverage": round(lexical_coverage, 2) if lexical_coverage is not None else None,
        "method": "whisper_word_clarity_and_cmudict_coverage",
        "disclaimer": (
            "Practice-only spoken clarity indicator derived from local Whisper word "
            "probabilities and CMUdict lexical coverage; does not grade accents or "
            "replace a human speech coach."
        ),
    }
