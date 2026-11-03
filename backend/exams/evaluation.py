from django.utils import timezone
from .models import ExamAttempt, Answer, Result, Question

def evaluate_attempt(attempt: ExamAttempt) -> Result:
    """
    Evaluates an exam attempt:
    - Auto-grades MCQs (with negative marking if configured)
    - Incorporates subjective marks (if already awarded by teacher)
    - Generates or updates the Result object
    - Computes rank across attempts for this exam
    """
    exam = attempt.exam
    answers = Answer.objects.filter(attempt=attempt).select_related('question', 'selected_option')
    
    total_score = 0.0
    max_score = 0.0
    all_subjective_graded = True

    # Get all questions associated with this exam
    exam_questions = exam.questions.all()
    if not exam_questions.exists():
        # Fallback to questions for this course
        exam_questions = Question.objects.filter(course=exam.course)

    max_score = sum(q.marks for q in exam_questions) or exam.total_marks

    # Map answers by question_id
    answers_by_qid = {ans.question_id: ans for ans in answers}

    for question in exam_questions:
        ans = answers_by_qid.get(question.id)
        if question.question_type == Question.TYPE_MCQ:
            if ans and ans.selected_option:
                if ans.selected_option.is_correct:
                    ans.marks_awarded = question.marks
                    total_score += question.marks
                else:
                    deduction = question.negative_marks or (question.marks * exam.negative_marking_rate)
                    ans.marks_awarded = -abs(deduction)
                    total_score -= abs(deduction)
            else:
                # Unanswered
                if ans:
                    ans.marks_awarded = 0.0
            if ans:
                ans.save()
        elif question.question_type == Question.TYPE_SUBJECTIVE:
            if ans and ans.marks_awarded is not None:
                total_score += ans.marks_awarded
            else:
                all_subjective_graded = False

    # Prevent negative overall score
    total_score = max(0.0, round(total_score, 2))
    percentage = round((total_score / max_score * 100), 2) if max_score > 0 else 0.0
    is_passed = total_score >= exam.passing_marks

    result, created = Result.objects.get_or_create(
        attempt=attempt,
        defaults={
            'total_score': total_score,
            'max_score': max_score,
            'percentage': percentage,
            'is_passed': is_passed,
        }
    )

    if not created:
        result.total_score = total_score
        result.max_score = max_score
        result.percentage = percentage
        result.is_passed = is_passed

    result.grade = result.calculate_grade()
    result.save()

    # If all questions graded, set status to EVALUATED
    if all_subjective_graded or not exam_questions.filter(question_type=Question.TYPE_SUBJECTIVE).exists():
        attempt.status = ExamAttempt.STATUS_EVALUATED
        attempt.save(update_fields=['status'])

    # Recompute ranks for all evaluated attempts of this exam
    update_exam_ranks(exam)

    return result

def update_exam_ranks(exam):
    """Computes and updates rank for all completed attempts of an exam."""
    results = Result.objects.filter(attempt__exam=exam).order_by('-total_score', 'evaluated_at')
    for rank, res in enumerate(results, start=1):
        if res.rank != rank:
            res.rank = rank
            res.save(update_fields=['rank'])
