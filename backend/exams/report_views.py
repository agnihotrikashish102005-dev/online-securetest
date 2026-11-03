from django.http import FileResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import ExamAttempt
from .reports import build_attempt_report


class AttemptReportPDFView(APIView):
    """PDF report: student apna attempt, teacher/admin kisi ka bhi download kar sakta hai."""
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["Attempts"], responses={(200, "application/pdf"): OpenApiTypes.BINARY})
    def get(self, request, attempt_id):
        attempt = get_object_or_404(ExamAttempt, pk=attempt_id)
        if attempt.student_id != request.user.id and not request.user.is_teacher_user():
            return Response({"error": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
        pdf = build_attempt_report(attempt)
        return FileResponse(pdf, as_attachment=True, filename=f"report_attempt_{attempt.id}.pdf",
                            content_type="application/pdf")
