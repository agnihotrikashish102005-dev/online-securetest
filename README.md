# OnlineSecureTest AI — Online Examination & AI Proctoring Suite

An enterprise-ready, dual-engine Online Examination and Automated AI Invigilation System. Built using **Django** (Core Backend, RBAC, Assessment Engine, Evaluation, Reporting) and **FastAPI** (Real-Time Microservice, WebSockets, OpenCV Computer Vision, Live Invigilator Broadcasting), coupled with a modern responsive frontend.

---

## 1. Problem Statement
In online and remote examinations, academic integrity is compromised through unauthorized actions:
- **Tab switching & search engine lookups**
- **Window focus changes & background communications**
- **Multiple unauthorized individuals present in the room**
- **Candidate absence during examination**
- **Unauthorized copying, pasting, and clipboard sharing**

Manual invigilation for hundreds of concurrent candidates is impractical. **OnlineSecureTest AI** provides continuous automated invigilation, behavioral tracking, real-time violation scoring, and live alerts for instructors.

---

## 2. System Architecture

```
                                 ┌──────────────────────────────────┐
                                 │   Frontend Application (Web)    │
                                 │  Student Arena & Teacher Hub     │
                                 └─────────────────┬────────────────┘
                                                   │
                         ┌─────────────────────────┴────────────────────────┐
                         │ HTTP / REST                              WebSocket│
                         ▼                                                  ▼
       ┌────────────────────────────────────┐             ┌────────────────────────────────────┐
       │     Django Core Backend (8000)     │             │    FastAPI Proctor Microservice    │
       ├────────────────────────────────────┤             ├────────────────────────────────────┤
       │ • User RBAC (Admin/Teacher/Student)│             │ • WebSocket Endpoint (/ws/proctor) │
       │ • Exam & Question Bank Management  │◄──(Sync)────│ • OpenCV Computer Vision Engine    │
       │ • Shuffled Question Delivery       │             │ • Behavioral Event Ingestion       │
       │ • Server-Enforced Countdown Timer  │             │ • Weighted Violation Scoring       │
       │ • Auto-Grading & Subjective Portal │             │ • Live Teacher Broadcast Hub       │
       │ • Audit Report Generation          │             │ • Auto-Termination Signals         │
       └─────────────────┬──────────────────┘             └────────────────────────────────────┘
                         │
                         ▼
       ┌────────────────────────────────────┐
       │   Database: SQLite / PostgreSQL    │
       └────────────────────────────────────┘
```

---

## 3. Core Modules

| Module | Technology | Responsibility |
|---|---|---|
| **Auth & RBAC** | Django Auth / REST | Role-based authorization (`ADMIN`, `TEACHER`, `STUDENT`). |
| **Question Bank** | Django ORM | MCQ and Subjective question storage with courses, marks, negative marks, and difficulty tags. |
| **Exam Engine** | Django + JS Engine | Server-validated timer countdown, atomic auto-saving of answers, per-candidate question & option randomization. |
| **AI Proctoring Service** | FastAPI + OpenCV + WebSockets | Face absence detection, multiple face detection, head turn/gaze shift, client event processing. |
| **Evaluation Engine** | Python / Django | Instant automated scoring for MCQs (with negative marking), teacher review portal for subjective questions, automated rank & percentile calculation. |
| **Audit & Reporting** | Django + Frontend | Forensic violation timeline with timestamps, severity scores, and print-ready PDF export. |

---

## 4. Proctoring Techniques

### A. Browser-Level Security (Client-Side Interception)
- **Tab Switching**: Captured via `document.addEventListener('visibilitychange')`. Flagged when document enters hidden state (+2 pts).
- **Window Blur / Loss of Focus**: Captured via `window.addEventListener('blur')`. Flagged when candidate clicks outside the exam browser (+1 pt).
- **Mandatory Fullscreen**: Captured via Fullscreen API. Exiting triggers an urgent warning modal and logs a violation (+3 pts).
- **Clipboard & Right-Click Prevention**: Blocks `contextmenu`, `copy`, `cut`, `paste`, and shortcuts like `Ctrl+C`, `Ctrl+V`, `F12` (DevTools), and `Ctrl+U` (+2 pts).

