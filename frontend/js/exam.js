/**
 * ExamEngine: Handles questions navigation, auto-save, timer sync, and submission
 */
class ExamEngine {
  constructor(options = {}) {
    this.attemptData = options.attemptData;
    this.student = options.student;
    this.questions = this.attemptData.questions || [];
    this.currentIndex = 0;
    this.timerInterval = null;
    this.timeRemaining = this.attemptData.time_remaining_seconds || (this.attemptData.duration_minutes * 60);
    this.autoSaveTimeout = null;

    // Track student responses locally for instant UI responsiveness
    this.answersState = {};
    this.questions.forEach((q) => {
      this.answersState[q.id] = {
        selected_option_id: q.saved_option_id || null,
        subjective_text: q.saved_subjective_text || "",
        is_marked_for_review: q.is_marked_for_review || false,
      };
    });

    this.onSubmitted = options.onSubmitted || (() => {});
  }

  start() {
    this.renderQuestion();
    this.renderPalette();
    this.startTimer();
  }

  startTimer() {
    const timerDisplay = document.getElementById("exam-timer-display");
    if (!timerDisplay) return;

    this.updateTimerDisplay(timerDisplay);

    this.timerInterval = setInterval(() => {
      this.timeRemaining--;

      this.updateTimerDisplay(timerDisplay);

      if (this.timeRemaining <= 0) {
        clearInterval(this.timerInterval);
        this.autoSubmit("Time Expired");
      }
    }, 1000);
  }

  updateTimerDisplay(el) {
    const minutes = Math.floor(Math.max(0, this.timeRemaining) / 60);
    const seconds = Math.max(0, this.timeRemaining) % 60;
    const formatted = `${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")}`;
    el.innerText = formatted;

    if (this.timeRemaining < 120) {
      el.classList.add("timer-urgent");
    } else {
      el.classList.remove("timer-urgent");
    }
  }

  renderQuestion() {
    const container = document.getElementById("question-workspace");
    if (!container || this.questions.length === 0) return;

    const q = this.questions[this.currentIndex];
    const currentAnswer = this.answersState[q.id] || {};

    const isMCQ = q.question_type === "MCQ";
    const difficultyColors = {
      EASY: "bg-green-100 text-green-800",
      MEDIUM: "bg-blue-100 text-blue-800",
      HARD: "bg-purple-100 text-purple-800",
    };

    let answerHtml = "";

    if (isMCQ) {
      answerHtml = `
        <div class="space-y-3 mt-4">
          ${q.options.map((opt) => `
            <label class="flex items-center p-3.5 border rounded-xl cursor-pointer transition hover:bg-indigo-50/50 ${
              currentAnswer.selected_option_id === opt.id ? 'border-indigo-600 bg-indigo-50/80 ring-2 ring-indigo-200' : 'border-slate-200 bg-white'
            }">
              <input type="radio" name="option_choice" value="${opt.id}" class="w-4 h-4 text-indigo-600 focus:ring-indigo-500" ${
                currentAnswer.selected_option_id === opt.id ? "checked" : ""
              } onchange="examEngine.selectOption(${q.id}, ${opt.id})">
              <span class="ml-3 text-slate-800 font-medium">${opt.option_text}</span>
            </label>
          `).join("")}
        </div>
      `;
    } else {
      answerHtml = `
        <div class="mt-4">
          <label class="block text-sm font-medium text-slate-700 mb-2">Your Detailed Answer:</label>
          <textarea id="subjective-input" rows="8" class="w-full p-4 border border-slate-300 rounded-xl focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 text-slate-800" placeholder="Type your response here..." oninput="examEngine.onSubjectiveInput(${q.id})">${currentAnswer.subjective_text || ""}</textarea>
          <div class="text-right text-xs text-slate-500 mt-1">Changes are automatically saved</div>
        </div>
      `;
    }

