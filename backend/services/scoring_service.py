import json
import logging
from django.utils import timezone
from services.ai_service import get_groq_client, PREFERRED_MODELS
from services.speech_service import analyze_speech_communication

logger = logging.getLogger(__name__)


def compute_rating_label(overall_score):
    """
    Exact Performance Rating Rubric from SmartHire AI specification:
    90-100: Excellent
    75-89:  Good
    60-74:  Average
    40-59:  Needs Improvement
    < 40:   Poor
    """
    score = round(float(overall_score), 1)
    if score >= 90.0:
        return "Excellent"
    if score >= 75.0:
        return "Good"
    if score >= 60.0:
        return "Average"
    if score >= 40.0:
        return "Needs Improvement"
    return "Poor"


def compute_overall_score(communication, confidence, technical, professionalism):
    """
    Exact Overall Score Formula from SmartHire AI specification:
    Overall = Communication * 30% + Confidence * 25% + Technical Relevance * 30% + Professionalism * 15%
    """
    weighted = (
        float(communication) * 0.30
        + float(confidence) * 0.25
        + float(technical) * 0.30
        + float(professionalism) * 0.15
    )
    return round(max(0.0, min(100.0, weighted)), 1)


def _clamp_score(val, default=0.0):
    try:
        return round(max(0.0, min(100.0, float(val))), 1)
    except (TypeError, ValueError):
        return float(default)


