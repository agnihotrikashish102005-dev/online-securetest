/**
 * App Master Controller: Routing, Session Management, Pre-check Modal, and Audit Viewer
 */
class App {
  constructor() {
    this.currentUser = null;
    this.currentExamId = null;
    this.preCheckStream = null;
  }

  async init() {
    this.initTheme();
    this.bindEvents();
    const authState = await API.getMe();
    if (authState.authenticated && authState.user) {
      this.setUser(authState.user);
      this.loadExams();
    } else {
      this.showAuth();
      this.showView("view-auth");
    }
  }

  setUser(user) {
    this.currentUser = user;
    const fullName = `${user.first_name || ""} ${user.last_name || ""}`.trim() || user.username;
    const badge = document.getElementById("user-badge");
    if (badge) {
      badge.innerHTML = `
        <span class="w-2 h-2 rounded-full bg-emerald-500"></span>
        <span class="font-semibold text-slate-800">${fullName}</span>
        <span class="text-xs px-2 py-0.5 rounded bg-indigo-100 text-indigo-700 font-bold uppercase">${user.role}</span>
      `;
      badge.classList.remove("hidden");
      badge.classList.add("flex");
    }
    document.getElementById("logout-btn")?.classList.remove("hidden");

    this.updateNavigationForRole(user.role);
  }

  showAuth() {
    this.currentUser = null;
    ["nav-student-btn", "nav-teacher-btn", "nav-admin-btn", "logout-btn"].forEach(id =>
      document.getElementById(id)?.classList.add("hidden")
    );
    const badge = document.getElementById("user-badge");
    if (badge) {
      badge.innerHTML = "";
      badge.classList.add("hidden");
      badge.classList.remove("flex");
    }
  }

  showAuthTab(tab) {
    const isLogin = tab === "login";
    document.getElementById("login-form").classList.toggle("hidden", !isLogin);
    document.getElementById("register-form").classList.toggle("hidden", isLogin);
    const on = "flex-1 py-2 rounded-lg bg-white shadow text-indigo-700";
    const off = "flex-1 py-2 rounded-lg text-slate-600";
    document.getElementById("tab-login").className = isLogin ? on : off;
    document.getElementById("tab-register").className = isLogin ? off : on;
  }

  async handleLogin(e) {
    e.preventDefault();
    const errBox = document.getElementById("login-error");
    errBox.classList.add("hidden");
    const fd = new FormData(e.target);
    try {
      const res = await API.login(fd.get("username"), fd.get("password"));
      if (res && res.user) {
        e.target.reset();
        this.setUser(res.user);
        this.loadExams();
      } else {
        throw new Error("Invalid response from server");
      }
    } catch (err) {
      errBox.innerText = err.message;
      errBox.classList.remove("hidden");
    }
  }

  async handleRegister(e) {
    e.preventDefault();
    const errBox = document.getElementById("register-error");
    errBox.classList.add("hidden");
    const fd = new FormData(e.target);
    if (fd.get("password") !== fd.get("confirm_password")) {
      errBox.innerText = "Passwords do not match.";
      errBox.classList.remove("hidden");
      return;
    }
    try {
      const res = await API.register({
        first_name: fd.get("first_name"),
        last_name: fd.get("last_name"),
        username: fd.get("username"),
        email: fd.get("email"),
        phone_number: fd.get("phone_number"),
        password: fd.get("password"),
      });
      if (res && res.user) {
        e.target.reset();
        this.setUser(res.user);
        this.loadExams();
      } else {
        throw new Error("Invalid response from server");
      }
    } catch (err) {
      errBox.innerText = err.message;
      errBox.classList.remove("hidden");
    }
  }

  logout() {
    localStorage.removeItem("access");
    localStorage.removeItem("refresh");
    if (API.logout) {
      API.logout().catch(() => {});
    }
    this.showAuth();
    this.showView("view-auth");
  }

  initTheme() {
    const btn = document.getElementById("theme-toggle");
    const apply = (dark) => {
      document.documentElement.classList.toggle("dark", dark);
      if (btn) btn.textContent = dark ? "☀️" : "🌙";
      localStorage.setItem("theme", dark ? "dark" : "light");
    };
    apply(localStorage.getItem("theme") === "dark");
    btn?.addEventListener("click", () => {
      apply(!document.documentElement.classList.contains("dark"));
    });
  }

