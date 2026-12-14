from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsCandidate
from analysis.assessment_service import InterviewNotAssessable, reserve_assessment, run_assessment
from .models import Assessment
from .serializers import AssessmentSerializer
from .views import error, own_sessions


class AssessInterviewView(APIView):
    permission_classes = [IsCandidate]

    def post(self, request, pk):
        try:
            with transaction.atomic():
                session = get_object_or_404(own_sessions(request).select_for_update(), pk=pk)
                assessment, questions = reserve_assessment(session)
        except InterviewNotAssessable as exc:
            return error(str(exc))

        if questions is not None:
            assessment = run_assessment(assessment, session, questions)
        if assessment is None:
            raise Http404

        data = AssessmentSerializer(assessment).data
        if assessment.status == Assessment.Status.PENDING:
            return Response(data, status=status.HTTP_202_ACCEPTED)
        if assessment.status == Assessment.Status.FAILED:
            return Response(
                {**data, 'detail': 'We could not finish the assessment. Please try again.'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response(data)


class InterviewAssessmentView(APIView):
    permission_classes = [IsCandidate]

    def get(self, request, pk):
        session = get_object_or_404(own_sessions(request), pk=pk)
        assessment = get_object_or_404(Assessment, session=session)
        return Response(AssessmentSerializer(assessment).data)
