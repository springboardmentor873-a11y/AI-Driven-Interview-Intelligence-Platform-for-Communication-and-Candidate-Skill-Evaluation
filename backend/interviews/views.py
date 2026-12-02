from django.utils import timezone
from rest_framework import status, permissions
from rest_framework.views import APIView
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework.response import Response
from users.permissions import IsCandidate
from resumes.models import Resume
from services.ai_service import generate_interview_questions
from services.speech_service import transcribe_audio_with_groq, analyze_speech_communication
from services.vision_service import (
    analyze_webcam_frame,
    decode_base64_frame,
    aggregate_monitoring_metrics,
)
from services.scoring_service import evaluate_interview_session
from .models import InterviewSession, InterviewQuestion, InterviewEvaluation
from .serializers import (
    InterviewSessionListSerializer,
    InterviewSessionDetailSerializer,
    InterviewEvaluationSerializer,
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

        target_role = data.get('target_role', 'Software Engineer')
        interview_type = data.get('interview_type', 'technical')
        difficulty = data.get('difficulty', 'medium')
        total_questions = data.get('total_questions', 5)
        time_limit = data.get('time_limit_per_question', 120)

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
    permission_classes = [permissions.IsAuthenticated, IsCandidate]

    def get(self, request, pk):
        try:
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