  updateNavigationForRole(role) {
    const navStudent = document.getElementById("nav-student-btn");
    const navTeacher = document.getElementById("nav-teacher-btn");
    const navAdmin = document.getElementById("nav-admin-btn");

    if (role === "STUDENT") {
      if (navStudent) navStudent.classList.remove("hidden");
      if (navTeacher) navTeacher.classList.add("hidden");
      if (navAdmin) navAdmin.classList.add("hidden");
      this.showView("view-student");
    } else if (role === "TEACHER") {
      if (navStudent) navStudent.classList.remove("hidden");
      if (navTeacher) navTeacher.classList.remove("hidden");
      if (navAdmin) navAdmin.classList.add("hidden");
      this.showView("view-teacher");
      window.teacherController.init();
    } else {
      // ADMIN
      if (navStudent) navStudent.classList.remove("hidden");
      if (navTeacher) navTeacher.classList.remove("hidden");
      if (navAdmin) navAdmin.classList.remove("hidden");
      this.showView("view-admin");
      this.loadAdminStats();
    }
  }

  showView(viewId) {
    const views = [
      "view-auth",
      "view-student",
      "view-teacher",
      "view-admin",
      "view-exam-session",
      "view-result-audit"
    ];
    views.forEach(id => {
      const el = document.getElementById(id);
      if (el) el.classList.add("hidden");
    });

    const active = document.getElementById(viewId);
    if (active) active.classList.remove("hidden");
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  async loadExams() {
    const container = document.getElementById("exams-list-grid");
    if (!container) return;

    try {
      const exams = await API.getExams();
      if (!exams || exams.length === 0) {
        container.innerHTML = `<div class="col-span-full py-12 text-center text-slate-400">No scheduled exams available right now.</div>`;
        return;
      }

      container.innerHTML = exams.map(exam => `
        <div class="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm hover:shadow-md transition">
          <div class="flex items-center justify-between mb-3">
            <span class="px-2.5 py-1 bg-indigo-50 text-indigo-700 rounded-lg text-xs font-bold uppercase tracking-wide">${exam.course_code}</span>
            <span class="text-xs text-slate-500 font-medium">⏱ ${exam.duration_minutes} Minutes</span>
          </div>
          <h3 class="text-lg font-bold text-slate-900 mb-2">${exam.title}</h3>
          <p class="text-sm text-slate-600 mb-5 line-clamp-2">${exam.description || "Comprehensive examination covering key curriculum concepts."}</p>

          <div class="grid grid-cols-2 gap-2 text-xs text-slate-600 pb-5 border-b border-slate-100 mb-5">
            <div>Total Marks: <strong class="text-slate-800">${exam.total_marks}</strong></div>
            <div>Pass Score: <strong class="text-slate-800">${exam.passing_marks}</strong></div>
            <div>Questions: <strong class="text-slate-800">${exam.question_count}</strong></div>
            <div>Max Violations: <strong class="text-red-600 font-bold">${exam.max_violation_score} pts</strong></div>
          </div>

          <button onclick="app.openPreCheckModal(${exam.id}, '${exam.title.replace(/'/g, "\\'")}', ${exam.duration_minutes})" class="w-full py-2.5 bg-indigo-600 text-white rounded-xl text-sm font-semibold hover:bg-indigo-700 transition flex items-center justify-center gap-2 shadow-sm">
            <span>Enter AI Monitored Exam</span>
            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M14 5l7 7m0 0l-7 7m7-7H3"/></svg>
          </button>
        </div>
      `).join("");
    } catch (e) {
      console.error("Failed to load exams:", e);
    }
  }

  async openPreCheckModal(examId, title, duration) {
    this.currentExamId = examId;
    document.getElementById("precheck-exam-title").innerText = title;
    document.getElementById("precheck-exam-duration").innerText = `${duration} Minutes`;

    const modal = document.getElementById("hardware-check-modal");
    modal.classList.remove("hidden");

    // Camera test preview
    const video = document.getElementById("precheck-video");
    try {
      this.preCheckStream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
      if (video) {
        video.srcObject = this.preCheckStream;
        await video.play();
      }
      document.getElementById("precheck-cam-status").innerHTML = "✓ Camera Active & Ready";
      document.getElementById("precheck-cam-status").className = "text-xs font-semibold text-emerald-600";
    } catch (err) {
      document.getElementById("precheck-cam-status").innerHTML = "⚠ Camera Access Denied or Missing";
      document.getElementById("precheck-cam-status").className = "text-xs font-semibold text-red-500";
    }
  }

  closePreCheckModal() {
    if (this.preCheckStream) {
      this.preCheckStream.getTracks().forEach(t => t.stop());
      this.preCheckStream = null;
    }
    const modal = document.getElementById("hardware-check-modal");
    if (modal) modal.classList.add("hidden");
  }

  async launchExamSession() {
    const agreed = document.getElementById("honor-code-checkbox").checked;
    if (!agreed) {
      alert("Please confirm the examination integrity rules before starting.");
      return;
    }

    // Request Fullscreen
    try {
      if (document.documentElement.requestFullscreen) {
        await document.documentElement.requestFullscreen();
      }
    } catch (e) {
      console.warn("Fullscreen request rejected or not supported:", e);
    }

    this.closePreCheckModal();

    // Start exam attempt on backend
    try {
      const attemptData = await API.startExamAttempt(this.currentExamId, this.currentUser ? this.currentUser.id : null);
      if (attemptData.status === "EXPIRED") {
        alert("This exam attempt has expired.");
        this.renderAuditReport(await API.getAttemptAudit(attemptData.attempt.id));
        return;
      }

      if (!attemptData.attempt_id) {
        throw new Error(attemptData.detail || "Exam start nahi ho paya (sirf STUDENT account exam de sakta hai).");
      }
      if (!attemptData.questions || attemptData.questions.length === 0) {
        throw new Error("Is exam me koi question add nahi hai. Teacher panel se questions add karo.");
      }

      this.showView("view-exam-session");
      document.getElementById("active-exam-title").innerText = attemptData.exam_title;

      // Pehle Exam Engine start karo — taaki proctor/camera fail ho to bhi quiz dikhe
      window.examEngine = new ExamEngine({
        attemptData: attemptData,
        student: this.currentUser,
        onSubmitted: () => {
          this.onExamFinished(attemptData.attempt_id);
        }
      });
      window.examEngine.start();

      // Phir Proctor Engine (camera + WebSocket)
      try {
        window.proctorEngine = new ProctorEngine({
          attemptId: attemptData.attempt_id,
          studentName: (`${this.currentUser.first_name || ""} ${this.currentUser.last_name || ""}`).trim() || this.currentUser.username,
          maxScore: attemptData.max_violation_score || 10,
          videoElement: document.getElementById("proctor-webcam-video"),
          canvasOverlay: document.getElementById("proctor-canvas-overlay"),
          badgeElement: document.getElementById("proctor-status-badge"),
          onViolation: (v) => this.logViolationToFeed(v),
          onTerminate: (reason) => window.examEngine.autoSubmit(reason)
        });
        await window.proctorEngine.start();
      } catch (camErr) {
        console.error("Proctor start failed:", camErr);
        alert("Camera/proctoring start nahi hua. Browser me camera permission allow karo.");
      }

    } catch (err) {
      console.error("Failed to start exam session:", err);
      alert("Failed to initialize exam session: " + err.message);
    }
  }

  logViolationToFeed(v) {
    const feed = document.getElementById("exam-violation-feed");
    if (!feed) return;

    const div = document.createElement("div");
    div.className = "p-2 bg-red-50 border border-red-200 rounded-lg text-xs text-red-800 flex justify-between";
    div.innerHTML = `
      <span>⚠️ ${v.violation_type.replace('_', ' ')} (+${v.severity} pts)</span>
      <span class="text-slate-400 font-mono">${new Date().toLocaleTimeString()}</span>
    `;
    feed.prepend(div);
  }

  async onExamFinished(attemptId) {
    if (document.fullscreenElement && document.exitFullscreen) {
      try { await document.exitFullscreen(); } catch (e) {}
    }
    const audit = await API.getAttemptAudit(attemptId);
    this.renderAuditReport(audit);
  }

  renderAuditReport(audit) {
    this.showView("view-result-audit");

    const att = audit.attempt;
    const res = audit.result;
    const violations = audit.violations || [];
    const answers = audit.answers || [];

    document.getElementById("audit-student-name").innerText = att.student_name;
    document.getElementById("audit-exam-title").innerText = att.exam_title;
    document.getElementById("audit-attempt-id").innerText = `#${att.id}`;
    document.getElementById("audit-status").innerText = att.status;
    document.getElementById("audit-score").innerText = res ? `${res.total_score} / ${res.max_score}` : "Under Review";
    document.getElementById("audit-percentage").innerText = res ? `${res.percentage}%` : "--";
    document.getElementById("audit-grade").innerText = res ? res.grade : "--";
    document.getElementById("audit-rank").innerText = res && res.rank ? `#${res.rank}` : "Pending";
    document.getElementById("audit-violation-score").innerText = `${att.current_violation_score} / ${att.max_violation_score} pts`;

    // Render Answers Breakdown
    const ansContainer = document.getElementById("audit-answers-list");
    if (ansContainer) {
      ansContainer.innerHTML = answers.map((a, idx) => `
        <div class="p-4 border rounded-xl bg-white mb-3">
          <div class="flex items-center justify-between mb-2">
            <span class="font-bold text-slate-800">Q${idx + 1}: ${a.question_text}</span>
            <span class="text-xs px-2.5 py-1 rounded-md font-semibold ${a.marks_awarded > 0 ? 'bg-green-100 text-green-800' : (a.marks_awarded < 0 ? 'bg-red-100 text-red-800' : 'bg-slate-100 text-slate-700')}">
              ${a.marks_awarded !== null ? `${a.marks_awarded} / ${a.max_marks} pts` : `Max ${a.max_marks} pts (Pending review)`}
            </span>
          </div>
          ${a.question_type === 'SUBJECTIVE' ? `
            <div class="text-xs text-slate-600 bg-slate-50 p-3 rounded-lg border border-slate-200 mt-2">
              <strong>Submitted Answer:</strong> ${a.subjective_text || 'No text submitted.'}
              ${a.teacher_feedback ? `<div class="mt-2 text-indigo-700 font-semibold">Teacher Feedback: ${a.teacher_feedback}</div>` : ''}
            </div>
          ` : ''}
        </div>
      `).join("");
    }

    // Render Violations Table
    const vContainer = document.getElementById("audit-violations-table");
    if (vContainer) {
      if (violations.length === 0) {
        vContainer.innerHTML = `<tr><td colspan="4" class="py-6 text-center text-emerald-600 font-semibold">✓ Perfect Integrity Record: No violations detected.</td></tr>`;
      } else {
        vContainer.innerHTML = violations.map(v => `
          <tr class="border-b border-slate-100">
            <td class="py-2.5 px-3 text-xs font-mono text-slate-500">${new Date(v.timestamp).toLocaleTimeString()}</td>
            <td class="py-2.5 px-3 text-xs font-bold text-red-600">${v.type_display || v.violation_type}</td>
            <td class="py-2.5 px-3 text-xs font-bold text-slate-700">+${v.severity_weight} pts</td>
            <td class="py-2.5 px-3 text-xs text-slate-600">${v.details || 'Detected by proctoring engine'}</td>
          </tr>
        `).join("");
      }
    }
  }

  async loadAdminStats() {
    try {
      const users = await API.getUsers();
      const exams = await API.getExams();
      const attempts = await API.getTeacherAttempts();

      document.getElementById("admin-total-users").innerText = users.length;
      document.getElementById("admin-total-exams").innerText = exams.length;
      document.getElementById("admin-total-attempts").innerText = attempts.length;

      const userTable = document.getElementById("admin-users-table");
      if (userTable) {
        userTable.innerHTML = users.map(u => `
          <tr class="border-b border-slate-100">
            <td class="py-2.5 px-4 font-semibold text-slate-800">${u.username}</td>
            <td class="py-2.5 px-4 text-slate-600">${u.email || '--'}</td>
            <td class="py-2.5 px-4"><span class="px-2 py-0.5 rounded text-xs font-bold uppercase ${u.role === 'ADMIN' ? 'bg-purple-100 text-purple-800' : (u.role === 'TEACHER' ? 'bg-indigo-100 text-indigo-800' : 'bg-slate-100 text-slate-700')}">${u.role}</span></td>
            <td class="py-2.5 px-4 text-xs text-slate-400">${new Date(u.created_at).toLocaleDateString()}</td>
          </tr>
        `).join("");
      }
    } catch (e) {
      console.warn("Could not load admin stats:", e);
    }
  }



  bindEvents() {
    // Login / Register / Logout
    document.getElementById("login-form")?.addEventListener("submit", (e) => this.handleLogin(e));
    document.getElementById("register-form")?.addEventListener("submit", (e) => this.handleRegister(e));
    document.getElementById("tab-login")?.addEventListener("click", () => this.showAuthTab("login"));
    document.getElementById("tab-register")?.addEventListener("click", () => this.showAuthTab("register"));
    document.getElementById("logout-btn")?.addEventListener("click", () => this.logout());

    // Navigation buttons
    document.getElementById("nav-student-btn")?.addEventListener("click", () => {
      this.showView("view-student");
      this.loadExams();
    });
    document.getElementById("nav-teacher-btn")?.addEventListener("click", () => {
      this.showView("view-teacher");
      window.teacherController.init();
    });
    document.getElementById("nav-admin-btn")?.addEventListener("click", () => {
      this.showView("view-admin");
      this.loadAdminStats();
    });

    // Teacher Create Exam Form Submit
    document.getElementById("create-exam-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const payload = {
        course: parseInt(fd.get("course")),
        title: fd.get("title"),
        description: fd.get("description"),
        duration_minutes: parseInt(fd.get("duration_minutes")),
        total_marks: parseFloat(fd.get("total_marks")),
        passing_marks: parseFloat(fd.get("passing_marks")),
        negative_marking_rate: parseFloat(fd.get("negative_marking_rate") || 0.25),
        max_violation_score: parseInt(fd.get("max_violation_score") || 10),
        shuffle_questions: fd.get("shuffle_questions") === "on",
      };

      try {
        await API.createExam(payload);
        alert("Exam created successfully!");
        e.target.reset();
        window.teacherController.loadAttempts();
        this.loadExams();
      } catch (err) {
        alert("Failed to create exam: " + err.message);
      }
    });