    container.innerHTML = `
      <div class="bg-white rounded-2xl shadow-sm border border-slate-200 p-6 sm:p-8">
        <!-- Question Header -->
        <div class="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-slate-100">
          <div class="flex items-center gap-2">
            <span class="px-3 py-1 bg-indigo-100 text-indigo-700 rounded-lg text-sm font-bold">Question ${this.currentIndex + 1} of ${this.questions.length}</span>
            <span class="px-2.5 py-0.5 rounded-md text-xs font-semibold ${difficultyColors[q.difficulty] || 'bg-slate-100'}">${q.difficulty}</span>
          </div>
          <div class="flex items-center gap-3 text-xs font-medium text-slate-600">
            <span class="text-green-600 font-bold">+${q.marks} Marks</span>
            ${q.negative_marks ? `<span class="text-red-500 font-bold">-${q.negative_marks} Neg</span>` : ''}
          </div>
        </div>

        <!-- Question Body -->
        <div class="mt-6">
          <p class="text-lg font-medium text-slate-900 leading-relaxed">${q.question_text}</p>
          ${answerHtml}
        </div>

        <!-- Action Bar -->
        <div class="flex flex-wrap items-center justify-between gap-3 mt-8 pt-6 border-t border-slate-100">
          <div class="flex items-center gap-2">
            <button onclick="examEngine.toggleMarkForReview(${q.id})" class="px-4 py-2 border rounded-xl text-sm font-medium transition ${
              currentAnswer.is_marked_for_review ? 'border-amber-500 bg-amber-50 text-amber-700' : 'border-slate-300 text-slate-700 hover:bg-slate-50'
            }">
              ${currentAnswer.is_marked_for_review ? '★ Marked for Review' : '☆ Mark for Review'}
            </button>
            ${isMCQ && currentAnswer.selected_option_id ? `
              <button onclick="examEngine.clearAnswer(${q.id})" class="px-3 py-2 text-sm text-slate-500 hover:text-red-600 transition">Clear</button>
            ` : ''}
          </div>

          <div class="flex items-center gap-3">
            <button onclick="examEngine.prevQuestion()" class="px-4 py-2 border border-slate-300 rounded-xl text-sm font-medium text-slate-700 hover:bg-slate-50 transition" ${
              this.currentIndex === 0 ? "disabled opacity-40 cursor-not-allowed" : ""
            }>Previous</button>

            ${this.currentIndex < this.questions.length - 1 ? `
              <button onclick="examEngine.nextQuestion()" class="px-5 py-2 bg-indigo-600 text-white rounded-xl text-sm font-semibold hover:bg-indigo-700 transition shadow-sm">Save & Next</button>
            ` : `
              <button onclick="examEngine.confirmSubmit()" class="px-5 py-2 bg-emerald-600 text-white rounded-xl text-sm font-semibold hover:bg-emerald-700 transition shadow-sm">Submit Exam</button>
            `}
          </div>
        </div>

        <!-- Auto-save notification -->
        <div id="save-status-indicator" class="mt-3 text-right text-xs text-slate-400">
          ✓ All responses synchronized
        </div>
      </div>
    `;
  }

  renderPalette() {
    const palette = document.getElementById("question-palette-grid");
    if (!palette) return;

    palette.innerHTML = this.questions.map((q, idx) => {
      const ans = this.answersState[q.id];
      let statusClass = "unanswered";

      if (ans.is_marked_for_review) {
        statusClass = "review";
      } else if (ans.selected_option_id !== null || (ans.subjective_text && ans.subjective_text.trim().length > 0)) {
        statusClass = "answered";
      }

      const activeClass = idx === this.currentIndex ? "active" : "";

      return `
        <button class="palette-btn ${statusClass} ${activeClass}" onclick="examEngine.jumpToQuestion(${idx})">
          ${idx + 1}
        </button>
      `;
    }).join("");
  }

  jumpToQuestion(idx) {
    if (idx >= 0 && idx < this.questions.length) {
      this.currentIndex = idx;
      this.renderQuestion();
      this.renderPalette();
    }
  }

  nextQuestion() {
    if (this.currentIndex < this.questions.length - 1) {
      this.jumpToQuestion(this.currentIndex + 1);
    }
  }

  prevQuestion() {
    if (this.currentIndex > 0) {
      this.jumpToQuestion(this.currentIndex - 1);
    }
  }

  selectOption(questionId, optionId) {
    this.answersState[questionId].selected_option_id = optionId;
    this.renderQuestion();
    this.renderPalette();
    this.triggerAutoSave(questionId);
  }

  clearAnswer(questionId) {
    this.answersState[questionId].selected_option_id = null;
    this.renderQuestion();
    this.renderPalette();
    this.triggerAutoSave(questionId);
  }

  onSubjectiveInput(questionId) {
    const input = document.getElementById("subjective-input");
    if (input) {
      this.answersState[questionId].subjective_text = input.value;
      this.renderPalette();
      if (this.autoSaveTimeout) clearTimeout(this.autoSaveTimeout);
      this.autoSaveTimeout = setTimeout(() => {
        this.triggerAutoSave(questionId);
      }, 1000);
    }
  }

  toggleMarkForReview(questionId) {
    this.answersState[questionId].is_marked_for_review = !this.answersState[questionId].is_marked_for_review;
    this.renderQuestion();
    this.renderPalette();
    this.triggerAutoSave(questionId);
  }

  async triggerAutoSave(questionId) {
    const indicator = document.getElementById("save-status-indicator");
    if (indicator) indicator.innerText = "⏳ Saving...";

    const payload = {
      question_id: questionId,
      selected_option_id: this.answersState[questionId].selected_option_id,
      subjective_text: this.answersState[questionId].subjective_text,
      is_marked_for_review: this.answersState[questionId].is_marked_for_review
    };

    try {
      await API.saveAnswer(this.attemptData.attempt_id, payload);
      if (indicator) indicator.innerText = "✓ Auto-saved just now";
    } catch (e) {
      console.warn("Auto-save sync failed:", e);
      if (indicator) indicator.innerText = "⚠ Save failed (reconnecting)";
    }
  }

  confirmSubmit() {
    const answeredCount = Object.values(this.answersState).filter(
      a => a.selected_option_id !== null || (a.subjective_text && a.subjective_text.trim().length > 0)
    ).length;

    const modal = document.getElementById("submit-confirm-modal");
    if (modal) {
      document.getElementById("submit-answered-count").innerText = `${answeredCount} of ${this.questions.length} questions`;
      modal.classList.remove("hidden");
    } else {
      if (confirm(`Submit examination? You answered ${answeredCount} of ${this.questions.length} questions.`)) {
        this.finalizeSubmission();
      }
    }
  }

  async finalizeSubmission() {
    if (this.timerInterval) clearInterval(this.timerInterval);
    if (window.proctorEngine) window.proctorEngine.stop();

    try {
      const res = await API.submitExam(this.attemptData.attempt_id);
      this.onSubmitted(res);
    } catch (e) {
      console.error("Submission error:", e);
      alert("Submission encountered an issue. Loading audit view.");
      this.onSubmitted({ attempt: { id: this.attemptData.attempt_id } });
    }
  }

  async autoSubmit(reason) {
    if (this.timerInterval) clearInterval(this.timerInterval);
    if (window.proctorEngine) window.proctorEngine.stop();

    alert(`⚠️ Exam Auto-Submitted: ${reason}`);
    try {
      const res = await API.submitExam(this.attemptData.attempt_id);
      this.onSubmitted(res);
    } catch (e) {
      this.onSubmitted({ attempt: { id: this.attemptData.attempt_id } });
    }
  }
}
