from django.db import models
from django.conf import settings
from django.utils import timezone

User = settings.AUTH_USER_MODEL

class Course(models.Model):
    title = models.CharField(max_length=200)
    code = models.CharField(max_length=50, unique=True)
    description = models.TextField(blank=True)
    instructor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='instructed_courses')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.code} - {self.title}"

class Exam(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='exams')
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    duration_minutes = models.PositiveIntegerField(default=30)
    total_marks = models.FloatField(default=100.0)
    passing_marks = models.FloatField(default=40.0)
    negative_marking_rate = models.FloatField(default=0.25, help_text="Fraction or marks deducted per wrong MCQ")
    shuffle_questions = models.BooleanField(default=True)
    max_violation_score = models.PositiveIntegerField(default=15, help_text="Threshold to auto-terminate attempt")
    is_active = models.BooleanField(default=True)
    start_window = models.DateTimeField(default=timezone.now)
    end_window = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_exams')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.title} ({self.course.code})"

class Question(models.Model):
    TYPE_MCQ = 'MCQ'
    TYPE_SUBJECTIVE = 'SUBJECTIVE'
    TYPE_CHOICES = [
        (TYPE_MCQ, 'Multiple Choice (MCQ)'),
        (TYPE_SUBJECTIVE, 'Subjective / Descriptive'),
    ]

    DIFFICULTY_EASY = 'EASY'
    DIFFICULTY_MEDIUM = 'MEDIUM'
    DIFFICULTY_HARD = 'HARD'
    DIFFICULTY_CHOICES = [
        (DIFFICULTY_EASY, 'Easy'),
        (DIFFICULTY_MEDIUM, 'Medium'),
        (DIFFICULTY_HARD, 'Hard'),
    ]

    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='questions')
    exams = models.ManyToManyField(Exam, related_name='questions', blank=True)
    question_text = models.TextField()
    question_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default=TYPE_MCQ)
    marks = models.FloatField(default=2.0)
    negative_marks = models.FloatField(default=0.5)
    difficulty = models.CharField(max_length=20, choices=DIFFICULTY_CHOICES, default=DIFFICULTY_MEDIUM)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"[{self.get_question_type_display()}] {self.question_text[:60]}"

class Option(models.Model):
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='options')
    option_text = models.CharField(max_length=500)
    is_correct = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.option_text} ({'Correct' if self.is_correct else 'Incorrect'})"

class ExamAttempt(models.Model):
    STATUS_IN_PROGRESS = 'IN_PROGRESS'
    STATUS_SUBMITTED = 'SUBMITTED'
    STATUS_AUTO_SUBMITTED = 'AUTO_SUBMITTED'
    STATUS_EVALUATED = 'EVALUATED'
    STATUS_CHOICES = [
        (STATUS_IN_PROGRESS, 'In Progress'),
        (STATUS_SUBMITTED, 'Submitted'),
        (STATUS_AUTO_SUBMITTED, 'Auto Submitted (Violations/Timeout)'),
        (STATUS_EVALUATED, 'Evaluated'),
    ]

    exam = models.ForeignKey(Exam, on_delete=models.CASCADE, related_name='attempts')
    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name='exam_attempts')
    start_time = models.DateTimeField(default=timezone.now)
    end_time = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default=STATUS_IN_PROGRESS)
    current_violation_score = models.IntegerField(default=0)
    warning_count = models.IntegerField(default=0)
    is_flagged = models.BooleanField(default=False)
    auto_submit_reason = models.TextField(blank=True, null=True)

    def is_time_expired(self):
        elapsed = (timezone.now() - self.start_time).total_seconds()
        allowed = self.exam.duration_minutes * 60 + 30 # 30 seconds buffer
        return elapsed > allowed

    def time_remaining_seconds(self):
        elapsed = (timezone.now() - self.start_time).total_seconds()
        total_seconds = self.exam.duration_minutes * 60
        remaining = total_seconds - elapsed
        return max(0, int(remaining))

    def __str__(self):
        return f"{self.student.username} - {self.exam.title} ({self.status})"

