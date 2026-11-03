/**
 * API client for Django backend and FastAPI proctoring service
 */
const API_BASE = `${location.origin}/api`;
const PROCTOR_WS_BASE = window.PROCTOR_WS || `${location.protocol === "https:" ? "wss" : "ws"}://${location.hostname}:8001`;

function authHeaders(extra = {}) {
  const t = localStorage.getItem("access");
  return { ...(t ? { Authorization: `Bearer ${t}` } : {}), ...extra };
}

async function apiFetch(url, options = {}) {
  options.headers = authHeaders(options.headers || {});
  return fetch(url, options);
}

function saveTokens(data) {
  if (data && data.tokens) {
    localStorage.setItem("access", data.tokens.access);
    localStorage.setItem("refresh", data.tokens.refresh);
  }
}

const API = {
  // Auth API
  async login(username, password) {
    const res = await apiFetch(`${API_BASE}/auth/login/`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password })
    });
    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.non_field_errors?.[0] || "Invalid credentials");
    }
    const data = await res.json();
    saveTokens(data);
    return data;
  },

  async register(data) {
    const res = await apiFetch(`${API_BASE}/auth/register/`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data)
    });
    if (!res.ok) {
      const err = await res.json();
      throw new Error(Object.values(err)[0]?.[0] || "Registration failed");
    }
    const out = await res.json();
    saveTokens(out);
    return out;
  },

  async getMe() {
    try {
      const res = await apiFetch(`${API_BASE}/auth/me/`);
      if (res.ok) return res.json();
    } catch (e) {
      console.warn("Could not check current user:", e);
    }
    return { authenticated: false, user: null };
  },

  async getUsers(role = "") {
    const url = role ? `${API_BASE}/auth/users/?role=${role}` : `${API_BASE}/auth/users/`;
    const res = await apiFetch(url);
    return res.json();
  },

  // Courses & Exams API
  async getCourses() {
    const res = await apiFetch(`${API_BASE}/exams/courses/`);
    return res.json();
  },

  async createCourse(data) {
    const res = await apiFetch(`${API_BASE}/exams/courses/`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data)
    });
    return res.json();
  },

  async getExams() {
    const res = await apiFetch(`${API_BASE}/exams/`);
    return res.json();
  },

  async getExam(id) {
    const res = await apiFetch(`${API_BASE}/exams/${id}/`);
    return res.json();
  },

  async createExam(data) {
    const res = await apiFetch(`${API_BASE}/exams/`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data)
    });
    return res.json();
  },

  async createQuestion(data) {
    const res = await apiFetch(`${API_BASE}/exams/questions/`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data)
    });
    return res.json();
  },

  // Exam Attempt API
  async startExamAttempt(examId, studentId) {
    const res = await apiFetch(`${API_BASE}/exams/${examId}/start/`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ student_id: studentId })
    });
    return res.json();
  },

  async saveAnswer(attemptId, payload) {
    const res = await apiFetch(`${API_BASE}/exams/attempts/${attemptId}/save-answer/`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    return res.json();
  },

  async submitExam(attemptId) {
    const res = await apiFetch(`${API_BASE}/exams/attempts/${attemptId}/submit/`, {
      method: "POST"
    });
    return res.json();
  },

  async logViolation(attemptId, data) {
    const res = await apiFetch(`${API_BASE}/exams/attempts/${attemptId}/log-violation/`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data)
    });
    return res.json();
  },

  async getAttemptAudit(attemptId) {
    const res = await apiFetch(`${API_BASE}/exams/attempts/${attemptId}/audit-report/`);
    return res.json();
  },
    async downloadAttemptReport(attemptId) {
    const res = await apiFetch(`${API_BASE}/exams/attempts/${attemptId}/report/pdf/`);
    if (!res.ok) {
      alert("Report download failed");
      return;
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `report_attempt_${attemptId}.pdf`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  },

  // Teacher Invigilation & Grading API
  async getTeacherAttempts(examId = "") {
    const url = examId ? `${API_BASE}/exams/teacher/attempts/?exam=${examId}` : `${API_BASE}/exams/teacher/attempts/`;
    const res = await apiFetch(url);
    return res.json();
  },

  async gradeSubjectiveAnswer(answerId, marks, feedback) {
    const res = await apiFetch(`${API_BASE}/exams/teacher/answers/${answerId}/grade/`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ marks_awarded: marks, teacher_feedback: feedback })
    });
    return res.json();
  }
};