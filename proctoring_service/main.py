import json
import logging
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from detector import FaceBehaviorDetector
from session_manager import manager
from config import CONSECUTIVE_ABSENT_LIMIT, CONSECUTIVE_AWAY_LIMIT

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("proctoring_app")

app = FastAPI(title="AI Proctoring Microservice", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

detector = FaceBehaviorDetector()

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "AI Proctoring Microservice",
        "engine": f"{detector.engine_name} + WebSocket",
        "active_students": len(manager.active_sessions),
        "connected_teachers": len(manager.teacher_websockets)
    }

@app.get("/sessions")
def get_sessions():
    return {
        "active_sessions": [
            {
                "attempt_id": aid,
                "student_name": data["student_name"],
                "score": data["current_violation_score"],
                "max_score": data["max_violation_score"],
                "warnings": data["warnings_issued"],
                "status": data["last_face_status"]
            }
            for aid, data in manager.active_sessions.items()
        ]
    }

@app.websocket("/ws/teacher/live")
async def teacher_live_websocket(websocket: WebSocket):
    """WebSocket endpoint for teachers to receive live examination alerts in real time."""
    await websocket.accept()
    await manager.register_teacher(websocket)
    try:
        while True:
            # Keep-alive ping/pong
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        await manager.unregister_teacher(websocket)
    except Exception as e:
        logger.error(f"Teacher WS error: {e}")
        await manager.unregister_teacher(websocket)

@app.websocket("/ws/proctor/{attempt_id}")
async def student_proctor_websocket(websocket: WebSocket, attempt_id: int):
    """
    WebSocket endpoint for individual examinee proctoring session.
    Receives periodic webcam frames and browser anti-cheating events.
    """
    await websocket.accept()
    logger.info(f"Accepted student WS connection for attempt #{attempt_id}")

    try:
        # First message expected: init session info
        init_raw = await websocket.receive_text()
        init_data = json.loads(init_raw)
        student_name = init_data.get("student_name", "Student")
        max_score = int(init_data.get("max_violation_score", 10))

        await manager.register_student(attempt_id, websocket, student_name=student_name, max_violation_score=max_score)
        await websocket.send_json({
            "type": "INITIALIZED",
            "message": "AI Proctoring session established. Camera & event stream active.",
            "attempt_id": attempt_id,
            "max_violation_score": max_score
        })

        while True:
            data_raw = await websocket.receive_text()
            data = json.loads(data_raw)
            msg_type = data.get("type")

            session = manager.active_sessions.get(attempt_id)
            if not session:
                break

            # Handle Frame Analysis
            if msg_type == "FRAME":
                image_b64 = data.get("image", "")
                if not image_b64:
                    continue

                try:
                    frame = detector.decode64_image = detector.decode_base64_image(image_b64)
                    result = detector.analyze_frame(frame)
                except Exception as ex:
                    logger.warning(f"Error decoding frame for attempt #{attempt_id}: {ex}")
                    continue

                violation_type = result.get("violation_type")
                violation_result = None

                if violation_type == "FACE_ABSENT":
                    session["consecutive_absent"] += 1
                    session["consecutive_away"] = 0
                    session["last_face_status"] = "ABSENT"
                    if session["consecutive_absent"] >= CONSECUTIVE_ABSENT_LIMIT:
                        violation_result = await manager.record_violation(
                            attempt_id=attempt_id,
                            violation_type="FACE_ABSENT",
                            details="No face detected in camera for consecutive frames.",
                            snapshot_data=image_b64
                        )
                        session["consecutive_absent"] = 0
                elif violation_type == "MULTIPLE_FACES":
                    session["consecutive_absent"] = 0
                    session["consecutive_away"] = 0
                    session["last_face_status"] = "MULTIPLE"
                    violation_result = await manager.record_violation(
                        attempt_id=attempt_id,
                        violation_type="MULTIPLE_FACES",
                        details=f"Multiple faces detected ({result.get('face_count')} individuals visible in frame).",
                        snapshot_data=image_b64
                    )
                elif violation_type == "LOOKING_AWAY":
                    session["consecutive_away"] += 1
                    session["consecutive_absent"] = 0
                    session["last_face_status"] = "LOOKING_AWAY"
                    if session["consecutive_away"] >= CONSECUTIVE_AWAY_LIMIT:
                        violation_result = await manager.record_violation(
                            attempt_id=attempt_id,
                            violation_type="LOOKING_AWAY",
                            details="Candidate looking away or head turned from screen repeatedly.",
                            snapshot_data=image_b64
                        )
                        session["consecutive_away"] = 0
                else:
                    # Normal
                    session["consecutive_absent"] = 0
                    session["consecutive_away"] = 0
                    session["last_face_status"] = "NORMAL"

                # Reply to client with real-time feedback
                response_payload = {
                    "type": "FRAME_RESULT",
                    "face_count": result.get("face_count", 0),
                    "is_normal": result.get("is_normal", True),
                    "faces": result.get("faces", []),
                    "current_score": session["current_violation_score"],
                    "max_score": session["max_violation_score"],
                    "violation": violation_result
                }
                await websocket.send_json(response_payload)

                if violation_result and violation_result.get("is_terminated"):
                    await websocket.send_json({
                        "type": "TERMINATE_EXAM",
                        "reason": f"Violation score exceeded threshold limit ({session['current_violation_score']}/{session['max_violation_score']})"
                    })
                    break

            # Handle Browser Event (Tab switch, blur, fullscreen exit, copy/paste)
            elif msg_type == "EVENT":
                event_type = data.get("event_type", "WINDOW_BLUR")
                event_details = data.get("details", "")
                snapshot = data.get("snapshot", "")

                violation_result = await manager.record_violation(
                    attempt_id=attempt_id,
                    violation_type=event_type,
                    details=event_details,
                    snapshot_data=snapshot
                )

                await websocket.send_json({
                    "type": "EVENT_ALERT",
                    "violation": violation_result,
                    "current_score": session["current_violation_score"],
                    "max_score": session["max_violation_score"]
                })

                if violation_result.get("is_terminated"):
                    await websocket.send_json({
                        "type": "TERMINATE_EXAM",
                        "reason": f"Violation limit exceeded due to browser event: {event_type}"
                    })
                    break

    except WebSocketDisconnect:
        logger.info(f"Student disconnected from attempt #{attempt_id}")
    except Exception as e:
        logger.error(f"Error in student proctoring socket: {e}")
    finally:
        await manager.unregister_student(attempt_id)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8001, reload=True)