class Answer(models.Model):
    attempt = models.ForeignKey(ExamAttempt, on_delete=models.CASCADE, related_name='answers')
    question = models.ForeignKey(Question, on_delete=models.CASCADE)
    selected_option = models.ForeignKey(Option, on_delete=models.SET_NULL, null=True, blank=True)
    subjective_text = models.TextField(blank=True, null=True)
    is_marked_for_review = models.BooleanField(default=False)
    marks_awarded = models.FloatField(null=True, blank=True)
    teacher_feedback = models.TextField(blank=True, null=True)
    saved_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('attempt', 'question')

    def __str__(self):
        return f"Answer for Q#{self.question.id} in Attempt#{self.attempt.id}"

class Result(models.Model):
    attempt = models.OneToOneField(ExamAttempt, on_delete=models.CASCADE, related_name='result')
    total_score = models.FloatField(default=0.0)
    max_score = models.FloatField(default=0.0)
    percentage = models.FloatField(default=0.0)
    grade = models.CharField(max_length=5, default='F')
    rank = models.PositiveIntegerField(null=True, blank=True)
    is_passed = models.BooleanField(default=False)
    evaluated_at = models.DateTimeField(auto_now_add=True)

    def calculate_grade(self):
        if self.percentage >= 90: return 'A+'
        if self.percentage >= 80: return 'A'
        if self.percentage >= 70: return 'B'
        if self.percentage >= 60: return 'C'
        if self.percentage >= 50: return 'D'
        return 'F'

    def __str__(self):
        return f"Result: {self.attempt.student.username} - {self.total_score}/{self.max_score} ({self.grade})"

class ViolationLog(models.Model):
    TYPE_TAB_SWITCH = 'TAB_SWITCH'
    TYPE_WINDOW_BLUR = 'WINDOW_BLUR'
    TYPE_FULLSCREEN_EXIT = 'FULLSCREEN_EXIT'
    TYPE_FACE_ABSENT = 'FACE_ABSENT'
    TYPE_MULTIPLE_FACES = 'MULTIPLE_FACES'
    TYPE_LOOKING_AWAY = 'LOOKING_AWAY'
    TYPE_COPY_PASTE = 'COPY_PASTE'
    TYPE_DEVTOOLS_OPEN = 'DEVTOOLS_OPEN'

    TYPE_CHOICES = [
        (TYPE_TAB_SWITCH, 'Tab Switch / Backgrounded'),
        (TYPE_WINDOW_BLUR, 'Window Focus Loss'),
        (TYPE_FULLSCREEN_EXIT, 'Fullscreen Mode Exited'),
        (TYPE_FACE_ABSENT, 'Face Absent from Camera'),
        (TYPE_MULTIPLE_FACES, 'Multiple Faces Detected'),
        (TYPE_LOOKING_AWAY, 'Gaze / Head Turned Away'),
        (TYPE_COPY_PASTE, 'Copy / Paste / Context Menu Attempt'),
        (TYPE_DEVTOOLS_OPEN, 'Developer Tools / Inspect Attempt'),
    ]

    attempt = models.ForeignKey(ExamAttempt, on_delete=models.CASCADE, related_name='violations')
    violation_type = models.CharField(max_length=40, choices=TYPE_CHOICES)
    severity_weight = models.IntegerField(default=1)
    timestamp = models.DateTimeField(auto_now_add=True)
    details = models.TextField(blank=True, default='')
    snapshot_data = models.TextField(blank=True, null=True, help_text="Base64 or path to webcam snapshot evidence")

    def __str__(self):
        return f"[{self.violation_type} | +{self.severity_weight}pts] Attempt#{self.attempt.id} at {self.timestamp.strftime('%H:%M:%S')}"