    // Teacher Add Question Form Submit
    document.getElementById("create-question-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const qType = fd.get("question_type");
      const courseId = parseInt(fd.get("course"));

      const payload = {
        course: courseId,
        question_text: fd.get("question_text"),
        question_type: qType,
        marks: parseFloat(fd.get("marks") || 2.0),
        negative_marks: parseFloat(fd.get("negative_marks") || 0.5),
        difficulty: fd.get("difficulty") || "MEDIUM",
        options: []
      };

      if (qType === "MCQ") {
        const correctOpt = parseInt(fd.get("correct_option"));
        for (let i = 1; i <= 4; i++) {
          const optText = fd.get(`option_${i}`);
          if (optText) {
            payload.options.push({
              option_text: optText,
              is_correct: i === correctOpt
            });
          }
        }
      }

      try {
        await API.createQuestion(payload);
        alert("Question added to question bank!");
        e.target.reset();
      } catch (err) {
        alert("Failed to add question: " + err.message);
      }
    });
  }
}

// Global functions
window.renderAuditReport = (data) => window.app.renderAuditReport(data);

window.showFullscreenWarningModal = () => {
  const modal = document.getElementById("fullscreen-warning-modal");
  if (modal) modal.classList.remove("hidden");
};

window.resumeFullscreen = async () => {
  try {
    if (document.documentElement.requestFullscreen) {
      await document.documentElement.requestFullscreen();
    }
  } catch (e) {
    console.warn("Fullscreen resume failed:", e);
  }
  const modal = document.getElementById("fullscreen-warning-modal");
  if (modal) modal.classList.add("hidden");
};

window.addEventListener("DOMContentLoaded", () => {
  window.app = new App();
  window.app.init();
});
