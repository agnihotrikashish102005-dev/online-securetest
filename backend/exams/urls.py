from django.urls import path
from .report_views import AttemptReportPDFView
from .views import (
    CourseListCreateView, ExamListCreateView, ExamDetailView,
    QuestionListCreateView, StartExamAttemptView, SaveAnswerView,
    SubmitExamView, LogViolationView, AttemptDetailView,
    TeacherAttemptsListView, TeacherGradeSubjectiveView, AttemptAuditReportView
)

urlpatterns = [
    path('courses/', CourseListCreateView.as_view(), name='courses_list_create'),
    path('', ExamListCreateView.as_view(), name='exams_list_create'),
    path('<int:pk>/', ExamDetailView.as_view(), name='exam_detail'),
    path('questions/', QuestionListCreateView.as_view(), name='questions_list_create'),
    path('<int:exam_id>/start/', StartExamAttemptView.as_view(), name='start_attempt'),
    path('attempts/<int:attempt_id>/', AttemptDetailView.as_view(), name='attempt_detail'),
    path('attempts/<int:attempt_id>/save-answer/', SaveAnswerView.as_view(), name='save_answer'),
    path('attempts/<int:attempt_id>/submit/', SubmitExamView.as_view(), name='submit_exam'),
    path('attempts/<int:attempt_id>/log-violation/', LogViolationView.as_view(), name='log_violation'),
    path('attempts/<int:attempt_id>/audit-report/', AttemptAuditReportView.as_view(), name='attempt_audit_report'),
    path('attempts/<int:attempt_id>/report/pdf/', AttemptReportPDFView.as_view(), name='attempt_report_pdf'),
    path('teacher/attempts/', TeacherAttemptsListView.as_view(), name='teacher_attempts_list'),
    path('teacher/answers/<int:answer_id>/grade/', TeacherGradeSubjectiveView.as_view(), name='grade_subjective'),
]
