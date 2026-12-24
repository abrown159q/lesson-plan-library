"""Configuration for the Lesson Plan Library.

Set YCLAS_BASE_URL and YCLAS_API_KEY in a .env file (or environment variables)
to connect to a real YClas marketplace. Without them the app runs in demo mode.
"""
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PUBLIC_DIR = os.path.join(BASE_DIR, "public")
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
DATA_DIR = os.path.join(BASE_DIR, "data")


def _load_dotenv():
    path = os.path.join(BASE_DIR, ".env")
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            os.environ.setdefault(key, value)


_load_dotenv()

YCLAS_BASE_URL = os.environ.get("YCLAS_BASE_URL", "").strip().rstrip("/")
YCLAS_API_KEY = os.environ.get("YCLAS_API_KEY", "").strip()
YCLAS_CATEGORY_ID = os.environ.get("YCLAS_CATEGORY_ID", "").strip() or None
APP_BASE_URL = os.environ.get("APP_BASE_URL", "").strip().rstrip("/") or None
PORT = int(os.environ.get("PORT", "8000"))
MAX_UPLOAD_BYTES = 15 * 1024 * 1024

DEMO_MODE = not (YCLAS_BASE_URL and YCLAS_API_KEY)

ALLOWED_EXTENSIONS = {
    ".pdf", ".doc", ".docx", ".ppt", ".pptx", ".odt", ".rtf",
    ".txt", ".md", ".png", ".jpg", ".jpeg", ".webp",
}

DEFAULT_GRADES = ["K", "1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "All Grades"]
DEFAULT_SUBJECTS = [
    "Mathematics", "English Language Arts", "Science", "Social Studies",
    "Art", "Music", "Physical Education", "World Languages",
    "Technology / Computer Science", "Health", "Special Education",
]
DEFAULT_CROSS_CURRICULUM = [
    "STEM / STEAM", "Literacy Across Curriculum", "History & Culture",
    "Art Integration", "Technology Integration", "Environmental Education",
    "Financial Literacy", "Civics & Community", "Math Integration",
    "Music Integration", "Health & Wellness",
]
