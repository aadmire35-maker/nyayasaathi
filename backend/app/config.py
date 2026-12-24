import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent


def _load_dotenv_file(path: Path):
    """Lightweight zero-dependency .env loader (does not overwrite real env vars)."""
    if not path.exists():
        return
    try:
        for raw_line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            if line.startswith("export "):
                line = line[7:].strip()
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val
    except Exception:
        pass


_load_dotenv_file(PROJECT_ROOT / ".env")
_load_dotenv_file(BASE_DIR / ".env")

STORAGE_ROOT = Path(os.getenv("STORAGE_ROOT", str(BASE_DIR / "storage"))).resolve()
ORIGINALS_DIR = STORAGE_ROOT / "originals"
DERIVED_DIR = STORAGE_ROOT / "derived"
ORIGINALS_DIR.mkdir(parents=True, exist_ok=True)
DERIVED_DIR.mkdir(parents=True, exist_ok=True)

DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{(BASE_DIR / 'nyayasaathi.db').as_posix()}")


def _load_or_create_secret() -> str:
    env_secret = os.getenv("NYAYASAATHI_SECRET_KEY")
    if env_secret and "CHANGE_ME" not in env_secret:
        return env_secret
    secret_file = BASE_DIR / ".dev_secret"
    if secret_file.exists():
        return secret_file.read_text(encoding="utf-8").strip()
    token = secrets.token_hex(32)
    secret_file.write_text(token, encoding="utf-8")
    return token


SECRET_KEY = _load_or_create_secret()
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_MINUTES = int(os.getenv("NYAYASAATHI_ACCESS_TOKEN_MINUTES", "480"))
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "25"))
ALLOWED_UPLOAD_EXTENSIONS = {
    ".pdf", ".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".txt", ".bmp",
}
ALLOWED_EVIDENCE_EXTENSIONS = ALLOWED_UPLOAD_EXTENSIONS | {
    ".mp4", ".mov", ".avi", ".mp3", ".wav", ".m4a", ".eml", ".csv", ".json", ".doc", ".docx",
}

CORS_ORIGINS = [
    o.strip()
    for o in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173",
    ).split(",")
    if o.strip()
]

# Gemini-first AI configuration (auto-enables Gemini whenever GEMINI_API_KEY is present)
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
_raw_llm_key = os.getenv("LLM_API_KEY", "").strip()
_raw_llm_provider = os.getenv("LLM_PROVIDER", "").strip().lower()

if GEMINI_API_KEY:
    LLM_PROVIDER = "gemini"
    LLM_API_KEY = GEMINI_API_KEY
elif _raw_llm_key and _raw_llm_provider in ("", "none"):
    LLM_PROVIDER = "gemini"
    LLM_API_KEY = _raw_llm_key
else:
    LLM_PROVIDER = _raw_llm_provider or "none"
    LLM_API_KEY = _raw_llm_key

LLM_MODEL = os.getenv("LLM_MODEL", "").strip() or ("gemini-3.5-flash-lite" if LLM_PROVIDER == "gemini" else "")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "").strip()
TESSERACT_CMD = os.getenv("TESSERACT_CMD", "").strip()

ALL_ROLES = [
    "citizen",
    "land_buyer",
    "land_seller",
    "student",
    "advocate",
    "legal_researcher",
    "admin",
    "govt_dept_officer",
    "govt_legal_officer",
    "auditor",
]

ROLE_LABELS = {
    "citizen": "Citizen / General User",
    "land_buyer": "Land Buyer",
    "land_seller": "Land Seller",
    "student": "Student",
    "advocate": "Registered Advocate",
    "legal_researcher": "Legal Researcher / Reviewer",
    "admin": "Platform Administrator",
    "govt_dept_officer": "Authorized Govt Department Officer",
    "govt_legal_officer": "Authorized Govt Legal Cell Officer",
    "auditor": "System Auditor",
}

PRIVILEGED_ROLES = {"admin", "govt_dept_officer", "govt_legal_officer", "auditor"}
GOVT_COMPLIANCE_ROLES = {"govt_dept_officer", "govt_legal_officer", "admin", "auditor"}
LEGAL_KB_ROLES = {"admin", "legal_researcher"}
SELF_REGISTERABLE_ROLES = {"citizen", "land_buyer", "land_seller", "student", "advocate"}
