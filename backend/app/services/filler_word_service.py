import re
import json
from collections import Counter
from typing import Dict, Any, List, Optional


# Core filler phrases (multi-word checked first so "so yeah" isn't double-counted as "so")
MULTI_WORD_FILLERS = [
    "you know",
    "so yeah",
    "i mean",
    "kind of",
    "sort of",
]

# Single-word filler terms with optional context-aware patterns
SINGLE_WORD_FILLERS = [
    "um",
    "uh",
    "er",
    "ah",
    "umm",
    "uhh",
    "like",
    "actually",
    "basically",
    "literally",
    "so",
    "right",
]

# Canonical normalization (e.g. umm -> um, uhh -> uh)
CANONICAL_MAP = {
    "umm": "um",
    "uhh": "uh",
}

# Tailored coaching tips per filler word
WORD_SPECIFIC_TIPS: Dict[str, str] = {
    "um": "Replace 'um' with a confident 1-second silent pause while organizing your next thought.",
    "uh": "Take a brief breath through your nose instead of vocalizing 'uh' between clauses.",
    "like": "Cut filler 'like' by naming concrete specifics directly (e.g., instead of 'it was like fast', say 'it reduced latency by 30%').",
    "actually": "Remove unnecessary 'actually' unless you are explicitly correcting a misconception—direct statements sound more authoritative.",
    "basically": "Skip 'basically' at the start of technical explanations; lead with the core architectural takeaway.",
    "you know": "Replace 'you know' with a concise check-in or simply end the sentence cleanly to convey confidence.",
    "so": "Avoid starting every answer with 'So...'. Begin directly with the context or main point of your story.",
    "literally": "Use concrete metrics instead of 'literally' to emphasize technical scale or impact.",
    "sort of": "Swap hedging phrases like 'sort of' with decisive verbs such as 'implemented', 'led', or 'designed'.",
    "kind of": "Eliminate 'kind of' when describing your ownership so interviewers clearly see your direct contribution.",
    "i mean": "Pause and rephrase cleanly instead of saying 'I mean' mid-sentence.",
    "right": "Finish your thought with a period tone rather than seeking confirmation with trailing 'right?'.",
    "so yeah": "Close answers with a crisp summary of the measurable result instead of 'so yeah'.",
}


