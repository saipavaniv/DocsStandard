from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

STORAGE_DIR = BASE_DIR / "storage"
UPLOAD_DIR = STORAGE_DIR / "uploads"
PROCESSED_DIR = STORAGE_DIR / "processed"
TEMP_DIR = STORAGE_DIR / "temp"
AUDIT_DIR = STORAGE_DIR / "audit_logs"

for directory in [
    STORAGE_DIR,
    UPLOAD_DIR,
    PROCESSED_DIR,
    TEMP_DIR,
    AUDIT_DIR,
]:
    directory.mkdir(parents=True, exist_ok=True)