import os

# Secret used to sign JWT access tokens. Override in production via env var.
SECRET_KEY = os.environ.get("LINGO_SECRET", "lingo-dev-secret-change-me-in-production")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 30  # 30 days

# Where the SQLite file lives (next to the backend package root).
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.environ.get("LINGO_DB", os.path.join(BASE_DIR, "lingo.db"))

# Directory of the built React frontend (vite build output).
FRONTEND_DIST = os.path.join(os.path.dirname(BASE_DIR), "frontend", "dist")