### B. Computer Vision (Webcam OpenCV Engine)
- **Periodic Frame Ingestion**: Captures compressed canvas snapshots every 3 seconds over WebSocket (conserves 95%+ network bandwidth compared to streaming raw video).
- **Face Absence**: Detects 0 faces across consecutive frames (+3 pts).
- **Multiple Faces**: Detects 2+ faces in frame, flagging unauthorized assistance (+5 pts).
- **Head Turned / Looking Away**: Measures horizontal facial offset and eye absence (+2 pts).

### C. Progressive Violation Scoring & Thresholds
- Each violation carries an assigned severity weight.
- When `current_violation_score >= max_violation_score` (default: 10 pts):
  1. The system flags the examinee's session.
  2. An automatic termination signal is broadcasted via WebSocket.
  3. The exam is automatically submitted with status `AUTO_SUBMITTED` and the exact audit rationale recorded.

---

## 5. Technical Boundaries & Clear Limitations
As per system specifications, here is an explicit disclosure of technical boundaries in browser-based proctoring:

1. **Native Mobile App Store Packages (APK / IPA)**:
   - *Status*: The web client is responsive across desktop, tablet, and mobile browsers. However, native Android APK or iOS IPA compilation requires dedicated native toolchains and app store packaging.
2. **Hardware-Level OS Sandbox Lockdown**:
   - *Status*: Web browsers run inside secure sandboxes. JavaScript cannot detect external hardware HDMI splitters, secondary physical displays hooked through splitters, or smartphones positioned out of the webcam’s field of view. Operating system-level lockdown requires dedicated kernel software (e.g. Safe Exam Browser / SEB).
3. **Heavy Deep Neural Gaze Networks**:
   - *Status*: Heavy 500MB+ PyTorch/CUDA-based neural models cannot run in real time on standard client/server CPUs without high latency. We implement an optimized OpenCV Haar Cascade detector that executes in <30ms on standard CPUs.
4. **Real-Time Voice Separation & Transcription**:
   - *Status*: Background noise level spikes can be flagged, but conversational speaker separation and continuous Whisper speech-to-text require dedicated GPU clusters.

---

## 6. Database Schema (Key Models)

- `User`: Custom user model with `role` (`ADMIN`, `TEACHER`, `STUDENT`).
- `Course`: Course metadata and assigned instructor.
- `Exam`: Title, duration, passing marks, negative marking rate, shuffle flag, max violation threshold.
- `Question`: Course link, question text, type (`MCQ` or `SUBJECTIVE`), marks, negative marks, difficulty.
- `Option`: MCQ choices with `is_correct` boolean.
- `ExamAttempt`: Candidate session, start/end timestamps, status, violation score, auto-submit reason.
- `Answer`: Attempt link, question link, selected option, subjective text, awarded marks, teacher feedback.
- `Result`: Attempt link, total score, max score, percentage, grade, rank, pass/fail status.
- `ViolationLog`: Attempt link, violation type, severity weight, timestamp, forensic details, snapshot data.

---

## 7. Viva Questions & Model Answers

### Q1: Why use Django and FastAPI together instead of a single framework?
> **Answer**: Django excels at relational ORM, robust authentication, administrative panels, and CRUD operations. However, long-lived bidirectional WebSockets and high-throughput computer vision frame analysis require non-blocking asynchronous event loops. FastAPI provides native ASGI async concurrency, handling real-time WebSocket traffic and OpenCV processing without blocking Django's database transactions.

### Q2: Why is the examination timer enforced on the server?
> **Answer**: Client-side JavaScript timers and local storage can be manipulated by examinees via browser Developer Tools or clock adjustments. The server tracks the attempt's immutable `start_time` in the database and verifies duration on every auto-save and submission request.

### Q3: How does frame transmission work without consuming excessive bandwidth?
> **Answer**: Instead of continuous 30 FPS video streaming (which requires 1.5–3.0 Mbps per examinee), the client draws the video frame onto an offscreen HTML5 canvas every 3 seconds, compresses it to JPEG (quality: 0.6, ~25KB), and sends it over a lightweight WebSocket channel. This reduces bandwidth consumption by over 90%.

