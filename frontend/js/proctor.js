/**
 * ProctorEngine: Manages Webcam, OpenCV WebSocket Stream, and Browser Security Interceptors
 */
class ProctorEngine {
  constructor(options = {}) {
    this.attemptId = options.attemptId;
    this.studentName = options.studentName || "Student";
    this.maxScore = options.maxScore || 10;
    this.videoElement = options.videoElement;
    this.canvasOverlay = options.canvasOverlay;
    this.badgeElement = options.badgeElement;
    this.onViolation = options.onViolation || (() => {});
    this.onTerminate = options.onTerminate || (() => {});

    this.stream = null;
    this.socket = null;
    this.frameInterval = null;
    this.captureCanvas = document.createElement("canvas");
    this.isActive = false;
    this.currentScore = 0;
  }

  async start() {
    try {
      // 1. Initialize Webcam
      this.stream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 640 }, height: { ideal: 480 }, facingMode: "user" },
        audio: false
      });
      if (this.videoElement) {
        this.videoElement.srcObject = this.stream;
        await this.videoElement.play();
      }

      // 2. Initialize WebSocket to FastAPI
      const wsUrl = `${PROCTOR_WS_BASE}/ws/proctor/${this.attemptId}`;
      this.socket = new WebSocket(wsUrl);

      this.socket.onopen = () => {
        console.log("[Proctor] Connected to AI Proctoring WebSocket");
        // Send initial handshake
        this.socket.send(JSON.stringify({
          type: "INIT",
          student_name: this.studentName,
          max_violation_score: this.maxScore
        }));
      };

      this.socket.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          this.handleServerMessage(data);
        } catch (e) {
          console.error("[Proctor] Error parsing message:", e);
        }
      };

      this.socket.onerror = (err) => {
        console.warn("[Proctor] WebSocket error (check if FastAPI is running):", err);
      };

      this.socket.onclose = () => {
        console.log("[Proctor] WebSocket connection closed.");
      };

      // 3. Start Periodic Frame Capture (every 3 seconds)
      this.startFrameCapture(3000);

      // 4. Attach Browser Security Interceptors
      this.attachSecurityInterceptors();

      this.isActive = true;
    } catch (err) {
      console.error("[Proctor] Failed to initialize camera or stream:", err);
      throw err;
    }
  }

  startFrameCapture(intervalMs = 3000) {
    this.frameInterval = setInterval(() => {
      if (!this.isActive || !this.videoElement || this.videoElement.readyState < 2) return;

      const video = this.videoElement;
      this.captureCanvas.width = video.videoWidth || 640;
      this.captureCanvas.height = video.videoHeight || 480;
      const ctx = this.captureCanvas.getContext("2d");
      ctx.drawImage(video, 0, 0, this.captureCanvas.width, this.captureCanvas.height);

      const base64Image = this.captureCanvas.toDataURL("image/jpeg", 0.6);

      if (this.socket && this.socket.readyState === WebSocket.OPEN) {
        this.socket.send(JSON.stringify({
          type: "FRAME",
          image: base64Image
        }));
      }
    }, intervalMs);
  }

  handleServerMessage(data) {
    if (data.type === "FRAME_RESULT") {
      this.updateFaceOverlay(data.faces || []);
      this.currentScore = data.current_score || this.currentScore;

      if (!data.is_normal && data.violation) {
        this.updateBadge("danger", data.violation.message);
        this.onViolation(data.violation);
      } else if (data.face_count === 1) {
        this.updateBadge("normal", "✓ 1 Face Detected • Focused");
      } else if (data.face_count === 0) {
        this.updateBadge("warning", "⚠ Face not detected");
      }

      if (data.violation && data.violation.is_terminated) {
        this.onTerminate(data.violation.message);
      }
    } else if (data.type === "EVENT_ALERT") {
      if (data.violation) {
        this.currentScore = data.current_score || this.currentScore;
        this.updateBadge("danger", `Alert: ${data.violation.violation_type}`);
        this.onViolation(data.violation);
      }
    } else if (data.type === "TERMINATE_EXAM") {
      this.updateBadge("danger", "Exam Terminated: High Violations");
      this.onTerminate(data.reason || "Maximum violation score reached.");
    }
  }

  updateFaceOverlay(faces) {
    if (!this.canvasOverlay || !this.videoElement) return;
    const canvas = this.canvasOverlay;
    const video = this.videoElement;
    canvas.width = video.clientWidth;
    canvas.height = video.clientHeight;

    const ctx = canvas.getContext("2d");
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    if (faces.length === 0) return;

    const scaleX = canvas.width / (video.videoWidth || 640);
    const scaleY = canvas.height / (video.videoHeight || 480);

    ctx.lineWidth = 2;
    faces.forEach((f) => {
      ctx.strokeStyle = faces.length === 1 ? "#10b981" : "#ef4444";
      ctx.strokeRect(f.x * scaleX, f.y * scaleY, f.w * scaleX, f.h * scaleY);
    });
  }

  updateBadge(status, text) {
    if (!this.badgeElement) return;
    this.badgeElement.className = `webcam-badge ${status}`;
    this.badgeElement.innerHTML = `
      <span>${text}</span>
      <span class="opacity-80 text-xs">Score: ${this.currentScore}/${this.maxScore}</span>
    `;
  }

  attachSecurityInterceptors() {
    // 1. Tab switch detection via visibilitychange
    this.visibilityHandler = () => {
      if (document.hidden && this.isActive) {
        this.sendEventViolation("TAB_SWITCH", "Examinee switched browser tabs or minimized window.");
      }
    };
    document.addEventListener("visibilitychange", this.visibilityHandler);

    // 2. Window focus loss
    this.blurHandler = () => {
      if (this.isActive) {
        this.sendEventViolation("WINDOW_BLUR", "Browser window focus lost (clicked away).");
      }
    };
    window.addEventListener("blur", this.blurHandler);

    // 3. Fullscreen exit detection
    this.fullscreenHandler = () => {
      if (!document.fullscreenElement && this.isActive) {
        this.sendEventViolation("FULLSCREEN_EXIT", "Examinee exited mandatory fullscreen mode.");
        if (typeof window.showFullscreenWarningModal === "function") {
          window.showFullscreenWarningModal();
        }
      }
    };
    document.addEventListener("fullscreenchange", this.fullscreenHandler);

    // 4. Prevent Context Menu (Right Click)
    this.contextMenuHandler = (e) => {
      if (this.isActive) {
        e.preventDefault();
        this.sendEventViolation("COPY_PASTE", "Right click / context menu prohibited.");
      }
    };
    document.addEventListener("contextmenu", this.contextMenuHandler);

    // 5. Prevent Copy, Cut, Paste
    this.copyHandler = (e) => {
      if (this.isActive) {
        e.preventDefault();
        this.sendEventViolation("COPY_PASTE", "Clipboard copy/cut/paste attempt intercepted.");
      }
    };
    document.addEventListener("copy", this.copyHandler);
    document.addEventListener("cut", this.copyHandler);
    document.addEventListener("paste", this.copyHandler);

    // 6. Block Devtools and Navigation Shortcuts
    this.keyHandler = (e) => {
      if (!this.isActive) return;
      // F12 or Ctrl+Shift+I or Ctrl+U or Ctrl+C / Ctrl+V
      if (
        e.key === "F12" ||
        (e.ctrlKey && e.shiftKey && (e.key === "I" || e.key === "i" || e.key === "J" || e.key === "j")) ||
        (e.ctrlKey && (e.key === "U" || e.key === "u"))
      ) {
        e.preventDefault();
        this.sendEventViolation("DEVTOOLS_OPEN", "Developer Tools or source inspection attempt.");
      }
    };
    document.addEventListener("keydown", this.keyHandler);
  }

  sendEventViolation(eventType, details) {
    if (!this.isActive) return;
    console.warn(`[Proctor Event] ${eventType}: ${details}`);

    if (this.socket && this.socket.readyState === WebSocket.OPEN) {
      this.socket.send(JSON.stringify({
        type: "EVENT",
        event_type: eventType,
        details: details
      }));
    } else {
      // Fallback directly to Django API if socket is disconnected
      API.logViolation(this.attemptId, {
        violation_type: eventType,
        severity_weight: 2,
        details: details
      }).then(res => {
        if (res && res.auto_submitted) {
          this.onTerminate(`Exam auto-submitted: ${eventType}`);
        }
      });
    }
  }

  stop() {
    this.isActive = false;
    if (this.frameInterval) clearInterval(this.frameInterval);
    if (this.stream) {
      this.stream.getTracks().forEach(track => track.stop());
    }
    if (this.socket) {
      this.socket.close();
    }
    // Remove listeners
    document.removeEventListener("visibilitychange", this.visibilityHandler);
    window.removeEventListener("blur", this.blurHandler);
    document.removeEventListener("fullscreenchange", this.fullscreenHandler);
    document.removeEventListener("contextmenu", this.contextMenuHandler);
    document.removeEventListener("copy", this.copyHandler);
    document.removeEventListener("cut", this.copyHandler);
    document.removeEventListener("paste", this.copyHandler);
    document.removeEventListener("keydown", this.keyHandler);
  }
}
