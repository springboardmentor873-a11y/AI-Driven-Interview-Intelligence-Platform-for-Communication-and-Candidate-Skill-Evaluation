from django.utils import timezone
from rest_framework import status, permissions
from rest_framework.views import APIView
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework.response import Response
from users.permissions import IsCandidate, IsRecruiter
from resumes.models import Resume
from services.ai_service import generate_interview_questions
from services.speech_service import transcribe_audio_with_groq, analyze_speech_communication
from services.vision_service import (
    analyze_webcam_frame,
    decode_base64_frame,
    aggregate_monitoring_metrics,
)
from services.scoring_service import evaluate_interview_session
from .models import InterviewSession, InterviewQuestion, InterviewEvaluation, InterviewTemplate
from .serializers import (
    InterviewSessionListSerializer,
    InterviewSessionDetailSerializer,
    InterviewEvaluationSerializer,
    InterviewTemplateSerializer,
    CreateInterviewSessionSerializer,
    SubmitAnswerSerializer,
    _clean_monitoring_metrics,
)


class InterviewSessionListCreateView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsCandidate]

    def get(self, request):
        sessions = InterviewSession.objects.filter(candidate=request.user).select_related('evaluation')
        serializer = InterviewSessionListSerializer(sessions, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request):
        serializer = CreateInterviewSessionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        resume = None
        resume_skills = {}
        resume_id = data.get('resume_id')
        if resume_id:
            try:
                resume = Resume.objects.get(id=resume_id, user=request.user)
                resume_skills = resume.skills or {}
            except Resume.DoesNotExist:
                pass

        template = None
        template_id = data.get('template_id')
        if template_id:
            try:
                template = InterviewTemplate.objects.get(id=template_id, is_active=True)
            except InterviewTemplate.DoesNotExist:
                pass

        target_role = data.get('target_role') or (template.target_role if template else 'Software Engineer')
        interview_type = data.get('interview_type') or (template.interview_type if template else 'technical')
        difficulty = data.get('difficulty') or (template.difficulty if template else 'medium')
        total_questions = data.get('total_questions') or (template.total_questions if template else 5)
        time_limit = data.get('time_limit_per_question') or (template.time_limit_per_question if template else 120)

        if template and template.focus_skills and not resume_skills:
            resume_skills = {'technical': template.focus_skills}

        generated_questions = generate_interview_questions(
            target_role=target_role,
            interview_type=interview_type,
            difficulty=difficulty,
            resume_skills=resume_skills,
            total_questions=total_questions,
        )

        session = InterviewSession.objects.create(
            candidate=request.user,
            resume=resume,
            template=template,
            target_role=target_role,
            interview_type=interview_type,
            difficulty=difficulty,
            status='in_progress',
            total_questions=len(generated_questions),
            time_limit_per_question=time_limit,
            current_question_index=0,
            started_at=timezone.now()
        )

        question_objs = []
        for i, q in enumerate(generated_questions):
            question_objs.append(
                InterviewQuestion(
                    session=session,
                    question_text=q.get('question_text', ''),
                    question_type=q.get('question_type', interview_type),
                    difficulty=q.get('difficulty', difficulty),
                    order=i + 1,
                    expected_answer_points=q.get('expected_answer_points', []),
                    status='unanswered'
                )
            )
        InterviewQuestion.objects.bulk_create(question_objs)

        try:
            from notifications.services import notify_user
            notify_user(
                user=request.user,
                title=f"Interview Started: {target_role}",
                message=f"Your {difficulty} {interview_type} interview ({len(generated_questions)} questions) is ready.",
                category="session_alert",
                link=f"/interview/room/{session.id}",
                send_email=False,
            )
        except Exception:
            pass

        return Response(
            InterviewSessionDetailSerializer(session, context={'request': request}).data,
            status=status.HTTP_201_CREATED
        )


class InterviewSessionDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsCandidate]

    def get_session(self, request, pk):
        try:
            return InterviewSession.objects.get(pk=pk, candidate=request.user)
        except InterviewSession.DoesNotExist:
            return None

    def get(self, request, pk):
        session = self.get_session(request, pk)
        if not session:
            return Response({"detail": "Interview session not found."}, status=status.HTTP_404_NOT_FOUND)
        serializer = InterviewSessionDetailSerializer(session, context={'request': request})
        return Response(serializer.data, status=status.HTTP_200_OK)

    def delete(self, request, pk):
        session = self.get_session(request, pk)
        if not session:
            return Response({"detail": "Interview session not found."}, status=status.HTTP_404_NOT_FOUND)
        session.delete()
        return Response({"message": "Session deleted."}, status=status.HTTP_204_NO_CONTENT)


