import base64
import logging
import os
import urllib.request
from pathlib import Path

import cv2
import numpy as np

logger = logging.getLogger("proctoring_detector")

# MediaPipe Face Landmarker model (pehli baar apne aap download hota hai, ~4 MB)
MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/"
    "face_landmarker/face_landmarker/float16/1/face_landmarker.task"
)
MODEL_PATH = Path(__file__).resolve().parent / "models" / "face_landmarker.task"

# Face landmark indices
NOSE_TIP, LEFT_EDGE, RIGHT_EDGE = 1, 234, 454

# Seedha dekhne pe ratio ~0.5 hota hai. Is range ke bahar = sir ghuma hua.
# Zyada false alarm aaye to range badhao (jaise 0.25 / 0.75), kam pakde to ghatao.
YAW_MIN, YAW_MAX = 0.30, 0.70


def _ensure_model() -> bool:
    """Model file na ho to download karo. Fail hone par False (Haar fallback chalega)."""
    if MODEL_PATH.exists() and MODEL_PATH.stat().st_size > 0:
        return True
    try:
        MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
        tmp = MODEL_PATH.with_suffix(".part")
        logger.info("Downloading MediaPipe face model...")
        urllib.request.urlretrieve(MODEL_URL, tmp)
        tmp.replace(MODEL_PATH)
        return True
    except Exception as e:
        logger.warning(f"Could not download MediaPipe model: {e}")
        return False


class FaceBehaviorDetector:
    def __init__(self):
        # Haar cascades: fallback agar MediaPipe na chale
        self.face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
        self.eye_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_eye.xml')

        self.landmarker = None
        self.engine_name = "OpenCV Haar Cascades"
        self._init_mediapipe()

    def _init_mediapipe(self):
        # Kam RAM wale server (jaise Render free) pe USE_MEDIAPIPE=0 rakho, tab Haar chalega
        if os.getenv("USE_MEDIAPIPE", "1") == "0":
            logger.info("USE_MEDIAPIPE=0, using Haar cascades.")
            return
        try:
            import mediapipe as mp
            from mediapipe.tasks.python import BaseOptions, vision

            if not _ensure_model():
                return
            options = vision.FaceLandmarkerOptions(
                base_options=BaseOptions(model_asset_path=str(MODEL_PATH)),
                running_mode=vision.RunningMode.IMAGE,
                num_faces=3,
                min_face_detection_confidence=0.5,
                min_face_presence_confidence=0.5,
            )
            self.landmarker = vision.FaceLandmarker.create_from_options(options)
            self._mp = mp
            self.engine_name = "MediaPipe Face Landmarker"
            logger.info("MediaPipe face landmarker loaded.")
        except Exception as e:
            logger.warning(f"MediaPipe unavailable, using Haar fallback: {e}")
            self.landmarker = None

    def decode_base64_image(self, base64_str: str) -> np.ndarray:
        """Decodes base64 string (with or without data:image prefix) into OpenCV BGR numpy array."""
        if ',' in base64_str:
            base64_str = base64_str.split(',', 1)[1]
        img_bytes = base64.b64decode(base64_str)
        nparr = np.frombuffer(img_bytes, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        return img

    # ---------- result helpers ----------
    @staticmethod
    def _result(face_count, violation_type, message, faces):
        return {
            "face_count": face_count,
            "violation_type": violation_type,
            "message": message,
            "is_normal": violation_type is None,
            "faces": faces,
        }

    def analyze_frame(self, frame_bgr: np.ndarray) -> dict:
        """
        Webcam frame check:
        - 0 faces (FACE_ABSENT)
        - >= 2 faces (MULTIPLE_FACES)
        - Sir ghuma hua / looking away (LOOKING_AWAY)
        """
        if frame_bgr is None or frame_bgr.size == 0:
            return self._result(0, "FACE_ABSENT", "Empty or unreadable camera frame", [])

        if self.landmarker is not None:
            try:
                return self._analyze_mediapipe(frame_bgr)
            except Exception as e:
                logger.warning(f"MediaPipe frame analysis failed, using Haar: {e}")
        return self._analyze_haar(frame_bgr)

    # ---------- MediaPipe ----------
    def _analyze_mediapipe(self, frame_bgr: np.ndarray) -> dict:
        rgb = np.ascontiguousarray(cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB))
        mp_image = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=rgb)
        res = self.landmarker.detect(mp_image)
        height, width = frame_bgr.shape[:2]
        return self._evaluate_landmarks(res.face_landmarks or [], width, height)

    def _evaluate_landmarks(self, faces_landmarks, width: int, height: int) -> dict:
        face_list = []
        for lms in faces_landmarks:
            xs = [p.x for p in lms]
            ys = [p.y for p in lms]
            x0, x1 = max(min(xs), 0.0), min(max(xs), 1.0)
            y0, y1 = max(min(ys), 0.0), min(max(ys), 1.0)
            face_list.append({
                "x": int(x0 * width), "y": int(y0 * height),
                "w": int((x1 - x0) * width), "h": int((y1 - y0) * height),
            })

        count = len(faces_landmarks)
        if count == 0:
            return self._result(0, "FACE_ABSENT", "No face detected in camera view.", [])
        if count > 1:
            return self._result(count, "MULTIPLE_FACES",
                                f"Suspicious activity: {count} faces detected in frame!", face_list)

        lms = faces_landmarks[0]
        left, right, nose = lms[LEFT_EDGE].x, lms[RIGHT_EDGE].x, lms[NOSE_TIP].x
        span = right - left
        if abs(span) < 1e-6:
            return self._result(1, "LOOKING_AWAY", "Face not clearly visible.", face_list)
        yaw_ratio = (nose - left) / span
        if yaw_ratio < YAW_MIN or yaw_ratio > YAW_MAX:
            return self._result(1, "LOOKING_AWAY",
                                "Student looking away or head turned from screen.", face_list)
        return self._result(1, None, "Candidate present and focused.", face_list)

    # ---------- Haar fallback (purana logic) ----------
    def _analyze_haar(self, frame_bgr: np.ndarray) -> dict:
        height, width, _ = frame_bgr.shape
        gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
        gray = cv2.equalizeHist(gray)

        faces = self.face_cascade.detectMultiScale(
            gray,
            scaleFactor=1.15,
            minNeighbors=5,
            minSize=(int(min(height, width) * 0.15), int(min(height, width) * 0.15))
        )

        face_count = len(faces)
        face_list = [{"x": int(x), "y": int(y), "w": int(w), "h": int(h)} for (x, y, w, h) in faces]

        if face_count == 0:
            return self._result(0, "FACE_ABSENT", "No face detected in camera view.", [])
        if face_count > 1:
            return self._result(face_count, "MULTIPLE_FACES",
                                f"Suspicious activity: {face_count} faces detected in frame!", face_list)

        (x, y, w, h) = faces[0]
        face_roi_gray = gray[y:y + h, x:x + w]
        horizontal_offset = abs((x + w / 2) - width / 2) / width
        eyes = self.eye_cascade.detectMultiScale(face_roi_gray, scaleFactor=1.1, minNeighbors=4, minSize=(15, 15))

        if horizontal_offset > 0.38 and len(eyes) == 0:
            return self._result(1, "LOOKING_AWAY",
                                "Student looking away or head turned from screen.", face_list)
        return self._result(1, None, "Candidate present and focused.", face_list)
