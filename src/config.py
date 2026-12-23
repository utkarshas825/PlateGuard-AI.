from pathlib import Path
from datetime import datetime

# Base Directories
BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "vehicle_system.db"
MODEL_PATH = BASE_DIR / "license_plate_detector.pt"
SAVED_IMAGES_DIR = BASE_DIR / "saved_images"
SAVED_FRAMES_DIR = SAVED_IMAGES_DIR / "frames"
SAVED_PLATES_DIR = SAVED_IMAGES_DIR / "plates"
SYSTEM_LOGS_DIR = BASE_DIR / "system_logs"
LOG_FILE_PATH = SYSTEM_LOGS_DIR / "app.log"

# Ensure runtime directories exist
SAVED_FRAMES_DIR.mkdir(parents=True, exist_ok=True)
SAVED_PLATES_DIR.mkdir(parents=True, exist_ok=True)
SYSTEM_LOGS_DIR.mkdir(parents=True, exist_ok=True)

# Compliance Rule Constants (NGT & Motor Vehicle Norms)
DIESEL_MAX_AGE_YEARS = 10
PETROL_MAX_AGE_YEARS = 15
CNG_MAX_AGE_YEARS = 15

# Server Configuration
HOST = "0.0.0.0"
PORT = 8000

def get_current_year() -> int:
    """Return the reference current year."""
    return datetime.now().year
