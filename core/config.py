import os
from pathlib import Path

# Load environment variables
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    # Manual minimal .env loader fallback if dotenv not installed
    env_file = Path(__file__).parents[1].resolve() / ".env"
    if env_file.exists():
        with open(env_file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip())

# TMDb API configuration
TMDB_TOKEN = os.getenv("TMDB_TOKEN")
TMDB_BASE_URL = "https://api.themoviedb.org/3"

# Gemini API configuration (for Dashboard AI Assistant)
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-4-hydrogen")

# Project paths
PROJECT_DIR = Path(__file__).parents[1].resolve()
DB_PATH = PROJECT_DIR / "database" / "letterboxd.db"
EXPORTS_DIR = PROJECT_DIR / "data_exports"

# IMDb dataset paths & settings
IMDB_DIR = PROJECT_DIR / "imdb_dataset"
IMDB_DATASET_URL = "https://datasets.imdbws.com/title.ratings.tsv.gz"
IMDB_GZ_PATH = IMDB_DIR / "title.ratings.tsv.gz"
IMDB_TSV_PATH = IMDB_DIR / "title.ratings.tsv"
IMDB_MAX_AGE_DAYS = 30

# Schema version
SCHEMA_VERSION = "1.4.0"

# Cast selection rule: max(min(30% of total cast, 25), 10)
CAST_FRACTION = 0.30
CAST_MAX = 25
CAST_MIN = 10