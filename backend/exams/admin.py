from django.contrib import admin
from .models import Course, Exam, Question, Option, ExamAttempt, Answer, Result, ViolationLog

class OptionInline(admin.TabularInline):
    model = Option
    extra = 4

@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ('code', 'title', 'instructor', 'created_at')
    search_fields = ('code', 'title')

@admin.register(Exam)
class ExamAdmin(admin.ModelAdmin):
    list_display = ('title', 'course', 'duration_minutes', 'total_marks', 'passing_marks', 'is_active', 'created_by')
    list_filter = ('course', 'is_active')

@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ('question_text_short', 'course', 'question_type', 'marks', 'difficulty')
    list_filter = ('course', 'question_type', 'difficulty')
    inlines = [OptionInline]

    def question_text_short(self, obj):
        return obj.question_text[:50]

@admin.register(ExamAttempt)
class ExamAttemptAdmin(admin.ModelAdmin):
    list_display = ('student', 'exam', 'status', 'current_violation_score', 'warning_count', 'is_flagged', 'start_time')
    list_filter = ('status', 'is_flagged', 'exam')

@admin.register(Answer)
class AnswerAdmin(admin.ModelAdmin):
    list_display = ('attempt', 'question', 'selected_option', 'marks_awarded', 'saved_at')
    list_filter = ('attempt__exam',)

@admin.register(Result)
class ResultAdmin(admin.ModelAdmin):
    list_display = ('attempt', 'total_score', 'max_score', 'percentage', 'grade', 'rank', 'is_passed')
    list_filter = ('is_passed', 'grade')

@admin.register(ViolationLog)
class ViolationLogAdmin(admin.ModelAdmin):
    list_display = ('attempt', 'violation_type', 'severity_weight', 'timestamp')
    list_filter = ('violation_type',)
