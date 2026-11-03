import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

SERVICE_API_KEY = os.getenv("SERVICE_API_KEY", "")
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

# Backend service coordination
DJANGO_BASE_URL = os.getenv("DJANGO_BASE_URL", "http://localhost:8000")
DJANGO_API_URL = f"{DJANGO_BASE_URL}/api"

# Violation Severity Points Configuration
SEVERITY_WEIGHTS = {
    "TAB_SWITCH": 2,
    "WINDOW_BLUR": 1,
    "FULLSCREEN_EXIT": 3,
    "FACE_ABSENT": 3,
    "MULTIPLE_FACES": 5,
    "LOOKING_AWAY": 2,
    "COPY_PASTE": 2,
    "DEVTOOLS_OPEN": 4
}

# Thresholds
DEFAULT_MAX_VIOLATION_SCORE = 10
CONSECUTIVE_ABSENT_LIMIT = 2  # consecutive frame batches absent before logging
CONSECUTIVE_AWAY_LIMIT = 3