class SubmitQuestionAnswerView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsCandidate]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def post(self, request, session_pk, question_pk):
        try:
            session = InterviewSession.objects.get(pk=session_pk, candidate=request.user)
            question = InterviewQuestion.objects.get(pk=question_pk, session=session)
        except (InterviewSession.DoesNotExist, InterviewQuestion.DoesNotExist):
            return Response({"detail": "Session or Question not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = SubmitAnswerSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        candidate_answer = data.get('candidate_answer', '').strip()
        transcript_input = data.get('transcript', '').strip()
        time_taken = data.get('time_taken_seconds', 0)
        q_status = data.get('status', 'answered')

        audio_upload = request.FILES.get('audio')
        video_upload = request.FILES.get('video')
        if audio_upload:
            question.audio_file = audio_upload
        if video_upload:
            question.video_file = video_upload

        question.candidate_answer = candidate_answer
        if transcript_input:
            question.transcript = transcript_input
        elif not question.transcript and candidate_answer:
            question.transcript = candidate_answer

        question.time_taken_seconds = time_taken
        question.status = q_status
        question.answered_at = timezone.now()

        # Run or refresh speech & communication analysis if response content exists
        effective_text = (question.transcript or question.candidate_answer or "").strip()
        if q_status == 'answered' and effective_text and not question.speech_analysis:
            question.speech_analysis = analyze_speech_communication(
                transcript_text=effective_text,
                duration_seconds=time_taken,
                question_text=question.question_text,
            )

        question.save()

        answered_count = session.questions.filter(status__in=['answered', 'skipped']).count()
        session.current_question_index = answered_count

        if answered_count >= session.questions.count():
            session.status = 'completed'
            session.completed_at = timezone.now()
        session.save()

        return Response(
            InterviewSessionDetailSerializer(session, context={'request': request}).data,
            status=status.HTTP_200_OK
        )


class TranscribeQuestionAudioView(APIView):
    """
    Milestone 3: Accepts candidate recorded audio (.webm/.wav/.mp3), transcribes via Groq Whisper,
    and runs communication diagnostics (WPM, filler words, grammar, pronunciation, clarity).
    """
    permission_classes = [permissions.IsAuthenticated, IsCandidate]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def post(self, request, session_pk, question_pk):
        try:
            session = InterviewSession.objects.get(pk=session_pk, candidate=request.user)
            question = InterviewQuestion.objects.get(pk=question_pk, session=session)
        except (InterviewSession.DoesNotExist, InterviewQuestion.DoesNotExist):
            return Response({"detail": "Session or Question not found."}, status=status.HTTP_404_NOT_FOUND)

        audio_file = request.FILES.get('audio')
        duration_seconds = float(request.data.get('duration_seconds', 0) or 0)
        transcript_hint = (request.data.get('transcript_hint') or request.data.get('transcript') or '').strip()

        whisper_meta = {}
        transcript_text = transcript_hint

        if audio_file:
            question.audio_file = audio_file
            whisper_meta = transcribe_audio_with_groq(audio_file, filename=audio_file.name or "answer.webm")
            if whisper_meta.get("text"):
                transcript_text = whisper_meta["text"]
            if whisper_meta.get("duration", 0) > 0:
                duration_seconds = whisper_meta["duration"]

        if not transcript_text:
            return Response(
                {
                    "transcript": "",
                    "whisper": whisper_meta,
                    "speech_analysis": {},
                    "detail": "No speech could be transcribed from audio or transcript hint."
                },
                status=status.HTTP_200_OK
            )

        analysis = analyze_speech_communication(
            transcript_text=transcript_text,
            duration_seconds=duration_seconds,
            whisper_metadata=whisper_meta if whisper_meta.get("text") else None,
            question_text=question.question_text,
        )

        question.transcript = transcript_text
        if not question.candidate_answer:
            question.candidate_answer = transcript_text
        question.speech_analysis = analysis
        question.save()

        return Response(
            {
                "question_id": question.id,
                "transcript": question.transcript,
                "whisper": whisper_meta,
                "speech_analysis": analysis,
            },
            status=status.HTTP_200_OK
        )


class SessionTelemetryView(APIView):
    """
    Milestone 3: Receives real-time eye-contact, attention, emotion, and engagement telemetry batches
    from MediaPipe FaceLandmarker AND/OR raw webcam frames analyzed server-side with OpenCV.
    """
    permission_classes = [permissions.IsAuthenticated, IsCandidate]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def post(self, request, pk):
        try:
            session = InterviewSession.objects.get(pk=pk, candidate=request.user)
        except InterviewSession.DoesNotExist:
            return Response({"detail": "Interview session not found."}, status=status.HTTP_404_NOT_FOUND)

        samples = request.data.get('samples', [])
        if isinstance(samples, str):
            import json
            try:
                samples = json.loads(samples)
            except Exception:
                samples = []
        if not isinstance(samples, list):
            samples = []

        frame_result = None
        frame_file = request.FILES.get('frame')
        frame_base64 = request.data.get('frame_base64')

        if frame_file:
            frame_result = analyze_webcam_frame(frame_file.read())
            frame_result["t"] = int(request.data.get("t", len((session.monitoring_metrics or {}).get("timeline", [])) * 2))
            samples.append(frame_result)
        elif frame_base64:
            img_bytes = decode_base64_frame(frame_base64)
            if img_bytes:
                frame_result = analyze_webcam_frame(img_bytes)
                frame_result["t"] = int(request.data.get("t", len((session.monitoring_metrics or {}).get("timeline", [])) * 2))
                samples.append(frame_result)

        updated = aggregate_monitoring_metrics(session.monitoring_metrics, samples)
        session.monitoring_metrics = updated
        session.save(update_fields=['monitoring_metrics'])

        resp = {
            "monitoring_metrics": _clean_monitoring_metrics(updated),
        }
        if frame_result is not None:
            resp["frame_analysis"] = frame_result
        return Response(resp, status=status.HTTP_200_OK)


class UploadSessionRecordingView(APIView):
    """
    Milestone 3: Saves full session video/audio recording onto InterviewSession.
    """
    permission_classes = [permissions.IsAuthenticated, IsCandidate]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, pk):
        try:
            session = InterviewSession.objects.get(pk=pk, candidate=request.user)
        except InterviewSession.DoesNotExist:
            return Response({"detail": "Interview session not found."}, status=status.HTTP_404_NOT_FOUND)

        video_file = request.FILES.get('recording') or request.FILES.get('video')
        audio_file = request.FILES.get('audio')

        if not video_file and not audio_file:
            return Response({"error": "No recording file provided."}, status=status.HTTP_400_BAD_REQUEST)

        if video_file:
            session.recording_file = video_file
        if audio_file:
            session.audio_recording_file = audio_file
        session.save()

        return Response(
            InterviewSessionDetailSerializer(session, context={'request': request}).data,
            status=status.HTTP_200_OK
        )


class CompleteSessionView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsCandidate]

    def post(self, request, pk):
        try:
            session = InterviewSession.objects.get(pk=pk, candidate=request.user)
        except InterviewSession.DoesNotExist:
            return Response({"detail": "Interview session not found."}, status=status.HTTP_404_NOT_FOUND)

        session.status = 'completed'
        if not session.completed_at:
            session.completed_at = timezone.now()
        session.save()

        # Run AI evaluation automatically if requested (default True)
        auto_evaluate = request.data.get('evaluate', True)
        if auto_evaluate:
            evaluate_interview_session(session)

        return Response(
            InterviewSessionDetailSerializer(session, context={'request': request}).data,
            status=status.HTTP_200_OK
        )


