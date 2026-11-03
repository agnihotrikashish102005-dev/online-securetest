from rest_framework import serializers
from .models import Course, Exam, Question, Option, ExamAttempt, Answer, Result, ViolationLog
from accounts.serializers import UserSerializer

class CourseSerializer(serializers.ModelSerializer):
    instructor_name = serializers.ReadOnlyField(source='instructor.username')

    class Meta:
        model = Course
        fields = ['id', 'title', 'code', 'description', 'instructor', 'instructor_name', 'created_at']

class OptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Option
        fields = ['id', 'question', 'option_text', 'is_correct']

class OptionStudentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Option
        fields = ['id', 'option_text']

class QuestionSerializer(serializers.ModelSerializer):
    options = OptionSerializer(many=True, read_only=True)

    class Meta:
        model = Question
        fields = ['id', 'course', 'question_text', 'question_type', 'marks', 'negative_marks', 'difficulty', 'options', 'created_at']

class QuestionStudentSerializer(serializers.ModelSerializer):
    options = OptionStudentSerializer(many=True, read_only=True)

    class Meta:
        model = Question
        fields = ['id', 'question_text', 'question_type', 'marks', 'difficulty', 'options']

class ExamSerializer(serializers.ModelSerializer):
    course_name = serializers.ReadOnlyField(source='course.title')
    course_code = serializers.ReadOnlyField(source='course.code')
    question_count = serializers.SerializerMethodField()
    creator_name = serializers.ReadOnlyField(source='created_by.username')

    class Meta:
        model = Exam
        fields = [
            'id', 'course', 'course_name', 'course_code', 'title', 'description',
            'duration_minutes', 'total_marks', 'passing_marks', 'negative_marking_rate',
            'shuffle_questions', 'max_violation_score', 'is_active', 'start_window',
            'end_window', 'created_by', 'creator_name', 'question_count', 'created_at'
        ]

    def get_question_count(self, obj) -> int:
        return obj.questions.count()

class ViolationLogSerializer(serializers.ModelSerializer):
    type_display = serializers.CharField(source='get_violation_type_display', read_only=True)

    class Meta:
        model = ViolationLog
        fields = ['id', 'attempt', 'violation_type', 'type_display', 'severity_weight', 'timestamp', 'details', 'snapshot_data']

class AnswerSerializer(serializers.ModelSerializer):
    question_text = serializers.ReadOnlyField(source='question.question_text')
    question_type = serializers.ReadOnlyField(source='question.question_type')
    max_marks = serializers.ReadOnlyField(source='question.marks')

    class Meta:
        model = Answer
        fields = [
            'id', 'attempt', 'question', 'question_text', 'question_type', 'max_marks',
            'selected_option', 'subjective_text', 'is_marked_for_review', 'marks_awarded',
            'teacher_feedback', 'saved_at'
        ]

class ResultSerializer(serializers.ModelSerializer):
    student_name = serializers.SerializerMethodField()
    student_email = serializers.ReadOnlyField(source='attempt.student.email')
    exam_title = serializers.ReadOnlyField(source='attempt.exam.title')

    class Meta:
        model = Result
        fields = [
            'id', 'attempt', 'student_name', 'student_email', 'exam_title',
            'total_score', 'max_score', 'percentage', 'grade', 'rank',
            'is_passed', 'evaluated_at'
        ]

    def get_student_name(self, obj) -> str:
        s = obj.attempt.student
        return s.get_full_name() or s.username

class ExamAttemptSerializer(serializers.ModelSerializer):
    student_name = serializers.SerializerMethodField()
    exam_title = serializers.ReadOnlyField(source='exam.title')
    duration_minutes = serializers.ReadOnlyField(source='exam.duration_minutes')
    max_violation_score = serializers.ReadOnlyField(source='exam.max_violation_score')
    time_remaining_seconds = serializers.SerializerMethodField()
    result = ResultSerializer(read_only=True)
    violations = ViolationLogSerializer(many=True, read_only=True)

    class Meta:
        model = ExamAttempt
        fields = [
            'id', 'exam', 'exam_title', 'student', 'student_name', 'start_time',
            'end_time', 'status', 'current_violation_score', 'max_violation_score',
            'warning_count', 'is_flagged', 'auto_submit_reason', 'duration_minutes',
            'time_remaining_seconds', 'result', 'violations'
        ]

    def get_student_name(self, obj) -> str:
        return obj.student.get_full_name() or obj.student.username

    def get_time_remaining_seconds(self, obj) -> int:
        return obj.time_remaining_seconds()
