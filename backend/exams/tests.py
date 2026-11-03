from django.test import TestCase
from accounts.models import User
from exams.models import Course, Exam, Question, Option, ExamAttempt, Answer, Result
from exams.evaluation import evaluate_attempt

class ExamEvaluationTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(username='prof_test', password='password123', role=User.ROLE_TEACHER)
        self.student = User.objects.create_user(username='student_test', password='password123', role=User.ROLE_STUDENT)
        self.course = Course.objects.create(title='Software Testing', code='SE101', instructor=self.teacher)
        self.exam = Exam.objects.create(
            title='Unit Test Exam',
            course=self.course,
            duration_minutes=20,
            total_marks=10.0,
            passing_marks=4.0,
            negative_marking_rate=0.25,
            created_by=self.teacher
        )
        # Question 1: MCQ (2 marks)
        self.q1 = Question.objects.create(course=self.course, question_text="What is 2 + 2?", question_type=Question.TYPE_MCQ, marks=2.0, negative_marks=0.5)
        self.q1_opt_correct = Option.objects.create(question=self.q1, option_text="4", is_correct=True)
        self.q1_opt_wrong = Option.objects.create(question=self.q1, option_text="5", is_correct=False)
        self.exam.questions.add(self.q1)

    def test_correct_mcq_evaluation(self):
        attempt = ExamAttempt.objects.create(exam=self.exam, student=self.student)
        Answer.objects.create(attempt=attempt, question=self.q1, selected_option=self.q1_opt_correct)
        
        result = evaluate_attempt(attempt)
        self.assertEqual(result.total_score, 2.0)
        self.assertEqual(result.grade, 'A+')
        self.assertFalse(result.is_passed) # 2.0 < 4.0 passing

    def test_negative_marking_evaluation(self):
        attempt = ExamAttempt.objects.create(exam=self.exam, student=self.student)
        Answer.objects.create(attempt=attempt, question=self.q1, selected_option=self.q1_opt_wrong)
        
        result = evaluate_attempt(attempt)
        # Total score shouldn't drop below 0
        self.assertEqual(result.total_score, 0.0)
        self.assertEqual(result.grade, 'F')
