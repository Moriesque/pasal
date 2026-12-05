"""All settings come from environment variables (Vercel project settings, or your shell). No file is required."""
import os


def _int(name: str, default: int) -> int:
    return int(os.getenv(name, default))


DATABASE_URL = os.getenv("DATABASE_URL", "")
IP_HASH_SALT = os.getenv("IP_HASH_SALT", "change-me")
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()]

LIMIT_PER_HOUR = _int("LIMIT_PER_HOUR", 8)
LIMIT_PER_DAY = _int("LIMIT_PER_DAY", 30)
GLOBAL_LIMIT_PER_DAY = _int("GLOBAL_LIMIT_PER_DAY", 400)
MAX_QUESTION_CHARS = _int("MAX_QUESTION_CHARS", 300)
TOP_K = _int("TOP_K", 5)


def connect(url: str = "", **kw):
    """Supabase's transaction pooler (port 6543) does not support prepared statements."""
    import psycopg
    return psycopg.connect(url or DATABASE_URL, prepare_threshold=None, **kw)