class EvaluateSessionView(APIView):
    """
    Milestone 3: Evaluates completed/in-progress session across all 4 rubric weights
    and generates AI feedback report (strengths, weaknesses, suggestions, resources).
    """
    permission_classes = [permissions.IsAuthenticated, IsCandidate]

    def post(self, request, pk):
        try:
            session = InterviewSession.objects.get(pk=pk, candidate=request.user)
        except InterviewSession.DoesNotExist:
            return Response({"detail": "Interview session not found."}, status=status.HTTP_404_NOT_FOUND)

        evaluate_interview_session(session)
        session.refresh_from_db()
        return Response(
            InterviewSessionDetailSerializer(session, context={'request': request}).data,
            status=status.HTTP_200_OK
        )


class SessionEvaluationDetailView(APIView):
    """
    Allows both the owning candidate AND recruiters/admins to inspect the evaluation report.
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        try:
            if request.user.role in ('recruiter', 'admin'):
                session = InterviewSession.objects.get(pk=pk)
            else:
                session = InterviewSession.objects.get(pk=pk, candidate=request.user)
        except InterviewSession.DoesNotExist:
            return Response({"detail": "Interview session not found."}, status=status.HTTP_404_NOT_FOUND)

        try:
            evaluation = session.evaluation
        except InterviewEvaluation.DoesNotExist:
            evaluation = evaluate_interview_session(session)

        return Response(
            {
                "session": InterviewSessionDetailSerializer(session, context={'request': request}).data,
                "evaluation": InterviewEvaluationSerializer(evaluation).data,
            },
            status=status.HTTP_200_OK
        )


class InterviewTemplateListCreateView(APIView):
    """
    Milestone 4: Recruiters/Admins create role-specific interview templates.
    Candidates can browse active templates to launch standardized interviews.
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        if request.user.role in ('recruiter', 'admin'):
            qs = InterviewTemplate.objects.all()
        else:
            qs = InterviewTemplate.objects.filter(is_active=True)
        return Response(InterviewTemplateSerializer(qs, many=True).data, status=status.HTTP_200_OK)

    def post(self, request):
        if request.user.role not in ('recruiter', 'admin'):
            return Response({"detail": "Only recruiters or admins can create templates."}, status=status.HTTP_403_FORBIDDEN)
        serializer = InterviewTemplateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        template = serializer.save(created_by=request.user)
        return Response(InterviewTemplateSerializer(template).data, status=status.HTTP_201_CREATED)


class InterviewTemplateDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsRecruiter]

    def patch(self, request, pk):
        try:
            template = InterviewTemplate.objects.get(pk=pk)
        except InterviewTemplate.DoesNotExist:
            return Response({"detail": "Template not found."}, status=status.HTTP_404_NOT_FOUND)
        serializer = InterviewTemplateSerializer(template, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)

    def delete(self, request, pk):
        try:
            template = InterviewTemplate.objects.get(pk=pk)
        except InterviewTemplate.DoesNotExist:
            return Response({"detail": "Template not found."}, status=status.HTTP_404_NOT_FOUND)
        template.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class CandidateAnalyticsView(APIView):
    """
    Milestone 4: Skill-wise analytics, round-type performance breakdown, trend series,
    and Weak-Area Prediction engine across a candidate's historical interview evaluations.
    """
    permission_classes = [permissions.IsAuthenticated, IsCandidate]

    def get(self, request):
        sessions = list(
            InterviewSession.objects
            .filter(candidate=request.user)
            .select_related('evaluation')
            .order_by('created_at')
        )
        evaluated = []
        for s in sessions:
            try:
                ev = s.evaluation
                evaluated.append((s, ev))
            except InterviewEvaluation.DoesNotExist:
                continue

        if not evaluated:
            return Response({
                "summary": {
                    "total_sessions": len(sessions),
                    "completed_sessions": sum(1 for s in sessions if s.status == 'completed'),
                    "evaluated_sessions": 0,
                    "avg_overall_score": 0.0,
                    "avg_wpm": 0.0,
                    "avg_eye_contact": 0.0,
                },
                "skill_averages": {
                    "communication": 0.0,
                    "confidence": 0.0,
                    "technical": 0.0,
                    "professionalism": 0.0,
                },
                "round_breakdown": [],
                "weak_areas": [],
                "trend": [],
            }, status=status.HTTP_200_OK)

        n = len(evaluated)
        avg_overall = round(sum(ev.overall_score for _, ev in evaluated) / n, 1)
        avg_comm = round(sum(ev.communication_score for _, ev in evaluated) / n, 1)
        avg_conf = round(sum(ev.confidence_score for _, ev in evaluated) / n, 1)
        avg_tech = round(sum(ev.technical_relevance_score for _, ev in evaluated) / n, 1)
        avg_prof = round(sum(ev.professionalism_score for _, ev in evaluated) / n, 1)

        wpms = [
            float((ev.communication_breakdown or {}).get('average_wpm', 0))
            for _, ev in evaluated
            if (ev.communication_breakdown or {}).get('average_wpm', 0) > 0
        ]
        eyes = [
            float((ev.confidence_breakdown or {}).get('eye_contact_consistency', 0))
            for _, ev in evaluated
        ]
        avg_wpm = round(sum(wpms) / len(wpms), 1) if wpms else 0.0
        avg_eye = round(sum(eyes) / len(eyes), 1) if eyes else 0.0

        # Round-type breakdown
        by_round = {}
        for s, ev in evaluated:
            by_round.setdefault(s.interview_type, []).append(ev.overall_score)
        round_breakdown = [
            {"round_type": rt, "sessions": len(scores), "avg_score": round(sum(scores) / len(scores), 1)}
            for rt, scores in by_round.items()
        ]

        # Sub-parameter aggregation for Weak-Area Prediction
        sub_metrics = {
            "Speech Clarity": ("communication_breakdown", "speech_clarity", "Practice concise, structured explanations at 120-150 WPM."),
            "Grammar Quality": ("communication_breakdown", "grammar_quality", "Use shorter sentences and verify tense consistency."),
            "Filler-Word Control": ("communication_breakdown", "filler_word_frequency", "Replace 'um', 'like', and 'basically' with a 1-second silent pause."),
            "Eye-Contact Consistency": ("confidence_breakdown", "eye_contact_consistency", "Keep gaze centered toward the webcam lens while speaking."),
            "Facial Engagement": ("confidence_breakdown", "facial_engagement", "Maintain natural expression and upright posture during answers."),
            "Technical Accuracy": ("technical_breakdown", "technical_accuracy", "Cite concrete system internals, complexity, and real production trade-offs."),
            "Keyword Relevance": ("technical_breakdown", "keyword_relevance", "Explicitly address domain terms listed in the prompt rubric."),
            "Time Management": ("professionalism_breakdown", "time_management", "Budget 60-90 seconds per answer covering overview, depth, and edge cases."),
        }

        weak_candidates = []
        for label, (b_field, key, advice) in sub_metrics.items():
            vals = []
            for _, ev in evaluated:
                bd = getattr(ev, b_field, {}) or {}
                if key in bd and bd[key] is not None:
                    vals.append(float(bd[key]))
            if vals:
                avg_val = round(sum(vals) / len(vals), 1)
                severity = "high" if avg_val < 65 else ("medium" if avg_val < 80 else "low")
                weak_candidates.append({
                    "metric": label,
                    "average_score": avg_val,
                    "severity": severity,
                    "recommendation": advice,
                })

        weak_candidates.sort(key=lambda x: x["average_score"])

        trend = [
            {
                "session_id": s.id,
                "target_role": s.target_role,
                "interview_type": s.interview_type,
                "overall_score": ev.overall_score,
                "communication": ev.communication_score,
                "confidence": ev.confidence_score,
                "technical": ev.technical_relevance_score,
                "date": s.created_at.isoformat(),
            }
            for s, ev in evaluated
        ]

        return Response({
            "summary": {
                "total_sessions": len(sessions),
                "completed_sessions": sum(1 for s in sessions if s.status == 'completed'),
                "evaluated_sessions": n,
                "avg_overall_score": avg_overall,
                "avg_wpm": avg_wpm,
                "avg_eye_contact": avg_eye,
            },
            "skill_averages": {
                "communication": avg_comm,
                "confidence": avg_conf,
                "technical": avg_tech,
                "professionalism": avg_prof,
            },
            "round_breakdown": round_breakdown,
            "weak_areas": weak_candidates[:4],
            "trend": trend,
        }, status=status.HTTP_200_OK)


class RecruiterSessionMonitorView(APIView):
    """
    Milestone 4: Allows Recruiters/Admins to monitor recent and active interview sessions across candidates.
    """
    permission_classes = [permissions.IsAuthenticated, IsRecruiter]

    def get(self, request):
        sessions = (
            InterviewSession.objects
            .select_related('candidate', 'evaluation', 'template')
            .order_by('-created_at')[:40]
        )
        rows = []
        for s in sessions:
            try:
                ev = s.evaluation
                score = ev.overall_score
                rating = ev.performance_rating
            except InterviewEvaluation.DoesNotExist:
                score = None
                rating = None
            rows.append({
                "id": s.id,
                "candidate_username": s.candidate.username,
                "candidate_email": s.candidate.email,
                "target_role": s.target_role,
                "interview_type": s.interview_type,
                "difficulty": s.difficulty,
                "status": s.status,
                "total_questions": s.total_questions,
                "overall_score": score,
                "performance_rating": rating,
                "template_title": s.template.title if s.template else None,
                "created_at": s.created_at,
                "completed_at": s.completed_at,
            })
        return Response(rows, status=status.HTTP_200_OK)