def evaluate_interview_session(session):
    """
    Runs end-to-end Milestone 3 AI assessment across:
    1. Speech & Communication Analysis (30%)
    2. Emotion, Eye-Contact & Confidence Monitoring (25%)
    3. Technical Relevance & Answer Evaluation (30%)
    4. Professionalism, Time Management & Etiquette (15%)
    Saves per-question evaluation and InterviewEvaluation record on the session.
    """
    from interviews.models import InterviewEvaluation

    questions = list(session.questions.all().order_by("order"))
    total_q = len(questions)

    # 1. Ensure speech/communication metrics exist for every answered question
    comm_scores = []
    wpms = []
    filler_counts = {}
    total_fillers = 0
    total_words = 0
    hesitation_total = 0
    grammar_scores = []
    clarity_scores = []
    pronunciation_scores = []
    completeness_scores = []
    pace_scores = []
    filler_scores = []

    answered_questions = []
    for q in questions:
        effective_text = (q.transcript or q.candidate_answer or "").strip()
        if q.status == "answered" or effective_text:
            if not q.speech_analysis or q.speech_analysis.get("word_count", 0) == 0:
                q.speech_analysis = analyze_speech_communication(
                    transcript_text=effective_text,
                    duration_seconds=q.time_taken_seconds,
                    question_text=q.question_text,
                )
                q.save(update_fields=["speech_analysis"])

            sa = q.speech_analysis or {}
            comm_scores.append(float(sa.get("communication_score", 0.0)))
            if sa.get("wpm", 0) > 0:
                wpms.append(float(sa["wpm"]))
            total_words += int(sa.get("word_count", 0))
            total_fillers += int(sa.get("filler_count", 0))
            hesitation_total += int(sa.get("hesitation_repeats", 0))
            for fw, cnt in (sa.get("filler_words") or {}).items():
                filler_counts[fw] = filler_counts.get(fw, 0) + int(cnt)

            grammar_scores.append(float(sa.get("grammar_score", 0.0)))
            clarity_scores.append(float(sa.get("speech_clarity_score", 0.0)))
            pronunciation_scores.append(float(sa.get("pronunciation_score", 0.0)))
            completeness_scores.append(float(sa.get("response_completeness_score", 0.0)))
            pace_scores.append(float(sa.get("pace_score", 0.0)))
            filler_scores.append(float(sa.get("filler_score", 0.0)))
            answered_questions.append(q)

    answered_ratio = len(answered_questions) / max(total_q, 1)

    def _avg(lst, fallback=0.0):
        return round(sum(lst) / len(lst), 1) if lst else fallback

    avg_wpm = _avg(wpms, 0.0)
    speech_clarity = round(_avg(clarity_scores, 0.0) * (0.4 + 0.6 * answered_ratio), 1) if answered_questions else 0.0
    grammar_quality = round(_avg(grammar_scores, 0.0) * (0.4 + 0.6 * answered_ratio), 1) if answered_questions else 0.0
    filler_word_score = round(_avg(filler_scores, 0.0) * (0.4 + 0.6 * answered_ratio), 1) if answered_questions else 0.0
    speaking_pace_score = round(_avg(pace_scores, 0.0) * (0.4 + 0.6 * answered_ratio), 1) if answered_questions else 0.0
    pronunciation_eval = round(_avg(pronunciation_scores, 0.0) * (0.4 + 0.6 * answered_ratio), 1) if answered_questions else 0.0
    response_completeness_comm = round(_avg(completeness_scores, 0.0) * (0.3 + 0.7 * answered_ratio), 1) if answered_questions else 0.0

    communication_score = round(
        0.22 * speech_clarity
        + 0.22 * grammar_quality
        + 0.18 * filler_word_score
        + 0.18 * speaking_pace_score
        + 0.20 * response_completeness_comm,
        1,
    ) if answered_questions else 0.0

    # 2. Extract Behavioral / Eye-Contact / Emotion Monitoring Metrics -> Confidence Score (25%)
    mon = session.monitoring_metrics if isinstance(session.monitoring_metrics, dict) else {}
    has_vision = int(mon.get("total_frames_analyzed", 0)) > 0

    if has_vision:
        eye_contact_consistency = _clamp_score(mon.get("eye_contact_percentage", 70.0))
        attention_level = _clamp_score(mon.get("attention_percentage", 75.0))
        facial_engagement = _clamp_score(mon.get("engagement_score", 72.0))
        dominant_emotion = mon.get("dominant_emotion", "Neutral")
        emotion_distribution = mon.get("emotion_distribution", {})
    else:
        # Neutral baseline when candidate disabled camera/vision monitoring
        eye_contact_consistency = 65.0 if answered_questions else 0.0
        attention_level = 70.0 if answered_questions else 0.0
        facial_engagement = 65.0 if answered_questions else 0.0
        dominant_emotion = "Not Captured (Camera Off)"
        emotion_distribution = {}

    # Response hesitation metric combines filler/repetition hesitation and answer responsiveness
    filler_rate_session = (total_fillers / max(total_words, 1)) * 100.0 if total_words else 0.0
    hesitation_penalty = min(45.0, filler_rate_session * 3.0 + hesitation_total * 4.0)
    response_hesitation_score = round(max(25.0, 95.0 - hesitation_penalty) * (0.4 + 0.6 * answered_ratio), 1) if answered_questions else 0.0
    speaking_confidence = round(
        (0.55 * filler_word_score + 0.45 * speech_clarity) if answered_questions else 0.0,
        1,
    )

    confidence_score = round(
        0.25 * eye_contact_consistency
        + 0.20 * facial_engagement
        + 0.20 * response_hesitation_score
        + 0.20 * speaking_confidence
        + 0.15 * attention_level,
        1,
    ) if (answered_questions or has_vision) else 0.0

    # 3. Evaluate Technical Relevance (30%) & Professionalism (15%) + Detailed Feedback via Groq
    time_limit = max(int(session.time_limit_per_question or 120), 30)
    q_payload = []
    time_ratios = []
    for q in questions:
        effective_ans = (q.transcript or q.candidate_answer or "").strip()
        if q.time_taken_seconds > 0:
            time_ratios.append(q.time_taken_seconds / time_limit)
        q_payload.append({
            "question_id": q.id,
            "order": q.order,
            "question_text": q.question_text,
            "question_type": q.question_type,
            "expected_answer_points": q.expected_answer_points or [],
            "status": q.status,
            "candidate_response": effective_ans or "(Skipped / No verbal or written response)",
            "time_taken_seconds": q.time_taken_seconds,
            "wpm": (q.speech_analysis or {}).get("wpm", 0),
            "filler_count": (q.speech_analysis or {}).get("filler_count", 0),
        })

    ai_assessment = _evaluate_content_and_feedback_with_groq(
        session=session,
        questions_data=q_payload,
        communication_score=communication_score,
        confidence_score=confidence_score,
        avg_wpm=avg_wpm,
        total_fillers=total_fillers,
        eye_contact=eye_contact_consistency,
        dominant_emotion=dominant_emotion,
    )

    # Save per-question evaluation
    per_q_map = {
        item.get("order"): item
        for item in ai_assessment.get("question_evaluations", [])
        if isinstance(item, dict)
    }
    for q in questions:
        ev = per_q_map.get(q.order) or {}
        has_ans = bool((q.transcript or q.candidate_answer or "").strip()) and q.status != "skipped"
        q.question_evaluation = {
            "technical_score": _clamp_score(ev.get("technical_score", 70.0 if has_ans else 0.0)),
            "communication_score": _clamp_score(
                (q.speech_analysis or {}).get("communication_score", ev.get("communication_score", 70.0 if has_ans else 0.0))
            ),
            "professionalism_score": _clamp_score(ev.get("professionalism_score", 75.0 if has_ans else 20.0)),
            "matched_key_points": ev.get("matched_key_points", []),
            "missing_key_points": ev.get("missing_key_points", q.expected_answer_points if not has_ans else []),
            "feedback": ev.get("feedback", "Skipped question." if not has_ans else "Response recorded."),
            "improved_sample_answer": ev.get("improved_sample_answer", ""),
        }
        q.save(update_fields=["question_evaluation"])

    tech_breakdown_raw = ai_assessment.get("technical_breakdown", {})
    technical_accuracy = _clamp_score(tech_breakdown_raw.get("technical_accuracy", 0.0))
    keyword_relevance = _clamp_score(tech_breakdown_raw.get("keyword_relevance", 0.0))
    problem_solving = _clamp_score(tech_breakdown_raw.get("problem_solving_ability", 0.0))
    domain_knowledge = _clamp_score(tech_breakdown_raw.get("domain_knowledge", 0.0))
    answer_completeness = _clamp_score(tech_breakdown_raw.get("answer_completeness", 0.0))

    technical_relevance_score = round(
        0.25 * technical_accuracy
        + 0.20 * keyword_relevance
        + 0.20 * problem_solving
        + 0.20 * domain_knowledge
        + 0.15 * answer_completeness,
        1,
    )

    # Professionalism breakdown
    prof_raw = ai_assessment.get("professionalism_breakdown", {})
    if time_ratios:
        avg_tr = sum(time_ratios) / len(time_ratios)
        # Ideal usage 25%-95% of time limit
        time_mgmt = 92.0 if 0.25 <= avg_tr <= 0.95 else (76.0 if avg_tr < 0.25 else 72.0)
    else:
        time_mgmt = 60.0 if answered_questions else 20.0

    time_management = _clamp_score(prof_raw.get("time_management", time_mgmt))
    response_organization = _clamp_score(prof_raw.get("response_organization", 72.0 if answered_questions else 20.0))
    professional_communication = _clamp_score(prof_raw.get("professional_communication", 75.0 if answered_questions else 30.0))
    interview_etiquette = _clamp_score(prof_raw.get("interview_etiquette", 80.0 if has_vision else 65.0))

    professionalism_score = round(
        0.25 * time_management
        + 0.25 * response_organization
        + 0.25 * professional_communication
        + 0.25 * interview_etiquette,
        1,
    )

    # 4. Exact Overall Score Formula & Rubric Rating
    overall_score = compute_overall_score(
        communication_score,
        confidence_score,
        technical_relevance_score,
        professionalism_score,
    )
    performance_rating = compute_rating_label(overall_score)

    comm_breakdown = {
        "speech_clarity": speech_clarity,
        "grammar_quality": grammar_quality,
        "filler_word_frequency": filler_word_score,
        "speaking_pace": speaking_pace_score,
        "response_completeness": response_completeness_comm,
        "average_wpm": avg_wpm,
        "total_words": total_words,
        "total_filler_words": total_fillers,
        "filler_words_detected": filler_counts,
        "pronunciation_evaluation": pronunciation_eval,
    }

    if has_vision:
        eye_desc = (
            "steady, confident camera eye contact" if eye_contact_consistency >= 75
            else "moderate eye contact with occasional gaze shifts" if eye_contact_consistency >= 50
            else "frequent gaze aversion away from the camera"
        )
        behavior_analysis = (
            f"Analyzed {int(mon.get('total_frames_analyzed', 0))} visual frames. "
            f"Candidate demonstrated {eye_desc} ({eye_contact_consistency}%), "
            f"{attention_level}% screen attention, and {facial_engagement}% facial engagement. "
            f"Dominant emotional expression remained '{dominant_emotion}'."
        )
    else:
        behavior_analysis = (
            "Camera vision telemetry was not active during this session; confidence metrics rely on verbal hesitation and speech cadence."
        )

    conf_breakdown = {
        "eye_contact_consistency": eye_contact_consistency,
        "facial_engagement": facial_engagement,
        "response_hesitation": response_hesitation_score,
        "speaking_confidence": speaking_confidence,
        "attention_level": attention_level,
        "dominant_emotion": dominant_emotion,
        "emotion_distribution": emotion_distribution,
        "frames_analyzed": int(mon.get("total_frames_analyzed", 0)),
        "behavior_analysis": behavior_analysis,
    }

    tech_breakdown = {
        "technical_accuracy": technical_accuracy,
        "keyword_relevance": keyword_relevance,
        "problem_solving_ability": problem_solving,
        "domain_knowledge": domain_knowledge,
        "answer_completeness": answer_completeness,
    }

    prof_breakdown = {
        "time_management": time_management,
        "response_organization": response_organization,
        "professional_communication": professional_communication,
        "interview_etiquette": interview_etiquette,
    }

    evaluation, _ = InterviewEvaluation.objects.update_or_create(
        session=session,
        defaults={
            "communication_score": communication_score,
            "confidence_score": confidence_score,
            "technical_relevance_score": technical_relevance_score,
            "professionalism_score": professionalism_score,
            "overall_score": overall_score,
            "performance_rating": performance_rating,
            "communication_breakdown": comm_breakdown,
            "confidence_breakdown": conf_breakdown,
            "technical_breakdown": tech_breakdown,
            "professionalism_breakdown": prof_breakdown,
            "executive_summary": ai_assessment.get("executive_summary", ""),
            "strengths": ai_assessment.get("strengths", []),
            "weaknesses": ai_assessment.get("weaknesses", []),
            "improvement_suggestions": ai_assessment.get("improvement_suggestions", []),
            "practice_recommendations": ai_assessment.get("practice_recommendations", []),
            "learning_resources": ai_assessment.get("learning_resources", []),
        },
    )

    session.status = "completed"
    if not session.completed_at:
        session.completed_at = timezone.now()
    session.save(update_fields=["status", "completed_at"])

    # Milestone 4: Dispatch in-app notification + email summary alert
    try:
        from notifications.services import notify_user
        notify_user(
            user=session.candidate,
            title=f"AI Assessment Ready: {session.target_role}",
            message=(
                f"Your {session.interview_type} interview for {session.target_role} scored "
                f"{overall_score}% ({performance_rating}). Open your report to view detailed skill breakdowns."
            ),
            category="report_ready",
            link=f"/interview/report/{session.id}",
            send_email=True,
        )
    except Exception as e:
        logger.warning(f"Notification dispatch skipped for session #{session.id}: {e}")

    return evaluation


