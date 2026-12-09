import os

from dotenv import load_dotenv

load_dotenv()


def _int(name: str, default: int) -> int:
    return int(os.getenv(name, str(default)))


ENVIRONMENT = os.getenv("ENVIRONMENT", "development").lower()
IS_PRODUCTION = ENVIRONMENT == "production"
JWT_SECRET = os.getenv("JWT_SECRET", "")
SENTRY_DSN = os.getenv("SENTRY_DSN", "")
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()

# Comma-separated list of sites allowed to call the API
FRONTEND_ORIGINS = [
    o.strip().rstrip("/")
    for o in os.getenv("FRONTEND_URL", "http://localhost:5173").strip("\"'").split(",")
    if o.strip()
]

# Address of the website, used in links sent by email
APP_URL = os.getenv("APP_URL", FRONTEND_ORIGINS[0] if FRONTEND_ORIGINS else "http://localhost:5173").rstrip("/")

# Email through Resend (https://resend.com). Without a key, development logs the
# emails instead; production refuses to start.
RESEND_API_KEY = os.getenv("RESEND_API_KEY", "")
EMAIL_FROM = os.getenv("EMAIL_FROM", "")
RESET_LINK_MINUTES = _int("RESET_LINK_MINUTES", 30)
VERIFY_LINK_HOURS = _int("VERIFY_LINK_HOURS", 24)

# Cookies. "lax" needs the frontend and API on the same site; see doc/deployment.md
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "true" if IS_PRODUCTION else "false").lower() == "true"
COOKIE_SAMESITE = os.getenv("COOKIE_SAMESITE", "lax").lower()
SESSION_HOURS = _int("SESSION_HOURS", 24)
MAX_BODY_MB = _int("MAX_BODY_MB", 55)

# LLM Configuration
COHERE_MODEL = os.getenv("COHERE_MODEL", "command-r-plus-08-2024")
COHERE_TOP_K = _int("COHERE_TOP_K", 5)
COHERE_TEMPERATURE = float(os.getenv("COHERE_TEMPERATURE", "0.3"))

# Postgres with pgvector holds the search index of normal documents
POSTGRES_POOL_SIZE = _int("POSTGRES_POOL_SIZE", 10)

# Built confidential search indexes kept in memory so follow-up questions skip the rebuild.
# Size is the number of documents per server process (0 turns the cache off).
SEARCH_CACHE_SIZE = _int("SEARCH_CACHE_SIZE", 32)
SEARCH_CACHE_IDLE_SECONDS = _int("SEARCH_CACHE_IDLE_SECONDS", 600)

# Process uploads inside the API process. Set to false when running app.worker separately.
RUN_WORKER = os.getenv("RUN_WORKER", "true").lower() == "true"

# Number of reverse proxies in front of the app. Must be set behind a proxy,
# otherwise all visitors share one IP for rate limiting.
TRUSTED_PROXY_COUNT = _int("TRUSTED_PROXY_COUNT", 0)

# Rate limits
LOGIN_PER_PAIR_15MIN = _int("LOGIN_PER_PAIR_15MIN", 10)
LOGIN_PER_IP_15MIN = _int("LOGIN_PER_IP_15MIN", 50)
LOGIN_UNKNOWN_DEVICES_15MIN = _int("LOGIN_UNKNOWN_DEVICES_15MIN", 100)
SIGNUP_PER_IP_HOUR = _int("SIGNUP_PER_IP_HOUR", 10)
UNLOCK_PER_DOCUMENT_15MIN = _int("UNLOCK_PER_DOCUMENT_15MIN", 10)
UPLOAD_PER_HOUR = _int("UPLOAD_PER_HOUR", 10)
UPLOAD_PER_DAY = _int("UPLOAD_PER_DAY", 30)
ASK_PER_MINUTE = _int("ASK_PER_MINUTE", 20)
ASK_PER_DAY = _int("ASK_PER_DAY", 200)
RESET_PER_EMAIL_HOUR = _int("RESET_PER_EMAIL_HOUR", 3)
RESET_PER_IP_HOUR = _int("RESET_PER_IP_HOUR", 10)
VERIFY_EMAILS_PER_HOUR = _int("VERIFY_EMAILS_PER_HOUR", 3)


def validate_config() -> None:
    """Fail at startup rather than on a user's first request."""
    names = ("MONGO_URI", "MONGO_DB", "POSTGRES_URI", "JWT_SECRET", "COHERE_API_KEY", "ASSEMBLYAI_API_KEY")
    missing = [name for name in names if not os.getenv(name)]
    if missing:
        raise RuntimeError(f"Missing environment variables: {', '.join(missing)}")
    if len(JWT_SECRET) < 32:
        raise RuntimeError("JWT_SECRET must be at least 32 characters.")
    if COOKIE_SAMESITE not in ("lax", "strict", "none"):
        raise RuntimeError("COOKIE_SAMESITE must be lax, strict or none.")
    if (IS_PRODUCTION or COOKIE_SAMESITE == "none") and not COOKIE_SECURE:
        raise RuntimeError("COOKIE_SECURE must be true in production and with COOKIE_SAMESITE=none.")
    if IS_PRODUCTION and not (RESEND_API_KEY and EMAIL_FROM):
        raise RuntimeError("RESEND_API_KEY and EMAIL_FROM are required in production (password reset emails).")
    if "*" in FRONTEND_ORIGINS:
        raise RuntimeError("FRONTEND_URL cannot be a wildcard.")
