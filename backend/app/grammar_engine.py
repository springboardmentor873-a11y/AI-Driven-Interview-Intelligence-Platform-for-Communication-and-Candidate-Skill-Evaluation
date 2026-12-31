"""Advanced grammar & expression assessment.

Supports a self-hosted LanguageTool HTTP service (LANGUATOOL_URL) with a reliable,
zero-Java structural Python fallback detecting all 7 core grammar categories while
preserving candidate meaning and accounting for natural spoken-language patterns.
"""
from __future__ import annotations

import logging
import re
from collections import Counter
import httpx
from .config import settings

log = logging.getLogger("smarthire.grammar")

CATEGORY_LABELS = {
    "subject_verb_agreement": "Subject-Verb Agreement",
    "tense_usage": "Incorrect Tense Usage",
    "article_preposition": "Article / Preposition Error",
    "sentence_structure": "Sentence Structure",
    "word_usage": "Incorrect Word Usage",
    "repetitive_expressions": "Repetitive Expression",
    "sentence_fragments": "Sentence Fragment",
}

A_EXCEPTIONS = (
    "user", "unit", "unique", "universal", "university", "one", "once",
    "use", "useful", "usage", "european", "uniform", "utility",
)
AN_EXCEPTIONS = (
    "hour", "honest", "honor", "heir", "html", "http", "https",
    "sql", "ml", "nlp", "llm", "hr", "fbi", "mba", "api",
)


def _split_sentences(text: str) -> list[str]:
    parts = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text.strip()) if s.strip()]
    return parts if parts else ([text.strip()] if text.strip() else [])


def _map_lt_category(rule_id: str, cat_id: str, msg: str) -> str:
    r = f"{rule_id} {cat_id} {msg}".lower()
    if "agree" in r or "subject" in r or "singular" in r or "plural" in r:
        return "subject_verb_agreement"
    if "tense" in r or "past" in r or "verb_form" in r:
        return "tense_usage"
    if "article" in r or "a_an" in r or "preposition" in r or "determiner" in r:
        return "article_preposition"
    if "repeat" in r or "redundan" in r or "duplicat" in r:
        return "repetitive_expressions"
    if "fragment" in r:
        return "sentence_fragments"
    if "word" in r or "confus" in r or "typo" in r:
        return "word_usage"
    return "sentence_structure"


def _languagetool_check(text: str, is_spoken: bool) -> dict | None:
    lt_url = getattr(settings, "languagetool_url", "").strip()
    if not lt_url:
        return None
    endpoint = lt_url if lt_url.endswith("/v2/check") else f"{lt_url.rstrip('/')}/v2/check"
    try:
        r = httpx.post(
            endpoint,
            data={"text": text[:6000], "language": "en-US"},
            timeout=4.0,
        )
        if r.status_code != 200:
            return None
        matches = r.json().get("matches", [])
    except Exception as e:
        log.info("LanguageTool unreachable (%s); using structural fallback", e)
        return None

    detailed: list[dict] = []
    for m in matches:
        rule_id = (m.get("rule") or {}).get("id", "")
        cat_id = ((m.get("rule") or {}).get("category") or {}).get("id", "")
        msg = m.get("message", "")
        offset = int(m.get("offset", 0))
        length = int(m.get("length", 0))
        span = text[offset : offset + length]
        # Account for spoken transcription artifacts (ignore capitalization / filler nits)
        if is_spoken and ("UPPERCASE" in rule_id or span.lower() in {"um", "uh", "er", "erm"}):
            continue
        reps = [rp.get("value", "") for rp in (m.get("replacements") or []) if rp.get("value")]
        sug = reps[0] if reps else ""
        sent = (m.get("sentence") or text).strip()
        corrected = sent
        if span and sug and span in sent:
            corrected = sent.replace(span, sug, 1)
        cat = _map_lt_category(rule_id, cat_id, msg)
        detailed.append({
            "category": cat,
            "label": CATEGORY_LABELS[cat],
            "original_sentence": sent,
            "highlighted_span": span,
            "corrected_sentence": corrected,
            "explanation": msg,
        })
        if len(detailed) >= 10:
            break

    words = re.findall(r"[A-Za-z']+", text)
    n = max(12, len(words))
    score = round(max(0.0, min(100.0, 100.0 - (len(detailed) / n) * 350.0)), 1)
    return {
        "grammar_score": score,
        "grammar_issue_count": len(detailed),
        "grammar_issues": [f"{d['label']}: '{d['highlighted_span']}' -> {d['explanation']}" for d in detailed[:8]],
        "grammar_details": detailed,
        "grammar_method": "languagetool_http",
    }


