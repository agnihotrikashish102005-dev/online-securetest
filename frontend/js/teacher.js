/**
 * Teacher & Invigilator Dashboard Controller
 */
class TeacherController {
  constructor() {
    this.socket = null;
    this.activeSessions = new Map();
  }

  init() {
    this.connectLiveWebSocket();
    this.loadAttempts();
    this.loadCoursesForSelect();
  }

  connectLiveWebSocket() {
    try {
      const wsUrl = `${PROCTOR_WS_BASE}/ws/teacher/live`;
      this.socket = new WebSocket(wsUrl);

      this.socket.onopen = () => {
        console.log("[Teacher] Connected to live invigilation stream.");
        this.updateLiveFeedItem("System", "Invigilator connected to real-time proctoring stream.", "info");
      };

      this.socket.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          this.handleLiveMessage(data);
        } catch (e) {
          console.error("[Teacher] WS parse error:", e);
        }
      };

      this.socket.onclose = () => {
        console.warn("[Teacher] WS closed. Retrying in 5 seconds...");
        setTimeout(() => this.connectLiveWebSocket(), 5000);
      };
    } catch (e) {
      console.error("[Teacher] Failed to connect WebSocket:", e);
    }
  }

  handleLiveMessage(data) {
    const event = data.event;

    if (event === "ACTIVE_SESSIONS_SYNC") {
      (data.sessions || []).forEach(s => this.activeSessions.set(s.attempt_id, s));
      this.renderActiveCards();
    } else if (event === "STUDENT_CONNECTED") {
      this.activeSessions.set(data.attempt_id, {
        attempt_id: data.attempt_id,
        student_name: data.student_name,
        score: 0,
        max_score: 10,
        status: "NORMAL"
      });
      this.renderActiveCards();
      this.updateLiveFeedItem(data.student_name, data.message, "info");
    } else if (event === "STUDENT_DISCONNECTED") {
      this.activeSessions.delete(data.attempt_id);
      this.renderActiveCards();
      this.updateLiveFeedItem(data.student_name, data.message, "default");
    } else if (event === "VIOLATION_ALERT") {
      const s = this.activeSessions.get(data.attempt_id) || { student_name: data.student_name, max_score: data.max_score };
      s.score = data.current_score;
      s.status = data.violation_type;
      this.activeSessions.set(data.attempt_id, s);
      this.renderActiveCards();

      this.updateLiveFeedItem(
        data.student_name,
        `🚨 ${data.violation_type} (+${data.severity} pts) — Total: ${data.current_score}/${data.max_score}. ${data.details}`,
        "danger"
      );
    } else if (event === "AUTO_SUBMIT_TRIGGERED") {
      this.updateLiveFeedItem(
        data.student_name,
        `⛔ AUTO-SUBMITTED: ${data.reason}`,
        "danger"
      );
      this.loadAttempts();
    }
  }

  renderActiveCards() {
    const container = document.getElementById("active-examinees-grid");
    if (!container) return;

    if (this.activeSessions.size === 0) {
      container.innerHTML = `
        <div class="col-span-full py-8 text-center text-slate-400 bg-white rounded-xl border border-dashed border-slate-300">
          No students currently active in exam session.
        </div>
      `;
      return;
    }

    let cardsHtml = "";
    this.activeSessions.forEach((s) => {
      const scorePct = Math.min(100, Math.round((s.score / s.max_score) * 100));
      const isCritical = s.score >= s.max_score * 0.7;

      cardsHtml += `
        <div class="bg-white rounded-xl border ${isCritical ? 'border-red-400 ring-2 ring-red-200' : 'border-slate-200'} p-4 shadow-sm">
          <div class="flex items-center justify-between mb-2">
            <span class="font-bold text-slate-800">${s.student_name}</span>
            <span class="text-xs px-2 py-0.5 rounded-full ${s.status === 'NORMAL' ? 'bg-green-100 text-green-700' : 'bg-red-100 text-red-700'} font-semibold">
              ${s.status}
            </span>
          </div>
          <div class="text-xs text-slate-500 mb-2">Attempt #${s.attempt_id}</div>

          <div class="w-full bg-slate-100 rounded-full h-2 mb-2">
            <div class="h-2 rounded-full ${isCritical ? 'bg-red-500' : 'bg-amber-500'}" style="width: ${scorePct}%"></div>
          </div>
          <div class="flex justify-between items-center text-xs">
            <span class="text-slate-500">Violation Score</span>
            <span class="font-bold ${isCritical ? 'text-red-600' : 'text-slate-700'}">${s.score} / ${s.max_score} pts</span>
          </div>
        </div>
      `;
    });

    container.innerHTML = cardsHtml;
  }

  updateLiveFeedItem(user, text, type = "info") {
    const feed = document.getElementById("teacher-live-feed");
    if (!feed) return;

    const time = new Date().toLocaleTimeString();
    const item = document.createElement("div");
    item.className = `p-3 rounded-xl text-xs font-medium border flex items-start justify-between gap-2 ${
      type === 'danger' ? 'bg-red-50 border-red-200 text-red-800' : 'bg-slate-50 border-slate-200 text-slate-700'
    }`;

    item.innerHTML = `
      <div>
        <span class="font-bold text-indigo-700">[${user}]</span> ${text}
      </div>
      <span class="text-slate-400 whitespace-nowrap text-[10px]">${time}</span>
    `;

    feed.prepend(item);
    // Limit to latest 30 items
    while (feed.children.length > 30) {
      feed.removeChild(feed.lastChild);
    }
  }

  async loadAttempts() {
    const container = document.getElementById("teacher-attempts-table-body");
    if (!container) return;

    try {
      const attempts = await API.getTeacherAttempts();
      if (!attempts || attempts.length === 0) {
        container.innerHTML = `<tr><td colspan="7" class="py-6 text-center text-slate-400">No student exam attempts found.</td></tr>`;
        return;
      }

      container.innerHTML = attempts.map(att => {
        const res = att.result;
        const statusColors = {
          IN_PROGRESS: "bg-blue-100 text-blue-800",
          SUBMITTED: "bg-purple-100 text-purple-800",
          AUTO_SUBMITTED: "bg-red-100 text-red-800",
          EVALUATED: "bg-green-100 text-green-800",
        };

        return `
          <tr class="border-b border-slate-100 hover:bg-slate-50/50">
            <td class="py-3 px-4 font-semibold text-slate-800">#${att.id}</td>
            <td class="py-3 px-4">${att.student_name}</td>
            <td class="py-3 px-4">${att.exam_title}</td>
            <td class="py-3 px-4">
              <span class="px-2.5 py-0.5 rounded-full text-xs font-semibold ${statusColors[att.status] || 'bg-slate-100'}">
                ${att.status}
              </span>
            </td>
            <td class="py-3 px-4">
              <span class="font-bold ${att.current_violation_score > 0 ? 'text-red-600' : 'text-slate-600'}">
                ${att.current_violation_score} pts
              </span>
              (${att.violations?.length || 0} events)
            </td>
            <td class="py-3 px-4 font-bold text-indigo-600">
              ${res ? `${res.total_score} / ${res.max_score} (${res.grade})` : 'Pending'}
            </td>
            <td class="py-3 px-4 text-right space-x-2">
              <button onclick="teacherController.openAuditReport(${att.id})" class="px-3 py-1 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-lg text-xs font-semibold transition">
                Audit Report
              </button>
              <button onclick="teacherController.openGradeModal(${att.id})" class="px-3 py-1 bg-indigo-50 hover:bg-indigo-100 text-indigo-700 rounded-lg text-xs font-semibold transition">
                Review & Grade
              </button>
            </td>
          </tr>
        `;
      }).join("");
    } catch (e) {
      console.error("Failed to load attempts:", e);
    }
  }

  async loadCoursesForSelect() {
    const courseSelects = document.querySelectorAll(".course-select-input");
    try {
      const courses = await API.getCourses();
      courseSelects.forEach(sel => {
        sel.innerHTML = courses.map(c => `<option value="${c.id}">${c.code} - ${c.title}</option>`).join("");
      });
    } catch (e) {
      console.warn("Could not load courses for select:", e);
    }
  }

  async openGradeModal(attemptId) {
    try {
      const audit = await API.getAttemptAudit(attemptId);
      const subjectiveAnswers = (audit.answers || []).filter(a => a.question_type === 'SUBJECTIVE');

      const modalContent = document.getElementById("grading-modal-content");
      if (!modalContent) return;

      if (subjectiveAnswers.length === 0) {
        modalContent.innerHTML = `
          <div class="p-6 text-center text-slate-500">
            No subjective questions in this attempt. All MCQs were auto-graded automatically.
          </div>
        `;
      } else {
        modalContent.innerHTML = subjectiveAnswers.map(ans => `
          <div class="p-5 border border-slate-200 rounded-xl mb-4 bg-slate-50">
            <div class="text-sm font-bold text-slate-900 mb-2">Q: ${ans.question_text} (Max: ${ans.max_marks} marks)</div>
            <div class="bg-white p-4 rounded-lg border border-slate-200 text-slate-800 text-sm mb-4 whitespace-pre-wrap">
              ${ans.subjective_text ? ans.subjective_text : '<span class="text-slate-400 italic">No answer provided by candidate.</span>'}
            </div>

            <div class="grid grid-cols-1 md:grid-cols-2 gap-3">
              <div>
                <label class="block text-xs font-semibold text-slate-600 mb-1">Marks Awarded (Max ${ans.max_marks}):</label>
                <input type="number" step="0.5" max="${ans.max_marks}" min="0" id="grade-marks-${ans.id}" value="${ans.marks_awarded !== null ? ans.marks_awarded : ''}" class="w-full p-2 border border-slate-300 rounded-lg text-sm" placeholder="e.g. 5.0">
              </div>
              <div>
                <label class="block text-xs font-semibold text-slate-600 mb-1">Teacher Feedback:</label>
                <input type="text" id="grade-feedback-${ans.id}" value="${ans.teacher_feedback || ''}" class="w-full p-2 border border-slate-300 rounded-lg text-sm" placeholder="Feedback or comments...">
              </div>
            </div>

            <div class="mt-3 text-right">
              <button onclick="teacherController.submitSubjectiveGrade(${ans.id}, ${ans.max_marks})" class="px-4 py-1.5 bg-indigo-600 text-white rounded-lg text-xs font-semibold hover:bg-indigo-700 transition">Save Mark</button>
            </div>
          </div>
        `).join("");
      }

      document.getElementById("teacher-grading-modal").classList.remove("hidden");
    } catch (e) {
      alert("Error loading attempt for grading: " + e.message);
    }
  }

  async submitSubjectiveGrade(answerId, maxMarks) {
    const marksInput = document.getElementById(`grade-marks-${answerId}`);
    const feedbackInput = document.getElementById(`grade-feedback-${answerId}`);

    const marks = parseFloat(marksInput.value || 0);
    const feedback = feedbackInput.value || "";

    if (marks > maxMarks) {
      alert(`Marks cannot exceed ${maxMarks}!`);
      return;
    }

    try {
      await API.gradeSubjectiveAnswer(answerId, marks, feedback);
      alert("Grade saved and exam result recalculated!");
      this.loadAttempts();
    } catch (e) {
      alert("Failed to save grade: " + e.message);
    }
  }

  async openAuditReport(attemptId) {
    try {
      const data = await API.getAttemptAudit(attemptId);
      window.renderAuditReport(data);
    } catch (e) {
      alert("Failed to load audit report: " + e.message);
    }
  }
}

window.teacherController = new TeacherController();