def _evaluate_content_and_feedback_with_groq(
    session,
    questions_data,
    communication_score,
    confidence_score,
    avg_wpm,
    total_fillers,
    eye_contact,
    dominant_emotion,
):
    client = get_groq_client()
    answered_any = any(q["status"] == "answered" or "(Skipped" not in q["candidate_response"] for q in questions_data)

    if client and answered_any:
        system_prompt = (
            "You are a Principal Technical Interviewer & Assessment Director at SmartHire AI. "
            "Evaluate the candidate's mock interview answers rigorously and honestly against the rubric key points. "
            "If an answer is vague, off-topic, or skipped, score technical sub-parameters low (0-40). "
            "Return strict JSON matching this schema:\n"
            "{\n"
            '  "technical_breakdown": {\n'
            '    "technical_accuracy": 0-100,\n'
            '    "keyword_relevance": 0-100,\n'
            '    "problem_solving_ability": 0-100,\n'
            '    "domain_knowledge": 0-100,\n'
            '    "answer_completeness": 0-100\n'
            "  },\n"
            '  "professionalism_breakdown": {\n'
            '    "time_management": 0-100,\n'
            '    "response_organization": 0-100,\n'
            '    "professional_communication": 0-100,\n'
            '    "interview_etiquette": 0-100\n'
            "  },\n"
            '  "question_evaluations": [\n'
            "    {\n"
            '      "order": integer,\n'
            '      "technical_score": 0-100,\n'
            '      "communication_score": 0-100,\n'
            '      "professionalism_score": 0-100,\n'
            '      "matched_key_points": [string],\n'
            '      "missing_key_points": [string],\n'
            '      "feedback": string,\n'
            '      "improved_sample_answer": string\n'
            "    }\n"
            "  ],\n"
            '  "executive_summary": "3-sentence holistic evaluation referencing technical depth, speech pace/fillers, and composure",\n'
            '  "strengths": ["3-5 specific observed strengths"],\n'
            '  "weaknesses": ["2-4 specific gaps or areas needing work"],\n'
            '  "improvement_suggestions": ["3-4 concrete actionable recommendations"],\n'
            '  "practice_recommendations": ["3 targeted mock drill recommendations"],\n'
            '  "learning_resources": [{"title": string, "topic": string, "resource_type": "Article|Course|Practice|Docs", "description": string}]\n'
            "}"
        )

        user_prompt = (
            f"Target Role: {session.target_role}\n"
            f"Interview Round: {session.interview_type} | Difficulty: {session.difficulty}\n"
            f"Measured Telemetry:\n"
            f"- Communication Score: {communication_score}/100 (Avg WPM: {avg_wpm}, Filler words: {total_fillers})\n"
            f"- Confidence Score: {confidence_score}/100 (Eye Contact: {eye_contact}%, Dominant Emotion: {dominant_emotion})\n\n"
            f"Questions & Responses:\n{json.dumps(questions_data, indent=2)}"
        )

        for model_name in PREFERRED_MODELS:
            try:
                resp = client.chat.completions.create(
                    model=model_name,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    response_format={"type": "json_object"},
                    temperature=0.25,
                )
                return json.loads(resp.choices[0].message.content)
            except Exception as e:
                logger.warning(f"Groq scoring evaluation with {model_name} failed: {e}")

    # Deterministic rubric fallback (keyword matching + completeness)
    return _fallback_session_evaluation(session, questions_data, communication_score, confidence_score, avg_wpm, total_fillers, eye_contact)


