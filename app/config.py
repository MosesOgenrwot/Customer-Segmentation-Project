"""Central configuration. Every value can be overridden with an environment variable
(or a .env file in the project root)."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    env_file = BASE_DIR / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip().strip('"').strip("'")
        if value:  # a blank value in .env means "use the default"
            os.environ.setdefault(key.strip(), value)


_load_dotenv()


def _bool(name: str, default: bool) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def _int(name: str, default: int) -> int:
    return int(os.environ.get(name, default))


def _normalise_db_url(url: str) -> str:
    if url.startswith("postgres://"):
        return "postgresql+psycopg2://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg2://" + url[len("postgresql://"):]
    return url


class Settings:
    APP_NAME = os.environ.get("APP_NAME", "Troyreece Customer Intelligence")
    APP_DOMAIN = os.environ.get("APP_DOMAIN", "http://troyreece")
    CURRENCY = os.environ.get("CURRENCY", "USD")

    STORAGE_DIR = Path(os.environ.get("STORAGE_DIR", BASE_DIR / "storage"))
    MODEL_DIR = STORAGE_DIR / "models"
    DATABASE_URL = _normalise_db_url(
        os.environ.get("DATABASE_URL") or f"sqlite:///{(STORAGE_DIR / 'segmentation.db').as_posix()}"
    )

    SECRET_KEY = os.environ.get("SECRET_KEY", "change-this-secret-before-deploying")
    TOKEN_TTL_MINUTES = _int("TOKEN_TTL_MINUTES", 480)

    ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "Troyreece@2026")
    VIEWER_USERNAME = os.environ.get("VIEWER_USERNAME", "analyst")
    VIEWER_PASSWORD = os.environ.get("VIEWER_PASSWORD", "Insights@2026")

    AUTO_SEED_SYNTHETIC = _bool("AUTO_SEED_SYNTHETIC", True)
    SYNTHETIC_CUSTOMERS = _int("SYNTHETIC_CUSTOMERS", 5000)
    SYNTHETIC_SEED = _int("SYNTHETIC_SEED", 42)

    K_MIN = _int("K_MIN", 4)
    K_MAX = _int("K_MAX", 8)
    KEEP_RUNS = _int("KEEP_RUNS", 5)
    RETRAIN_INTERVAL_HOURS = _int("RETRAIN_INTERVAL_HOURS", 0)

    CORS_ORIGINS = [o.strip() for o in os.environ.get("CORS_ORIGINS", "").split(",") if o.strip()]


settings = Settings()
settings.STORAGE_DIR.mkdir(parents=True, exist_ok=True)
settings.MODEL_DIR.mkdir(parents=True, exist_ok=True)