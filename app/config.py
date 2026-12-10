import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def load_env():
    """Tiny .env loader (no extra dependency)."""
    env_file = BASE_DIR / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


load_env()


class Config:
    DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/diabetes_db")
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-change-me")
    HOST = os.environ.get("HOST", "0.0.0.0" if os.environ.get("PORT") and os.environ.get("RAILWAY_ENVIRONMENT") else "127.0.0.1")
    PORT = int(os.environ.get("PORT", "5000"))
    ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "Admin@12345")
    MODEL_PATH = os.environ.get("MODEL_PATH", str(BASE_DIR / "ml" / "model.joblib"))
    ON_CLOUD = bool(os.environ.get("RAILWAY_ENVIRONMENT") or os.environ.get("RAILWAY_PROJECT_ID") or os.environ.get("PRODUCTION") == "1")
    SESSION_COOKIE_SECURE = ON_CLOUD or os.environ.get("COOKIE_SECURE") == "1"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    PERMANENT_SESSION_LIFETIME = 60 * 60 * 8  # 8 hours