### Q4: How are false positives handled in face detection?
> **Answer**: Instead of terminating an exam on a single missed frame (which could be caused by temporary lighting drops or blinking), the system requires consecutive absent frames before logging a violation. Furthermore, violations increment a weighted cumulative score rather than causing an immediate failure.

### Q5: How would you scale this architecture to 10,000 concurrent students?
> **Answer**:
> 1. Use Redis as a Pub/Sub message broker between FastAPI WebSocket nodes.
> 2. Run multiple FastAPI worker processes behind an Nginx or AWS ALB reverse proxy with sticky sessions or WebSocket load balancing.
> 3. Store violation snapshots in cloud object storage (Amazon S3 / Google Cloud Storage) and database records in PostgreSQL with connection pooling (PgBouncer).

---

## 8. Five-Minute Demo Walkthrough

1. **Step 1 — Start the System**:
   - Double-click `run_local.bat` or run `./run_local.ps1`.
   - Open `http://localhost:8000/`.
2. **Step 2 — Switch to Teacher**:
   - Click "Teacher" in the top bar role switcher.
   - Go to "Live Invigilation Hub" to see the active monitoring dashboard and live alert ticker.
3. **Step 3 — Switch to Student & Launch Exam**:
   - Click "Student" in the top bar.
   - Click "Enter AI Monitored Exam" on the CS101 Midterm card.
   - Complete the System Hardware Check (webcam preview, fullscreen prompt, honor code agreement).
4. **Step 4 — Trigger Proctoring Violations**:
   - **Tab Switch**: Switch to another tab for 2 seconds. Return to see the logged violation (+2 pts).
   - **Cover Camera / Face Absent**: Step out of webcam view for 5 seconds. See the warning banner turn red (+3 pts).
   - **Bring a Second Face**: Have another person enter camera view. See the "Multiple Faces Detected" alert (+5 pts).
5. **Step 5 — Threshold Auto-Submission**:
   - Once total violation points reach 10, the system triggers automatic submission.
6. **Step 6 — Review Result & Teacher Grading**:
   - Inspect the comprehensive Forensic Audit Report showing timestamps, violation types, and grades.
   - Switch to Teacher role, open "Review & Grade", and award marks/feedback for subjective questions.

---

## 9. Running the System

### Prerequisites
- Python 3.10+ (Tested on Python 3.13)
- Modern web browser (Chrome, Edge, Firefox)

### Option A: Local Execution (Windows)
```powershell
# Double-click or run:
.\run_local.bat
# or in PowerShell:
.\run_local.ps1
```

### Option B: Manual Terminal Execution
```bash
# Terminal 1 - Django Backend
cd backend
python manage.py migrate
python seed_demo_data.py
python manage.py runserver 0.0.0.0:8000

# Terminal 2 - FastAPI Proctoring Service
cd proctoring_service
python -m uvicorn main:app --host 0.0.0.0 --port 8001 --reload
```

### Option C: Docker Compose
```bash
docker-compose up --build
```

---

## 10. Default Credentials

| Role | Username | Password | Email |
|---|---|---|---|
| **Admin** | `admin` | `admin123` | `admin@proctor.edu` |
| **Teacher** | `teacher` | `teacher123` | `teacher@proctor.edu` |
| **Student** | `student` | `student123` | `student@proctor.edu` |


## Screenshots

### Login
![Login](docs/screenshots/01-login.jpeg)

### Student Portal
![Student Portal](docs/screenshots/02-student-portal.jpeg)

### Pre-check
![Pre-check](docs/screenshots/03-precheck.jpeg)

### Teacher Dashboard
![Teacher Dashboard](docs/screenshots/04-teacher-dashboard.jpeg)

### Violation Audit Log
![Violation Log](docs/screenshots/05-violation-log.jpeg)

### Exam Result
![Result](docs/screenshots/06-result.jpeg)

### Hardware Security & Verification
![Security](docs/screenshots/07-hardware-security-verification.jpeg)

## Documents
- [Project Report](docs/Online_SecureTest_Report.pdf)
- [Presentation](docs/Online_SecureTest_Presentation.pdf)
