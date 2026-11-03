import asyncio
import logging
import requests
from typing import Dict, Set, Optional
from fastapi import WebSocket
import redis.asyncio as redis
from config import (
    DJANGO_API_URL, SEVERITY_WEIGHTS, DEFAULT_MAX_VIOLATION_SCORE,
    SERVICE_API_KEY, REDIS_URL,
)

logger = logging.getLogger("proctoring_session")

class SessionManager:
    def __init__(self):
        # attempt_id -> session data
        self.active_sessions: Dict[int, dict] = {}
        # Connected teacher WebSockets
        self.teacher_websockets: Set[WebSocket] = set()
        # Redis: violation score/warnings yaha save hote hain (restart ya reconnect pe bachte hain)
        self.redis = redis.from_url(
            REDIS_URL, decode_responses=True,
            socket_connect_timeout=1, socket_timeout=1,
        )

    @staticmethod
    def _key(attempt_id: int) -> str:
        return f"proctor:session:{attempt_id}"

    async def _load_state(self, attempt_id: int) -> Optional[dict]:
        try:
            data = await self.redis.hgetall(self._key(attempt_id))
            return data or None
        except Exception as e:
            logger.warning(f"Redis unavailable (load): {e}")
            return None

    async def _save_state(self, attempt_id: int, session: dict):
        try:
            key = self._key(attempt_id)
            await self.redis.hset(key, mapping={
                "score": session["current_violation_score"],
                "warnings": session["warnings_issued"],
                "terminated": int(session["is_terminated"]),
            })
            await self.redis.expire(key, 60 * 60 * 6)  # 6 ghante baad apne aap delete
        except Exception as e:
            logger.warning(f"Redis unavailable (save): {e}")

    async def redis_ok(self) -> bool:
        try:
            return bool(await self.redis.ping())
        except Exception:
            return False

    async def register_student(self, attempt_id: int, websocket: WebSocket, student_name: str = "Student", max_violation_score: int = DEFAULT_MAX_VIOLATION_SCORE):
        self.active_sessions[attempt_id] = {
            "ws": websocket,
            "student_name": student_name,
            "current_violation_score": 0,
            "max_violation_score": max_violation_score,
            "consecutive_absent": 0,
            "consecutive_away": 0,
            "warnings_issued": 0,
            "is_terminated": False,
            "last_face_status": "NORMAL"
        }
        # Reconnect ya server restart ke baad purana score wapas lao (refresh se score reset na ho)
        saved = await self._load_state(attempt_id)
        if saved:
            session = self.active_sessions[attempt_id]
            session["current_violation_score"] = int(saved.get("score", 0))
            session["warnings_issued"] = int(saved.get("warnings", 0))
            session["is_terminated"] = saved.get("terminated") == "1"
            logger.info(f"Restored state for attempt #{attempt_id} from Redis")
        else:
            await self._save_state(attempt_id, self.active_sessions[attempt_id])
        logger.info(f"Registered student attempt #{attempt_id} ({student_name})")
        await self.broadcast_to_teachers({
            "event": "STUDENT_CONNECTED",
            "attempt_id": attempt_id,
            "student_name": student_name,
            "message": f"Student {student_name} entered exam session."
        })

    async def unregister_student(self, attempt_id: int):
        if attempt_id in self.active_sessions:
            name = self.active_sessions[attempt_id].get("student_name", "Student")
            del self.active_sessions[attempt_id]
            logger.info(f"Unregistered student attempt #{attempt_id}")
            await self.broadcast_to_teachers({
                "event": "STUDENT_DISCONNECTED",
                "attempt_id": attempt_id,
                "student_name": name,
                "message": f"Student {name} left or finished exam."
            })

    async def register_teacher(self, websocket: WebSocket):
        self.teacher_websockets.add(websocket)
        logger.info("Teacher connected to live monitoring hub.")
        # Send current active sessions overview to new teacher
        summary = [
            {
                "attempt_id": aid,
                "student_name": data["student_name"],
                "score": data["current_violation_score"],
                "max_score": data["max_violation_score"],
                "status": data["last_face_status"]
            }
            for aid, data in self.active_sessions.items()
        ]
        await websocket.send_json({"event": "ACTIVE_SESSIONS_SYNC", "sessions": summary})

    async def unregister_teacher(self, websocket: WebSocket):
        self.teacher_websockets.discard(websocket)
        logger.info("Teacher disconnected from monitoring hub.")

    async def broadcast_to_teachers(self, payload: dict):
        stale = set()
        for ws in self.teacher_websockets:
            try:
                await ws.send_json(payload)
            except Exception:
                stale.add(ws)
        for dead_ws in stale:
            self.teacher_websockets.discard(dead_ws)

    def log_violation_to_django(self, attempt_id: int, violation_type: str, severity: int, details: str, snapshot_data: str = ""):
        """Asynchronously sync violation record with Django backend."""
        try:
            url = f"{DJANGO_API_URL}/exams/attempts/{attempt_id}/log-violation/"
            res = requests.post(url, headers={"X-Service-Key": SERVICE_API_KEY}, json={
                "violation_type": violation_type,
                "severity_weight": severity,
                "details": details,
                "snapshot_data": snapshot_data[:50000] if snapshot_data else ""
            }, timeout=3.0)
            if res.ok:
                return res.json()
        except Exception as e:
            logger.error(f"Failed to sync violation to Django: {e}")
        return None

    async def record_violation(self, attempt_id: int, violation_type: str, details: str, snapshot_data: str = "") -> dict:
        session = self.active_sessions.get(attempt_id)
        if not session:
            return {"error": "Attempt not active"}

        severity = SEVERITY_WEIGHTS.get(violation_type, 1)
        session["current_violation_score"] += severity
        session["warnings_issued"] += 1
        current_score = session["current_violation_score"]
        max_score = session["max_violation_score"]
        await self._save_state(attempt_id, session)

        # Call Django to persist
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(
            None,
            self.log_violation_to_django,
            attempt_id, violation_type, severity, details, snapshot_data
        )

        # Notify teachers
        await self.broadcast_to_teachers({
            "event": "VIOLATION_ALERT",
            "attempt_id": attempt_id,
            "student_name": session["student_name"],
            "violation_type": violation_type,
            "severity": severity,
            "current_score": current_score,
            "max_score": max_score,
            "details": details,
            "snapshot_data": snapshot_data
        })

        # Check if threshold breached
        is_terminated = False
        if current_score >= max_score:
            session["is_terminated"] = True
            is_terminated = True
            await self._save_state(attempt_id, session)
            # Send termination notice to teacher
            await self.broadcast_to_teachers({
                "event": "AUTO_SUBMIT_TRIGGERED",
                "attempt_id": attempt_id,
                "student_name": session["student_name"],
                "reason": f"Violation score threshold breached ({current_score}/{max_score})"
            })

        return {
            "violation_type": violation_type,
            "severity": severity,
            "current_score": current_score,
            "max_score": max_score,
            "warnings_issued": session["warnings_issued"],
            "is_terminated": is_terminated,
            "message": f"Violation detected: {violation_type.replace('_', ' ').title()} (+{severity} pts)"
        }

manager = SessionManager()