def _fallback_session_evaluation(session, questions_data, communication_score, confidence_score, avg_wpm, total_fillers, eye_contact):
    q_evals = []
    tech_scores = []
    prof_scores = []

    for q in questions_data:
        ans = q["candidate_response"]
        skipped = "(Skipped" in ans or q["status"] == "skipped"
        expected = q.get("expected_answer_points") or []

        if skipped:
            q_evals.append({
                "order": q["order"],
                "technical_score": 0.0,
                "communication_score": 0.0,
                "professionalism_score": 25.0,
                "matched_key_points": [],
                "missing_key_points": expected,
                "feedback": "Question was skipped. Try framing at least a high-level approach even on unfamiliar topics.",
                "improved_sample_answer": f"Discuss core concepts around: {', '.join(expected[:3]) or session.target_role}.",
            })
            tech_scores.append(0.0)
            prof_scores.append(25.0)
            continue

        ans_lower = ans.lower()
        matched = []
        missing = []
        for pt in expected:
            tokens = [t.strip(".,()").lower() for t in pt.split() if len(t) > 3]
            if tokens and any(t in ans_lower for t in tokens):
                matched.append(pt)
            else:
                missing.append(pt)

        wc = len(ans.split())
        match_ratio = len(matched) / max(len(expected), 1) if expected else min(1.0, wc / 40.0)
        tech_sc = round(min(92.0, 28.0 + match_ratio * 48.0 + min(20.0, wc * 0.35)), 1)
        prof_sc = round(min(90.0, 55.0 + min(30.0, wc * 0.5)), 1)

        tech_scores.append(tech_sc)
        prof_scores.append(prof_sc)

        q_evals.append({
            "order": q["order"],
            "technical_score": tech_sc,
            "communication_score": communication_score,
            "professionalism_score": prof_sc,
            "matched_key_points": matched,
            "missing_key_points": missing,
            "feedback": (
                f"Solid coverage of {len(matched)} key concept(s)." if matched
                else "Answer recorded; include more concrete technical terminology and architectural trade-offs."
            ),
            "improved_sample_answer": f"A strong answer explicitly covers: {'; '.join(expected)}." if expected else "",
        })

    avg_tech = round(sum(tech_scores) / max(len(tech_scores), 1), 1)
    avg_prof = round(sum(prof_scores) / max(len(prof_scores), 1), 1)

    return {
        "technical_breakdown": {
            "technical_accuracy": avg_tech,
            "keyword_relevance": round(max(0.0, avg_tech - 3.0), 1),
            "problem_solving_ability": avg_tech,
            "domain_knowledge": avg_tech,
            "answer_completeness": round(min(100.0, avg_tech * 0.95), 1),
        },
        "professionalism_breakdown": {
            "time_management": avg_prof,
            "response_organization": round(min(100.0, (avg_prof + communication_score) / 2.0), 1),
            "professional_communication": round(max(40.0, communication_score), 1),
            "interview_etiquette": 82.0 if eye_contact >= 65 else 68.0,
        },
        "question_evaluations": q_evals,
        "executive_summary": (
            f"Candidate completed the {session.difficulty} {session.interview_type} interview for {session.target_role}. "
            f"Communication clarity averaged {communication_score}/100 ({avg_wpm} WPM, {total_fillers} filler word(s)), "
            f"with {eye_contact}% measured eye contact and {avg_tech}/100 technical alignment."
        ),
        "strengths": [
            f"Maintained {eye_contact}% eye contact during monitored interview frames." if eye_contact >= 60 else "Completed full interview workflow under timed conditions.",
            f"Sustained natural interview speaking cadence ({avg_wpm} WPM)." if 105 <= avg_wpm <= 165 else "Attempted structured problem explanations across prompts.",
        ],
        "weaknesses": [
            f"Detected {total_fillers} verbal filler word(s); reducing fillers will elevate executive presence." if total_fillers > 2 else "Expand answers with concrete production examples and measurable outcomes.",
            "Ensure all expected technical rubric concepts are explicitly addressed in responses." if avg_tech < 75 else "Continue sharpening edge-case trade-off explanations.",
        ],
        "improvement_suggestions": [
            "Use the STAR (Situation, Task, Action, Result) or Problem-Architecture-Tradeoff framework to structure responses.",
            "Pause silently for 1 second instead of using filler words ('um', 'like', 'basically') while organizing thoughts.",
            "Address scalability, failure modes, and observability explicitly on system design questions.",
        ],
        "practice_recommendations": [
            f"Practice another {session.difficulty} {session.interview_type} round focusing on missed rubric keywords.",
            "Record 2-minute spoken summaries targeting 125-145 WPM with steady camera eye contact.",
        ],
        "learning_resources": [
            {
                "title": f"{session.target_role} Core System & Concept Review",
                "topic": session.target_role,
                "resource_type": "Practice",
                "description": "Review foundational trade-offs and key terms highlighted in missed rubric points.",
            },
            {
                "title": "STAR Behavioral & Structured Technical Communication",
                "topic": "Communication & Clarity",
                "resource_type": "Article",
                "description": "Techniques to eliminate filler words and deliver concise high-impact answers.",
            },
        ],
    }
