import json
import re
import logging
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

from app.core.config import settings

logger = logging.getLogger("smarthire_ai.question_evaluator")

STOPWORDS = {
    "the", "and", "for", "that", "this", "with", "from", "your", "have", "are",
    "was", "were", "will", "would", "could", "should", "about", "into", "when",
    "what", "where", "which", "how", "why", "can", "you", "they", "their", "them",
    "our", "had", "has", "been", "being", "than", "then", "also", "some", "more",
    "most", "very", "just", "over", "under", "time", "tell", "describe", "explain",
    "walk", "give", "example", "share", "does", "did", "not", "but", "use", "used",
}

PROBLEM_SOLVING_MARKERS = [
    "because", "therefore", "trade-off", "tradeoff", "approach", "first", "second",
    "step", "measure", "benchmark", "profile", "debug", "diagnose", "optimize",
    "scale", "fallback", "cache", "index", "design", "compare", "advantage", "disadvantage",
]

# Targeted misconception checks (only flagged when clearly contradicted in candidate text)
KNOWN_MISCONCEPTIONS: List[Tuple[str, str, str]] = [
    (
        r"\btuple\b.{0,40}\bmutable\b|\btuples?\s+are\s+mutable\b",
        "Stated that tuples are mutable — in Python, tuples are immutable (lists are mutable).",
        "Python tuples are immutable; lists are mutable and support in-place modification.",
    ),
    (
        r"\blist\b.{0,40}\bimmutable\b|\blists?\s+are\s+immutable\b",
        "Stated that lists are immutable — in Python, lists are mutable.",
        "Python lists are mutable sequences; tuples are immutable.",
    ),
    (
        r"\bsql\b.{0,30}\bno\s+schema\b|\bmongodb\b.{0,30}\bstrict\s+sql\b",
        "Conflated SQL relational schemas with schemaless NoSQL document stores.",
        "SQL databases enforce relational schemas with ACID joins; NoSQL document DBs like MongoDB use flexible schemas.",
    ),
    (
        r"\breact\b.{0,35}\bhook.{0,25}\binside\s+(?:a\s+)?(?:loop|if|condition)\b",
        "Suggested calling React Hooks inside loops or conditionals — this violates the Rules of Hooks.",
        "Always call React Hooks at the top level of function components so hook call order stays deterministic.",
    ),
    (
        r"\bgil\b.{0,45}\btrue\s+parallelism\s+for\s+cpu\b",
        "Claimed Python threads under the GIL achieve true CPU parallelism.",
        "In CPython, the GIL prevents true parallel execution of Python bytecode across threads; use multiprocessing for CPU-bound work.",
    ),
]


def _content_tokens(text: str) -> List[str]:
    return [
        w for w in re.findall(r"\b[a-zA-Z0-9_+#.-]{2,}\b", (text or "").lower())
        if w not in STOPWORDS and len(w) >= 3
    ]


def _clamp10(val: float) -> float:
    return round(max(0.0, min(10.0, float(val))), 1)


def _status_from_score(score_10: float, is_answered: bool) -> str:
    if not is_answered:
        return "Unanswered"
    if score_10 >= 7.5:
        return "Correct"
    if score_10 >= 4.0:
        return "Partially Correct"
    return "Incorrect"