def analyze_grammar_detailed(transcript: str, input_mode: str = "typed") -> dict:
    """Analyze grammar with self-hosted LanguageTool if configured, else deterministic structural NLP."""
    text = (transcript or "").strip()
    words = re.findall(r"[A-Za-z']+", text)
    n = len(words)
    if n < 5:
        return {
            "grammar_score": None,
            "grammar_issue_count": 0,
            "grammar_issues": [],
            "grammar_details": [],
            "grammar_method": "insufficient_evidence",
        }

    is_spoken = input_mode == "spoken"
    lt_res = _languagetool_check(text, is_spoken)
    if lt_res is not None:
        return lt_res

    details: list[dict] = []
    seen_keys: set[tuple[str, str, str]] = set()
    sentences = _split_sentences(text)

    def add_issue(cat: str, sent: str, span: str, corrected: str, explanation: str):
        key = (cat, sent, span.lower())
        if len(details) >= 10 or key in seen_keys:
            return
        seen_keys.add(key)
        details.append({
            "category": cat,
            "label": CATEGORY_LABELS[cat],
            "original_sentence": sent,
            "highlighted_span": span,
            "corrected_sentence": corrected,
            "explanation": explanation,
        })

    for sent in sentences:
        low = sent.lower()
        sw = re.findall(r"[A-Za-z']+", sent)

        # 1. Subject-verb agreement
        sv_rules = [
            (r"\b(he|she|it)\s+don't\b", lambda m: f"{m.group(1)} doesn't", "Use 'doesn't' with singular third-person subjects."),
            (r"\b(he|she|it)\s+(were|are)\b", lambda m: f"{m.group(1)} {'was' if m.group(2)=='were' else 'is'}", "Singular subject requires 'is' or 'was'."),
            (r"\b(he|she|it)\s+have\b", lambda m: f"{m.group(1)} has", "Singular subject requires 'has'."),
            (r"\b(they|we)\s+(is|was|has)\b", lambda m: f"{m.group(1)} {'are' if m.group(2)=='is' else 'were' if m.group(2)=='was' else 'have'}", "Plural subject requires a plural verb ('are', 'were', or 'have')."),
            (r"\bi\s+(is|are|has)\b", lambda m: f"I {'am' if m.group(1) in ('is','are') else 'have'}", "Pronoun 'I' takes 'am' or 'have'."),
            (r"\bthere\s+is\s+(many|several|multiple|lots)\b", lambda m: f"there are {m.group(1)}", "Use 'there are' before plural quantifiers."),
        ]
        for pat, rep_fn, expl in sv_rules:
            for m in re.finditer(pat, low):
                span = sent[m.start():m.end()]
                repl = rep_fn(m)
                add_issue("subject_verb_agreement", sent, span, sent[:m.start()] + repl + sent[m.end():], expl)

        # 2. Incorrect tense usage
        tense_rules = [
            (r"\b(did|didn't)\s+(went|took|wrote|built|made|gave|saw|ran)\b", {"went": "go", "took": "take", "wrote": "write", "built": "build", "made": "make", "gave": "give", "saw": "see", "ran": "run"}, "Use the base verb after 'did' / 'didn't'."),
            (r"\b(has|have|had)\s+(went|wrote|took|gave|saw|ran)\b", {"went": "gone", "wrote": "written", "took": "taken", "gave": "given", "saw": "seen", "ran": "run"}, "Use the past participle after 'has/have/had'."),
            (r"\byesterday\s+i\s+(go|build|make|work|deploy|test)\b", {"go": "went", "build": "built", "make": "made", "work": "worked", "deploy": "deployed", "test": "tested"}, "Use past tense when referring to 'yesterday'."),
        ]
        for pat, mapping, expl in tense_rules:
            for m in re.finditer(pat, low):
                span = sent[m.start():m.end()]
                if "yesterday" in pat:
                    fixed_v = mapping.get(m.group(1), m.group(1))
                    repl = f"yesterday I {fixed_v}"
                else:
                    fixed_v = mapping.get(m.group(2), m.group(2))
                    repl = f"{m.group(1)} {fixed_v}"
                add_issue("tense_usage", sent, span, sent[:m.start()] + repl + sent[m.end():], expl)

        # 3. Article & preposition errors
        for m in re.finditer(r"\ba\s+([aeiou][a-z]{2,})\b", low):
            if not m.group(1).startswith(A_EXCEPTIONS):
                span = sent[m.start():m.end()]
                add_issue("article_preposition", sent, span, sent[:m.start()] + f"an {m.group(1)}" + sent[m.end():], "Use 'an' before words starting with a vowel sound.")
        for m in re.finditer(r"\ban\s+([bcdfghjklmnpqrstvwxyz][a-z]{1,})\b", low):
            if not m.group(1).startswith(AN_EXCEPTIONS):
                span = sent[m.start():m.end()]
                add_issue("article_preposition", sent, span, sent[:m.start()] + f"a {m.group(1)}" + sent[m.end():], "Use 'a' before words starting with a consonant sound.")
        prep_rules = [
            (r"\bdiscuss\s+about\b", "discuss", "'Discuss' is transitive and does not need 'about'."),
            (r"\bdepend\s+of\b", "depend on", "Use 'depend on' rather than 'depend of'."),
            (r"\barrive\s+to\b", "arrive at", "Use 'arrive at' (a place) or 'arrive in' (a city/country)."),
        ]
        for pat, repl, expl in prep_rules:
            for m in re.finditer(pat, low):
                span = sent[m.start():m.end()]
                add_issue("article_preposition", sent, span, sent[:m.start()] + repl + sent[m.end():], expl)

        # 4. Word usage
        usage_rules = [
            (r"\btheir\s+(is|are|was|were)\b", lambda m: f"there {m.group(1)}", "Use 'there' (not possessive 'their') before 'is/are/was/were'."),
            (r"\b(more\s+better|most\s+fastest|more\s+faster)\b", lambda m: m.group(1).split()[-1], "Avoid double comparatives/superlatives."),
            (r"\byour\s+welcome\b", lambda _m: "you're welcome", "Use 'you're' (you are) instead of possessive 'your'."),
        ]
        for pat, rep_fn, expl in usage_rules:
            for m in re.finditer(pat, low):
                span = sent[m.start():m.end()]
                repl = rep_fn(m)
                add_issue("word_usage", sent, span, sent[:m.start()] + repl + sent[m.end():], expl)

        # 5. Repetitive consecutive words
        for m in re.finditer(r"\b([a-z]{2,})\s+\1\b", low):
            span = sent[m.start():m.end()]
            add_issue("repetitive_expressions", sent, span, sent[:m.start()] + m.group(1) + sent[m.end():], f"Repeated consecutive word '{m.group(1)}'.")

        # 6. Sentence structure & fragments
        if len(sw) > 55:
            add_issue("sentence_structure", sent, sent[:40] + "...", sent, "Long run-on sentence (>55 words). Split into shorter statements for clarity.")
        elif len(sw) >= 5 and sent[0].islower() and len(sentences) > 1 and not is_spoken:
            add_issue("sentence_structure", sent, sw[0], sent[0].upper() + sent[1:], "Capitalize the first word of each sentence.")
        elif (
            not is_spoken
            and len(sentences) > 1
            and 3 <= len(sw) <= 8
            and re.match(r"^(because|although|though|since|while|whereas|if)\b", low)
            and "," not in sent
        ):
            add_issue("sentence_fragments", sent, sent, sent, "Subordinate clause appears as a standalone fragment; attach it to a main clause.")

    # 7. Cross-sentence repetitive expressions (non-stop words used >= 4 times in short answers)
    freq = Counter(w.lower() for w in words if len(w) >= 5 and w.lower() not in {"using", "which", "there", "where", "about", "their"})
    for word, cnt in freq.most_common(2):
        if cnt >= 4 and n <= 90:
            add_issue(
                "repetitive_expressions",
                sentences[0],
                word,
                sentences[0],
                f"The expression '{word}' is repeated {cnt} times; varying vocabulary improves clarity.",
            )

    score = round(max(0.0, min(100.0, 100.0 - (len(details) / max(12, n)) * 350.0)), 1)
    return {
        "grammar_score": score,
        "grammar_issue_count": len(details),
        "grammar_issues": [f"{d['label']}: '{d['highlighted_span']}' -> {d['explanation']}" for d in details[:8]],
        "grammar_details": details,
        "grammar_method": "structural_nlp",
    }
