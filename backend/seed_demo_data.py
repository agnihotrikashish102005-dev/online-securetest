import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'exam_system.settings')
django.setup()

from accounts.models import User
from exams.models import Course, Exam, Question, Option

def seed():
    print("Seeding demo data for Online Exam & Proctoring System...")

    # 1. Create Users
    admin, _ = User.objects.get_or_create(
        username='admin',
        defaults={
            'email': 'admin@proctor.edu',
            'first_name': 'System',
            'last_name': 'Administrator',
            'role': User.ROLE_ADMIN,
            'is_staff': True,
            'is_superuser': True
        }
    )
    admin.set_password('admin123')
    admin.save()
    print("Created Admin user: admin / admin123")

    teacher, _ = User.objects.get_or_create(
        username='teacher',
        defaults={
            'email': 'teacher@proctor.edu',
            'first_name': 'Dr. Sarah',
            'last_name': 'Jenkins',
            'role': User.ROLE_TEACHER,
            'is_staff': True,
        }
    )
    teacher.set_password('teacher123')
    teacher.save()
    print("Created Teacher user: teacher / teacher123")

    student, _ = User.objects.get_or_create(
        username='student',
        defaults={
            'email': 'student@proctor.edu',
            'first_name': 'Alex',
            'last_name': 'Morgan',
            'role': User.ROLE_STUDENT,
        }
    )
    student.set_password('student123')
    student.save()
    print("Created Student user: student / student123")

    # 2. Create Courses
    course_cs, _ = Course.objects.get_or_create(
        code='CS101',
        defaults={
            'title': 'Introduction to Computer Science & Web Engineering',
            'description': 'Core fundamentals of client-server architecture, protocols, and security.',
            'instructor': teacher
        }
    )

    course_ds, _ = Course.objects.get_or_create(
        code='CS201',
        defaults={
            'title': 'Data Structures & Modern Algorithms',
            'description': 'Analysis of tree structures, graphs, sorting, and complexity metrics.',
            'instructor': teacher
        }
    )

    # 3. Create Exam
    exam, _ = Exam.objects.get_or_create(
        title='Midterm: Systems Architecture & AI Proctoring',
        course=course_cs,
        defaults={
            'description': 'Covers client-server security, real-time protocols, and proctoring algorithms.',
            'duration_minutes': 15,
            'total_marks': 20.0,
            'passing_marks': 8.0,
            'negative_marking_rate': 0.25,
            'shuffle_questions': True,
            'max_violation_score': 10,
            'is_active': True,
            'created_by': teacher
        }
    )

    # 4. Create Questions
    q_data = [
        {
            'text': 'Which protocol does WebSocket initially use for establishing a bidirectional connection handshake?',
            'type': Question.TYPE_MCQ,
            'marks': 2.0,
            'negative': 0.5,
            'difficulty': Question.DIFFICULTY_EASY,
            'options': [
                ('HTTP / 1.1 Upgrade Handshake', True),
                ('Raw FTP Connection', False),
                ('SMTP Mail Exchange', False),
                ('SSH Secure Shell Tunnel', False)
            ]
        },
        {
            'text': 'In computer vision proctoring, which classical algorithm is widely recognized for rapid real-time facial feature cascades?',
            'type': Question.TYPE_MCQ,
            'marks': 2.0,
            'negative': 0.5,
            'difficulty': Question.DIFFICULTY_MEDIUM,
            'options': [
                ('Viola-Jones Haar Cascade Framework', True),
                ('Dijkstra Shortest Path Search', False),
                ('K-Means Centroid Partitioning', False),
                ('Floyd-Warshall Dynamic Matrix', False)
            ]
        },
        {
            'text': 'What browser JavaScript API event reliably detects when an examinee shifts focus or switches to another browser tab?',
            'type': Question.TYPE_MCQ,
            'marks': 2.0,
            'negative': 0.5,
            'difficulty': Question.DIFFICULTY_EASY,
            'options': [
                ('document.addEventListener("visibilitychange")', True),
                ('window.addEventListener("scroll")', False),
                ('document.addEventListener("selectionchange")', False),
                ('window.addEventListener("resize")', False)
            ]
        },
        {
            'text': 'Why must examination countdown timers be strictly validated and enforced on the server side?',
            'type': Question.TYPE_MCQ,
            'marks': 2.0,
            'negative': 0.5,
            'difficulty': Question.DIFFICULTY_EASY,
            'options': [
                ('Client JavaScript state and timers can be modified via DevTools or script injection', True),
                ('Browsers lack precision to count seconds', False),
                ('Server timers are required by CSS specifications', False),
                ('Operating systems pause JavaScript execution on every keystroke', False)
            ]
        },
        {
            'text': 'Explain why capturing periodic webcam snapshot frames (e.g. every 3-5 seconds) is preferred over continuous high-definition RTSP video streaming in scalable proctoring systems.',
            'type': Question.TYPE_SUBJECTIVE,
            'marks': 6.0,
            'negative': 0.0,
            'difficulty': Question.DIFFICULTY_MEDIUM,
            'options': []
        },
        {
            'text': 'Discuss how proctoring systems balance false-positive face detection alerts (such as temporary lighting drop or eye blinking) against strict anti-cheating enforcement using weighted violation scoring.',
            'type': Question.TYPE_SUBJECTIVE,
            'marks': 6.0,
            'negative': 0.0,
            'difficulty': Question.DIFFICULTY_HARD,
            'options': []
        }
    ]

    for item in q_data:
        q, _ = Question.objects.get_or_create(
            course=course_cs,
            question_text=item['text'],
            defaults={
                'question_type': item['type'],
                'marks': item['marks'],
                'negative_marks': item['negative'],
                'difficulty': item['difficulty']
            }
        )
        exam.questions.add(q)
        if item['type'] == Question.TYPE_MCQ:
            for opt_text, is_corr in item['options']:
                Option.objects.get_or_create(
                    question=q,
                    option_text=opt_text,
                    defaults={'is_correct': is_corr}
                )

    print(f"Seeded Exam: '{exam.title}' with {exam.questions.count()} questions.")
    print("Demo data seeded successfully!")

if __name__ == '__main__':
    seed()