class FillerWordDetectionService:
    """
    AI-assisted, context-aware Filler Word Detection & Fluency Analysis Service.
    Evaluates transcribed interview answers for hesitation fillers and discourse
    hedges, computes counts/frequencies/percentages, and generates tailored
    coaching feedback.
    """

    @staticmethod
    def _count_words(text: str) -> int:
        return len(re.findall(r"\b[A-Za-z0-9'-]+\b", text or ""))

    @staticmethod
    def _is_contextual_filler(word: str, text_lower: str, start: int, end: int) -> bool:
        """
        Applies lightweight contextual disambiguation for ambiguous words
        like 'so', 'like', and 'right' to avoid flagging legitimate grammar.
        """
        before = text_lower[max(0, start - 20):start]
        after = text_lower[end:min(len(text_lower), end + 20)]

        if word == "like":
            # Likely literal verb/comparison: "I like Python", "would like to", "looks like", "such as"
            if re.search(r"\b(i|we|they|would|really|also|don't|do)\s+$", before):
                return False
            if re.search(r"^\s+to\b", after):
                return False
            return True

        if word == "so":
            # Skip conjunctions like "so that", "so we can", "do so", "or so"
            if re.search(r"^\s+that\b", after):
                return False
            if re.search(r"\b(do|even|just|or|not|also)\s+$", before):
                return False
            # Count as filler at sentence start, after comma/pause, before comma, or repeated
            at_start = start == 0 or bool(re.search(r"[.!?]\s*$", before))
            paused_after = bool(re.match(r"^\s*[,;—-]", after))
            paused_before = bool(re.search(r"[,;—-]\s*$", before))
            if at_start or paused_after or paused_before:
                return True
            # Mild discourse filler if used with hesitation cues
            if re.match(r"^\s+(um|uh|like|basically|actually|yeah)\b", after):
                return True
            return False

        if word == "right":
            # Skip directional/correctness usage: "right away", "the right approach", "right now"
            if re.search(r"\b(the|a|that's|is|was|all)\s+$", before):
                return False
            if re.search(r"^\s+(away|now|track|answer|solution|approach|tool|time)\b", after):
                return False
            return bool(re.search(r"[,;—-]\s*$", before) or re.match(r"^\s*[?,!.]", after))

        return True

    @classmethod
    def analyze_text(cls, transcript: str, duration_seconds: float = 0.0) -> Dict[str, Any]:
        """
        Detects filler words in a single transcript string and computes metrics + coaching feedback.
        """
        raw_text = (transcript or "").strip()
        total_words = cls._count_words(raw_text)
        text_lower = raw_text.lower()

        if not raw_text or total_words == 0:
            return {
                "total_words": 0,
                "total_filler_words": 0,
                "filler_percentage": 0.0,
                "fillers_per_minute": 0.0,
                "severity_level": "excellent",
                "filler_frequency": {},
                "most_frequent_fillers": [],
                "suggestions": [
                    "No spoken words were found to analyze. Record or enter an interview answer to receive filler-word insights."
                ],
                "ai_summary": "No transcript content available for filler-word analysis.",
            }

        counts: Counter = Counter()
        occupied_spans: List[tuple] = []

        def overlaps(s: int, e: int) -> bool:
            return any(not (e <= os_ or s >= oe_) for os_, oe_ in occupied_spans)

        # 1. Detect multi-word fillers first
        for phrase in MULTI_WORD_FILLERS:
            pattern = r"\b" + re.escape(phrase) + r"\b"
            for m in re.finditer(pattern, text_lower):
                if not overlaps(m.start(), m.end()):
                    counts[phrase] += 1
                    occupied_spans.append((m.start(), m.end()))

        # 2. Detect single-word fillers
        for word in SINGLE_WORD_FILLERS:
            pattern = r"\b" + re.escape(word) + r"\b"
            for m in re.finditer(pattern, text_lower):
                if overlaps(m.start(), m.end()):
                    continue
                canonical = CANONICAL_MAP.get(word, word)
                if cls._is_contextual_filler(canonical, text_lower, m.start(), m.end()):
                    counts[canonical] += 1
                    occupied_spans.append((m.start(), m.end()))

        total_fillers = sum(counts.values())
        filler_pct = round((total_fillers / max(total_words, 1)) * 100, 2)

        effective_minutes = (duration_seconds / 60.0) if duration_seconds and duration_seconds > 0 else 0.0
        fillers_per_min = round(total_fillers / effective_minutes, 2) if effective_minutes > 0 else 0.0

        # Sort frequency descending
        sorted_items = counts.most_common()
        filler_frequency = {word: cnt for word, cnt in sorted_items}
        most_frequent = [
            {
                "word": word,
                "count": cnt,
                "percentage_of_fillers": round((cnt / max(total_fillers, 1)) * 100, 1),
                "rate_per_100_words": round((cnt / max(total_words, 1)) * 100, 2),
            }
            for word, cnt in sorted_items[:7]
        ]

        severity = cls._classify_severity(filler_pct)
        suggestions = cls._build_suggestions(sorted_items, filler_pct, total_fillers, total_words)
        ai_summary = cls._build_summary(total_fillers, total_words, filler_pct, severity, sorted_items)

        return {
            "total_words": total_words,
            "total_filler_words": total_fillers,
            "filler_percentage": filler_pct,
            "fillers_per_minute": fillers_per_min,
            "severity_level": severity,
            "filler_frequency": filler_frequency,
            "most_frequent_fillers": most_frequent,
            "suggestions": suggestions,
            "ai_summary": ai_summary,
        }

    @classmethod
    def analyze_session_answers(cls, answers: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Aggregates filler-word detection across all answers in an interview session.
        Each item in `answers` should contain `transcript` and optional `duration_seconds`.
        """
        total_words = 0
        total_duration = 0.0
        agg_counts: Counter = Counter()

        for ans in answers:
            transcript = ans.get("transcript") or ""
            dur = float(ans.get("duration_seconds") or 0.0)
            res = cls.analyze_text(transcript, dur)
            total_words += res["total_words"]
            total_duration += dur
            for word, cnt in res["filler_frequency"].items():
                agg_counts[word] += cnt

        total_fillers = sum(agg_counts.values())
        filler_pct = round((total_fillers / max(total_words, 1)) * 100, 2) if total_words > 0 else 0.0
        fillers_per_min = round(total_fillers / (total_duration / 60.0), 2) if total_duration > 0 else 0.0

        sorted_items = agg_counts.most_common()
        filler_frequency = {word: cnt for word, cnt in sorted_items}
        most_frequent = [
            {
                "word": word,
                "count": cnt,
                "percentage_of_fillers": round((cnt / max(total_fillers, 1)) * 100, 1),
                "rate_per_100_words": round((cnt / max(total_words, 1)) * 100, 2),
            }
            for word, cnt in sorted_items[:7]
        ]

        severity = cls._classify_severity(filler_pct)
        suggestions = cls._build_suggestions(sorted_items, filler_pct, total_fillers, total_words)
        ai_summary = cls._build_summary(total_fillers, total_words, filler_pct, severity, sorted_items)

        return {
            "total_words": total_words,
            "total_filler_words": total_fillers,
            "filler_percentage": filler_pct,
            "fillers_per_minute": fillers_per_min,
            "severity_level": severity,
            "filler_frequency": filler_frequency,
            "most_frequent_fillers": most_frequent,
            "suggestions": suggestions,
            "ai_summary": ai_summary,
        }

    @staticmethod
    def _classify_severity(filler_pct: float) -> str:
        if filler_pct < 1.5:
            return "excellent"
        if filler_pct < 3.0:
            return "good"
        if filler_pct < 6.0:
            return "moderate"
        return "high"

    @staticmethod
    def _build_suggestions(
        sorted_items: List[tuple],
        filler_pct: float,
        total_fillers: int,
        total_words: int,
    ) -> List[str]:
        suggestions: List[str] = []

        if total_words == 0:
            return ["Submit or record interview answers to generate personalized fluency feedback."]

        if total_fillers == 0:
            return [
                "Outstanding verbal polish! Zero filler words were detected across your responses.",
                "Maintain this crisp pacing and tactical pausing even during difficult system design follow-ups.",
            ]

        # Word-specific coaching for top 3 most frequent fillers
        for word, _ in sorted_items[:3]:
            tip = WORD_SPECIFIC_TIPS.get(word)
            if tip:
                suggestions.append(tip)

        # Overall pacing & habit suggestions based on severity
        if filler_pct >= 6.0:
            suggestions.append(
                "Practice the 2-second silent pause rule: whenever you feel a sentence stalling, pause silently instead of speaking a filler word."
            )
            suggestions.append(
                "Slow down your speaking cadence to 120–145 WPM; rapid thinking under pressure often triggers filler clusters."
            )
        elif filler_pct >= 3.0:
            suggestions.append(
                "Structure answers using STAR (Situation, Task, Action, Result) bullet points mentally to reduce mid-answer hesitation."
            )
        else:
            suggestions.append(
                "Your filler-word rate is within a strong professional range—keep reinforcing brief pauses before presenting key metrics."
            )

        return suggestions

    @staticmethod
    def _build_summary(
        total_fillers: int,
        total_words: int,
        filler_pct: float,
        severity: str,
        sorted_items: List[tuple],
    ) -> str:
        if total_words == 0:
            return "No transcript words available for analysis."
        if total_fillers == 0:
            return f"Analyzed {total_words} spoken words with 0 filler words detected (0.0%). Your delivery is clear and executive-ready."

        top_str = ", ".join(f"'{w}' ({c}x)" for w, c in sorted_items[:3])
        rating_label = {
            "excellent": "Excellent fluency",
            "good": "Good fluency",
            "moderate": "Moderate filler usage",
            "high": "High filler usage",
        }.get(severity, "Analyzed")

        return (
            f"{rating_label}: detected {total_fillers} filler word{'s' if total_fillers != 1 else ''} "
            f"out of {total_words} spoken words ({filler_pct}%). "
            f"Most frequent: {top_str}."
        )