class QuestionAnswerEvaluatorService:
    """
    Evaluates each candidate answer against the actual question asked during a mock interview.

    Uses configured LLM provider (GEMINI_API_KEY / OPENAI_API_KEY) when available.
    When no external LLM key is configured, runs a transparent, deterministic rubric evaluator
    (explicitly labeled `deterministic_rubric` — never faking LLM output) and includes an
    `ai_provider_notice` explaining what environment configuration is required for LLM grading.
    """

    @staticmethod
    def get_provider_status() -> Dict[str, Any]:
        provider = (settings.AI_PROVIDER or "auto").lower().strip()
        has_gemini = bool(settings.GEMINI_API_KEY)
        has_openai = bool(settings.OPENAI_API_KEY)
        if provider in ("auto", "gemini") and has_gemini:
            return {
                "external_ai_configured": True,
                "active_provider": f"gemini ({settings.AI_MODEL or 'gemini-1.5-flash'})",
                "notice": None,
            }
        if provider in ("auto", "openai") and has_openai:
            return {
                "external_ai_configured": True,
                "active_provider": f"openai ({settings.AI_MODEL or 'gpt-4o-mini'})",
                "notice": None,
            }
        return {
            "external_ai_configured": False,
            "active_provider": "deterministic_rubric",
            "notice": (
                "No external AI provider key (GEMINI_API_KEY or OPENAI_API_KEY) is configured in backend/.env. "
                "Using transparent deterministic rubric evaluation instead of simulated LLM feedback. "
                "Set GEMINI_API_KEY or OPENAI_API_KEY (and AI_PROVIDER='gemini' or 'openai') in backend/.env "
                "to enable semantic LLM-powered answer evaluation."
            ),
        }

    @classmethod
    def evaluate_question(
        cls,
        question_index: int,
        question_text: str,
        candidate_answer: str,
        category: str = "Technical",
        difficulty: str = "Intermediate",
        related_skill: str = "",
        expected_answer_points: Optional[List[str]] = None,
        question_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        answer = (candidate_answer or "").strip()
        expected_points = [str(p).strip() for p in (expected_answer_points or []) if str(p).strip()]

        # Strict rule: Never assume an unanswered question is correct or award marks
        if not answer or len(re.findall(r"\b\w+\b", answer)) == 0:
            required_concepts = expected_points or ([related_skill] if related_skill else [category])
            return {
                "question_index": question_index,
                "question_key": question_key,
                "question_text": question_text,
                "category": category,
                "difficulty": difficulty,
                "related_skill": related_skill or category,
                "candidate_answer": "",
                "evaluation_status": "Unanswered",
                "score_out_of_10": 0.0,
                "criteria_scores": {
                    "technical_correctness": 0.0,
                    "answer_relevance": 0.0,
                    "conceptual_understanding": 0.0,
                    "completeness": 0.0,
                    "explanation_quality": 0.0,
                    "problem_solving": 0.0,
                },
                "what_went_well": [],
                "what_was_missing": ["No answer was submitted for this question."] + required_concepts[:3],
                "technical_mistakes": [],
                "required_concepts": required_concepts,
                "improved_sample_answer": cls._build_reference_sample_answer(
                    question_text, related_skill, required_concepts
                ),
                "improvement_suggestions": [
                    "Attempt every question—even a partial explanation with your reasoning is better than leaving it blank.",
                    f"Focus on covering: {', '.join(required_concepts[:3])}.",
                ],
                "evaluation_source": "unanswered_guard",
            }

        # Try configured LLM provider first
        provider = (settings.AI_PROVIDER or "auto").lower().strip()
        if provider in ("auto", "gemini") and settings.GEMINI_API_KEY:
            llm_res = cls._evaluate_with_gemini(
                question_text, answer, category, difficulty, related_skill, expected_points
            )
            if llm_res:
                llm_res.update({
                    "question_index": question_index,
                    "question_key": question_key,
                    "question_text": question_text,
                    "category": category,
                    "difficulty": difficulty,
                    "related_skill": related_skill or category,
                    "candidate_answer": answer,
                })
                return llm_res

        if provider in ("auto", "openai") and settings.OPENAI_API_KEY:
            llm_res = cls._evaluate_with_openai(
                question_text, answer, category, difficulty, related_skill, expected_points
            )
            if llm_res:
                llm_res.update({
                    "question_index": question_index,
                    "question_key": question_key,
                    "question_text": question_text,
                    "category": category,
                    "difficulty": difficulty,
                    "related_skill": related_skill or category,
                    "candidate_answer": answer,
                })
                return llm_res

        # Transparent deterministic rubric evaluation
        return cls._evaluate_with_rubric(
            question_index=question_index,
            question_key=question_key,
            question_text=question_text,
            answer=answer,
            category=category,
            difficulty=difficulty,
            related_skill=related_skill,
            expected_points=expected_points,
        )

    @classmethod
    def _evaluate_with_rubric(
        cls,
        question_index: int,
        question_key: Optional[str],
        question_text: str,
        answer: str,
        category: str,
        difficulty: str,
        related_skill: str,
        expected_points: List[str],
    ) -> Dict[str, Any]:
        ans_lower = answer.lower()
        words = re.findall(r"\b[A-Za-z0-9_+#.-]+\b", answer)
        word_count = len(words)

        q_tokens = set(_content_tokens(question_text))
        a_tokens = set(_content_tokens(answer))

        # Check expected rubric points coverage directly against actual answer
        matched_points: List[str] = []
        missing_points: List[str] = []
        for pt in expected_points:
            pt_tokens = set(_content_tokens(pt))
            if not pt_tokens:
                continue
            hits = len(pt_tokens.intersection(a_tokens))
            if hits >= max(1, round(len(pt_tokens) * 0.3)):
                matched_points.append(pt)
            else:
                missing_points.append(pt)

        # Detect clear technical mistakes (only when negated/contradicted)
        mistakes: List[str] = []
        extra_concepts: List[str] = []
        for pattern, mistake_msg, correction in KNOWN_MISCONCEPTIONS:
            if re.search(pattern, ans_lower, re.IGNORECASE):
                mistakes.append(mistake_msg)
                extra_concepts.append(correction)

        # 1. Answer Relevance (0-10)
        if q_tokens:
            rel_ratio = len(q_tokens.intersection(a_tokens)) / len(q_tokens)
            relevance = _clamp10(2.0 + rel_ratio * 10.0) if word_count >= 5 else _clamp10(rel_ratio * 6.0)
        else:
            relevance = 5.0 if word_count >= 15 else 2.5

        # 2. Conceptual Understanding (0-10)
        if expected_points:
            concept_ratio = len(matched_points) / len(expected_points)
            conceptual = _clamp10(1.5 + concept_ratio * 8.5)
        else:
            conceptual = _clamp10(min(8.5, 2.0 + len(q_tokens.intersection(a_tokens)) * 1.3))
        if related_skill and related_skill.lower() in ans_lower:
            conceptual = _clamp10(conceptual + 1.0)

        # 3. Technical Correctness (0-10) — penalized sharply for detected mistakes
        technical = _clamp10((conceptual * 0.65 + relevance * 0.35) - len(mistakes) * 3.5)

        # 4. Completeness (0-10)
        if word_count < 8:
            completeness = 1.5
        elif word_count < 20:
            completeness = 3.5
        elif word_count < 45:
            completeness = 6.0
        elif word_count <= 250:
            completeness = 8.2
        else:
            completeness = 7.4
        if expected_points:
            completeness = _clamp10(completeness * 0.55 + (len(matched_points) / len(expected_points)) * 4.5)
        else:
            completeness = _clamp10(completeness)

        # 5. Explanation Quality (0-10)
        sentences = [s.strip() for s in re.split(r"[.!?]+", answer) if s.strip()]
        num_sent = max(1, len(sentences))
        avg_len = word_count / num_sent
        if 8 <= avg_len <= 24 and num_sent >= 2:
            explanation = 8.5
        elif num_sent >= 2:
            explanation = 7.0
        elif word_count >= 12:
            explanation = 5.5
        else:
            explanation = 3.0
        explanation = _clamp10(explanation)

        # 6. Problem-Solving Approach (0-10)
        ps_hits = sum(1 for m in PROBLEM_SOLVING_MARKERS if m in ans_lower)
        problem_solving = _clamp10(min(9.5, 2.5 + ps_hits * 1.4)) if word_count >= 10 else 1.5

        criteria = {
            "technical_correctness": technical,
            "answer_relevance": relevance,
            "conceptual_understanding": conceptual,
            "completeness": completeness,
            "explanation_quality": explanation,
            "problem_solving": problem_solving,
        }

        score_10 = _clamp10(
            technical * 0.28
            + relevance * 0.20
            + conceptual * 0.20
            + completeness * 0.14
            + explanation * 0.10
            + problem_solving * 0.08
        )
        # If there is a blatant mistake and very weak coverage, cap below Correct
        if mistakes and score_10 >= 7.5:
            score_10 = 6.5

        eval_status = _status_from_score(score_10, is_answered=True)

        # Build specific, answer-grounded feedback
        what_went_well: List[str] = []
        if relevance >= 6.5:
            what_went_well.append("Directly addressed key terms from the interview question.")
        for mp in matched_points[:3]:
            what_went_well.append(f"Covered expected concept: {mp}")
        if explanation >= 7.0:
            what_went_well.append("Structured the explanation across multiple clear sentences.")
        if problem_solving >= 6.5:
            what_went_well.append("Demonstrated reasoning/trade-off thinking in the explanation.")
        if not what_went_well:
            what_went_well.append("Submitted a response to the question.")

        what_was_missing: List[str] = list(missing_points)
        if word_count < 25:
            what_was_missing.append(f"Answer depth is brief ({word_count} words); add concrete detail or an example.")
        if problem_solving < 5.0 and category.lower() in ("technical", "project-based", "skill-based"):
            what_was_missing.append("Missing reasoning about trade-offs, edge cases, or how you would apply it.")

        required_concepts = expected_points + extra_concepts
        if not required_concepts:
            required_concepts = [related_skill] if related_skill else [category]

        suggestions: List[str] = []
        if mistakes:
            suggestions.append(f"Review and correct the misconception: {mistakes[0]}")
        if missing_points:
            suggestions.append(f"Explicitly cover: {'; '.join(missing_points[:2])}.")
        if word_count < 30:
            suggestions.append("Expand your answer to 3–5 clear sentences including a brief real-world or project example.")
        if problem_solving < 6.0:
            suggestions.append("Explain *why* a concept or approach works and mention at least one trade-off or practical use case.")
        if not suggestions:
            suggestions.append("Add a brief measurable example from one of your projects to make the answer even stronger.")

        return {
            "question_index": question_index,
            "question_key": question_key,
            "question_text": question_text,
            "category": category,
            "difficulty": difficulty,
            "related_skill": related_skill or category,
            "candidate_answer": answer,
            "evaluation_status": eval_status,
            "score_out_of_10": score_10,
            "criteria_scores": criteria,
            "what_went_well": what_went_well,
            "what_was_missing": what_was_missing,
            "technical_mistakes": mistakes,
            "required_concepts": required_concepts,
            "improved_sample_answer": cls._build_reference_sample_answer(
                question_text, related_skill, required_concepts
            ),
            "improvement_suggestions": suggestions,
            "evaluation_source": "deterministic_rubric",
        }

    @staticmethod
    def _build_reference_sample_answer(
        question_text: str,
        related_skill: str,
        required_concepts: List[str],
    ) -> str:
        topic = related_skill or "this topic"
        if required_concepts:
            bullets = " ".join(f"({i+1}) {c.rstrip('.')}." for i, c in enumerate(required_concepts[:3]))
            return (
                f"[Reference Guide — {topic}] A strong answer directly addresses the question by covering: "
                f"{bullets} Finally, ground it in one concrete example from a project or production experience, "
                f"explaining the trade-off and outcome."
            )
        return (
            f"[Reference Guide — {topic}] Define the core concept clearly, explain how it works internally, "
            f"compare trade-offs or alternatives, and illustrate it with one hands-on example."
        )

    @classmethod
    def _parse_llm_json(cls, raw_text: str) -> Optional[Dict[str, Any]]:
        clean = re.sub(r"^```json\s*", "", (raw_text or "").strip(), flags=re.MULTILINE)
        clean = re.sub(r"```$", "", clean.strip(), flags=re.MULTILINE)
        data = json.loads(clean)
        if not isinstance(data, dict) or "score_out_of_10" not in data:
            return None
        return data

    @classmethod
    def _evaluate_with_gemini(
        cls,
        question_text: str,
        answer: str,
        category: str,
        difficulty: str,
        related_skill: str,
        expected_points: List[str],
    ) -> Optional[Dict[str, Any]]:
        api_key = settings.GEMINI_API_KEY
        if not api_key:
            return None
        model = settings.AI_MODEL or "gemini-1.5-flash"
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        prompt = f"""Evaluate this mock interview answer honestly. Do NOT invent content the candidate did not say.
Question ({category}, {difficulty}, skill: {related_skill}): {question_text}
Expected concepts: {json.dumps(expected_points)}
Candidate's actual answer: {answer}

Return ONLY valid JSON:
{{
  "evaluation_status": "Correct | Partially Correct | Incorrect",
  "score_out_of_10": 0-10 number,
  "criteria_scores": {{
    "technical_correctness": 0-10,
    "answer_relevance": 0-10,
    "conceptual_understanding": 0-10,
    "completeness": 0-10,
    "explanation_quality": 0-10,
    "problem_solving": 0-10
  }},
  "what_went_well": ["..."],
  "what_was_missing": ["..."],
  "technical_mistakes": ["..."],
  "required_concepts": ["..."],
  "improved_sample_answer": "...",
  "improvement_suggestions": ["..."]
}}"""
        body = json.dumps({"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.2}}).encode("utf-8")
        req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
                txt = payload["candidates"][0]["content"]["parts"][0]["text"]
                parsed = cls._parse_llm_json(txt)
                if parsed:
                    parsed["evaluation_source"] = f"gemini ({model})"
                    return parsed
        except Exception as exc:
            logger.warning(f"Gemini answer evaluation failed ({exc}); falling back to deterministic_rubric.")
        return None

    @classmethod
    def _evaluate_with_openai(
        cls,
        question_text: str,
        answer: str,
        category: str,
        difficulty: str,
        related_skill: str,
        expected_points: List[str],
    ) -> Optional[Dict[str, Any]]:
        api_key = settings.OPENAI_API_KEY
        if not api_key:
            return None
        model = settings.AI_MODEL or "gpt-4o-mini"
        url = "https://api.openai.com/v1/chat/completions"
        prompt = f"""Evaluate this mock interview answer honestly. Do NOT invent content the candidate did not say.
Question ({category}, {difficulty}, skill: {related_skill}): {question_text}
Expected concepts: {json.dumps(expected_points)}
Candidate's actual answer: {answer}

Return ONLY valid JSON with keys: evaluation_status, score_out_of_10, criteria_scores, what_went_well, what_was_missing, technical_mistakes, required_concepts, improved_sample_answer, improvement_suggestions."""
        body = json.dumps({"model": model, "messages": [{"role": "user", "content": prompt}], "temperature": 0.2}).encode("utf-8")
        req = urllib.request.Request(
            url, data=body,
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
                txt = payload["choices"][0]["message"]["content"]
                parsed = cls._parse_llm_json(txt)
                if parsed:
                    parsed["evaluation_source"] = f"openai ({model})"
                    return parsed
        except Exception as exc:
            logger.warning(f"OpenAI answer evaluation failed ({exc}); falling back to deterministic_rubric.")
        return None
