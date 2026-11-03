import random
from rest_framework import status
from drf_spectacular.utils import extend_schema, inline_serializer, OpenApiParameter
from drf_spectacular.types import OpenApiTypes
from rest_framework import serializers as drf_serializers
from rest_framework.views import APIView
from rest_framework.response import Response
from django.utils import timezone
from django.shortcuts import get_object_or_404
from .models import Course, Exam, Question, Option, ExamAttempt, Answer, Result, ViolationLog
from rest_framework.permissions import IsAuthenticated
from accounts.permissions import IsTeacher, IsStudent, IsStudentOrService
from .serializers import (
    CourseSerializer, ExamSerializer, QuestionSerializer, QuestionStudentSerializer,
    ExamAttemptSerializer, AnswerSerializer, ResultSerializer, ViolationLogSerializer
)
from .evaluation import evaluate_attempt
from accounts.models import User

class CourseListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [IsTeacher()]
        return [IsAuthenticated()]

    @extend_schema(tags=["Courses"], responses=CourseSerializer(many=True))
    def get(self, request):
        courses = Course.objects.all().order_by('-created_at')
        return Response(CourseSerializer(courses, many=True).data)

    @extend_schema(tags=["Courses"], request=CourseSerializer, responses={201: CourseSerializer})
    def post(self, request):
        user = request.user
        data = request.data.copy()
        if 'instructor' not in data and user:
            data['instructor'] = user.id
        serializer = CourseSerializer(data=data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class ExamListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [IsTeacher()]
        return [IsAuthenticated()]

    @extend_schema(tags=["Exams"], responses=ExamSerializer(many=True))
    def get(self, request):
        exams = Exam.objects.filter(is_active=True).order_by('-created_at')
        return Response(ExamSerializer(exams, many=True).data)

    @extend_schema(tags=["Exams"], request=ExamSerializer, responses={201: ExamSerializer})
    def post(self, request):
        user = request.user
        data = request.data.copy()
        if 'created_by' not in data and user:
            data['created_by'] = user.id
        serializer = ExamSerializer(data=data)
        if serializer.is_valid():
            exam = serializer.save()
            return Response(ExamSerializer(exam).data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class ExamDetailView(APIView):
    @extend_schema(tags=["Exams"], responses=ExamSerializer)
    def get(self, request, pk):
        exam = get_object_or_404(Exam, pk=pk)
        return Response(ExamSerializer(exam).data)

class QuestionListCreateView(APIView):
    permission_classes = [IsTeacher]

    @extend_schema(tags=["Questions"], parameters=[OpenApiParameter("exam", int), OpenApiParameter("course", int)], responses=QuestionSerializer(many=True))
    def get(self, request):
        exam_id = request.query_params.get('exam')
        course_id = request.query_params.get('course')
        questions = Question.objects.all().prefetch_related('options')
        if exam_id:
            questions = questions.filter(exams__id=exam_id)
        if course_id:
            questions = questions.filter(course_id=course_id)
        return Response(QuestionSerializer(questions, many=True).data)

    @extend_schema(tags=["Questions"], request=QuestionSerializer, responses={201: QuestionSerializer})
    def post(self, request):
        data = request.data
        options_data = data.pop('options', [])
        exam_id = data.pop('exam_id', None)

        serializer = QuestionSerializer(data=data)
        if serializer.is_valid():
            question = serializer.save()
            if exam_id:
                try:
                    exam = Exam.objects.get(id=exam_id)
                    exam.questions.add(question)
                except Exam.DoesNotExist:
                    pass

            for opt in options_data:
                Option.objects.create(
                    question=question,
                    option_text=opt.get('option_text', ''),
                    is_correct=opt.get('is_correct', False)
                )

            return Response(QuestionSerializer(question).data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class StartExamAttemptView(APIView):
    permission_classes = [IsStudent]

    """
    Starts an exam attempt or resumes an active in-progress attempt.
    Returns server-enforced remaining time and shuffled questions.
    """
    @extend_schema(tags=["Attempts"], request=None, responses={200: OpenApiTypes.OBJECT})
    def post(self, request, exam_id):
        exam = get_object_or_404(Exam, pk=exam_id)
        user = request.user

        # Check existing active attempt
        attempt = ExamAttempt.objects.filter(
            exam=exam,
            student=user,
            status=ExamAttempt.STATUS_IN_PROGRESS
        ).first()

        if attempt:
            # Check if time expired
            if attempt.is_time_expired():
                attempt.status = ExamAttempt.STATUS_AUTO_SUBMITTED
                attempt.auto_submit_reason = "Server timer expired"
                attempt.end_time = timezone.now()
                attempt.save()
                evaluate_attempt(attempt)
                return Response({
                    "message": "Attempt was expired and auto-submitted.",
                    "status": "EXPIRED",
                    "attempt": ExamAttemptSerializer(attempt).data
                }, status=status.HTTP_200_OK)
        else:
            # Create new attempt
            attempt = ExamAttempt.objects.create(
                exam=exam,
                student=user,
                start_time=timezone.now(),
                status=ExamAttempt.STATUS_IN_PROGRESS
            )

        # Retrieve questions
        questions = list(exam.questions.all().prefetch_related('options'))
        if not questions:
            questions = list(Question.objects.filter(course=exam.course).prefetch_related('options'))

        if exam.shuffle_questions:
            random.seed(attempt.id) # Deterministic shuffle per attempt
            random.shuffle(questions)

        # Existing saved answers
        saved_answers = {ans.question_id: ans for ans in Answer.objects.filter(attempt=attempt)}

        # Prepare question payload (without revealing correct options!)
        questions_payload = []
        for q in questions:
            options_list = list(q.options.all())
            if exam.shuffle_questions:
                random.shuffle(options_list)

            ans = saved_answers.get(q.id)
            questions_payload.append({
                "id": q.id,
                "question_text": q.question_text,
                "question_type": q.question_type,
                "marks": q.marks,
                "negative_marks": q.negative_marks,
                "difficulty": q.difficulty,
                "options": [{"id": opt.id, "option_text": opt.option_text} for opt in options_list],
                "saved_option_id": ans.selected_option_id if ans and ans.selected_option else None,
                "saved_subjective_text": ans.subjective_text if ans else "",
                "is_marked_for_review": ans.is_marked_for_review if ans else False,
            })

        return Response({
            "attempt_id": attempt.id,
            "exam_title": exam.title,
            "duration_minutes": exam.duration_minutes,
            "time_remaining_seconds": attempt.time_remaining_seconds(),
            "max_violation_score": exam.max_violation_score,
            "current_violation_score": attempt.current_violation_score,
            "questions": questions_payload,
        })

class SaveAnswerView(APIView):
    """Auto-saves student answer in real time."""
    permission_classes = [IsStudent]

    @extend_schema(
        tags=["Attempts"],
        request=inline_serializer("SaveAnswerRequest", {
            "question_id": drf_serializers.IntegerField(),
            "selected_option_id": drf_serializers.IntegerField(required=False, allow_null=True),
            "subjective_text": drf_serializers.CharField(required=False, allow_blank=True),
            "is_marked_for_review": drf_serializers.BooleanField(required=False),
        }),
        responses={200: OpenApiTypes.OBJECT},
    )
    def post(self, request, attempt_id):
        attempt = get_object_or_404(ExamAttempt, pk=attempt_id)
        if attempt.student_id != request.user.id:
            return Response({"error": "Not your attempt"}, status=status.HTTP_403_FORBIDDEN)
        if attempt.status != ExamAttempt.STATUS_IN_PROGRESS:
            return Response({"error": "Exam attempt is not in progress."}, status=status.HTTP_400_BAD_REQUEST)

        if attempt.is_time_expired():
            attempt.status = ExamAttempt.STATUS_AUTO_SUBMITTED
            attempt.auto_submit_reason = "Server timer expired"
            attempt.end_time = timezone.now()
            attempt.save()
            evaluate_attempt(attempt)
            return Response({"error": "Time expired. Attempt auto-submitted.", "expired": True}, status=status.HTTP_400_BAD_REQUEST)

        question_id = request.data.get('question_id')
        selected_option_id = request.data.get('selected_option_id')
        subjective_text = request.data.get('subjective_text')
        is_marked = request.data.get('is_marked_for_review', False)

        question = get_object_or_404(Question, pk=question_id)
        selected_option = Option.objects.filter(pk=selected_option_id).first() if selected_option_id else None

        answer, _ = Answer.objects.update_or_create(
            attempt=attempt,
            question=question,
            defaults={
                'selected_option': selected_option,
                'subjective_text': subjective_text,
                'is_marked_for_review': is_marked,
            }
        )

        return Response({
            "message": "Answer auto-saved",
            "time_remaining_seconds": attempt.time_remaining_seconds(),
            "answer_id": answer.id
        })

class SubmitExamView(APIView):
    """Submits the exam and computes score."""
    permission_classes = [IsStudent]

    @extend_schema(tags=["Attempts"], request=None, responses={200: OpenApiTypes.OBJECT})
    def post(self, request, attempt_id):
        attempt = get_object_or_404(ExamAttempt, pk=attempt_id)
        if attempt.student_id != request.user.id:
            return Response({"error": "Not your attempt"}, status=status.HTTP_403_FORBIDDEN)
        if attempt.status in [ExamAttempt.STATUS_SUBMITTED, ExamAttempt.STATUS_AUTO_SUBMITTED, ExamAttempt.STATUS_EVALUATED]:
            result = Result.objects.filter(attempt=attempt).first()
            return Response({
                "message": "Exam already submitted.",
                "attempt": ExamAttemptSerializer(attempt).data,
                "result": ResultSerializer(result).data if result else None
            })

        attempt.status = ExamAttempt.STATUS_SUBMITTED
        attempt.end_time = timezone.now()
        attempt.save()

        result = evaluate_attempt(attempt)

        return Response({
            "message": "Exam submitted successfully.",
            "attempt": ExamAttemptSerializer(attempt).data,
            "result": ResultSerializer(result).data
        })

class LogViolationView(APIView):
    """Logs violation events from client or proctoring service."""
    permission_classes = [IsStudentOrService]

    @extend_schema(
        tags=["Attempts"],
        parameters=[OpenApiParameter("X-Service-Key", str, OpenApiParameter.HEADER, required=False,
                                     description="Sirf FastAPI proctoring service ke liye")],
        request=inline_serializer("LogViolationRequest", {
            "violation_type": drf_serializers.CharField(),
            "severity_weight": drf_serializers.IntegerField(required=False),
            "details": drf_serializers.CharField(required=False, allow_blank=True),
            "snapshot_data": drf_serializers.CharField(required=False, allow_blank=True),
        }),
        responses={200: OpenApiTypes.OBJECT},
    )
    def post(self, request, attempt_id):
        attempt = get_object_or_404(ExamAttempt, pk=attempt_id)
        # Student login se aaye to sirf apna attempt; service key se aaye to koi bhi
        if request.user.is_authenticated and attempt.student_id != request.user.id:
            return Response({"error": "Not your attempt"}, status=status.HTTP_403_FORBIDDEN)
        violation_type = request.data.get('violation_type')
        severity_weight = int(request.data.get('severity_weight', 1))
        details = request.data.get('details', '')
        snapshot_data = request.data.get('snapshot_data', '')

        vlog = ViolationLog.objects.create(
            attempt=attempt,
            violation_type=violation_type,
            severity_weight=severity_weight,
            details=details,
            snapshot_data=snapshot_data
        )

        attempt.current_violation_score += severity_weight
        attempt.warning_count += 1
        if attempt.current_violation_score >= attempt.exam.max_violation_score:
            attempt.is_flagged = True
        attempt.save()

        # Check if threshold crossed for auto-submit
        auto_submitted = False
        if attempt.current_violation_score >= attempt.exam.max_violation_score:
            if attempt.status == ExamAttempt.STATUS_IN_PROGRESS:
                attempt.status = ExamAttempt.STATUS_AUTO_SUBMITTED
                attempt.auto_submit_reason = f"Violation limit exceeded (Score: {attempt.current_violation_score}/{attempt.exam.max_violation_score})"
                attempt.end_time = timezone.now()
                attempt.save()
                evaluate_attempt(attempt)
                auto_submitted = True

        return Response({
            "violation_id": vlog.id,
            "current_score": attempt.current_violation_score,
            "max_score": attempt.exam.max_violation_score,
            "auto_submitted": auto_submitted,
            "is_flagged": attempt.is_flagged
        })

class AttemptDetailView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["Attempts"], responses=ExamAttemptSerializer)
    def get(self, request, attempt_id):
        attempt = get_object_or_404(ExamAttempt, pk=attempt_id)
        if attempt.student_id != request.user.id and not request.user.is_teacher_user():
            return Response({"error": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
        return Response(ExamAttemptSerializer(attempt).data)

class TeacherAttemptsListView(APIView):
    permission_classes = [IsTeacher]

    @extend_schema(tags=["Teacher"], parameters=[OpenApiParameter("exam", int)], responses=ExamAttemptSerializer(many=True))
    def get(self, request):
        exam_id = request.query_params.get('exam')
        attempts = ExamAttempt.objects.all().order_by('-start_time')
        if exam_id:
            attempts = attempts.filter(exam_id=exam_id)
        return Response(ExamAttemptSerializer(attempts, many=True).data)

class TeacherGradeSubjectiveView(APIView):
    """Allows teacher to award marks and feedback for subjective answers."""
    permission_classes = [IsTeacher]

    @extend_schema(
        tags=["Teacher"],
        request=inline_serializer("GradeSubjectiveRequest", {
            "marks_awarded": drf_serializers.FloatField(),
            "teacher_feedback": drf_serializers.CharField(required=False, allow_blank=True),
        }),
        responses={200: OpenApiTypes.OBJECT},
    )
    def post(self, request, answer_id):
        answer = get_object_or_404(Answer, pk=answer_id)
        marks = float(request.data.get('marks_awarded', 0))
        feedback = request.data.get('teacher_feedback', '')

        if marks > answer.question.marks:
            return Response({"error": f"Marks cannot exceed maximum marks ({answer.question.marks})"}, status=status.HTTP_400_BAD_REQUEST)

        answer.marks_awarded = marks
        answer.teacher_feedback = feedback
        answer.save()

        # Re-evaluate attempt
        result = evaluate_attempt(answer.attempt)

        return Response({
            "message": "Subjective question graded successfully",
            "answer": AnswerSerializer(answer).data,
            "result": ResultSerializer(result).data
        })

class AttemptAuditReportView(APIView):
    """Detailed audit report with student info, score, and all violation records."""
    permission_classes = [IsAuthenticated]

    @extend_schema(tags=["Attempts"], responses={200: OpenApiTypes.OBJECT})
    def get(self, request, attempt_id):
        attempt = get_object_or_404(ExamAttempt, pk=attempt_id)
        if attempt.student_id != request.user.id and not request.user.is_teacher_user():
            return Response({"error": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)
        answers = Answer.objects.filter(attempt=attempt).select_related('question', 'selected_option')
        violations = ViolationLog.objects.filter(attempt=attempt).order_by('timestamp')
        result = Result.objects.filter(attempt=attempt).first()

        return Response({
            "attempt": ExamAttemptSerializer(attempt).data,
            "result": ResultSerializer(result).data if result else None,
            "answers": AnswerSerializer(answers, many=True).data,
            "violations": ViolationLogSerializer(violations, many=True).data,
        })
