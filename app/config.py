import os
from pathlib import Path
from typing import Dict

from dotenv import load_dotenv

# Root directory of LeadFinder
BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")

# Vendored Google Maps scraper (see vendor/google_maps_scraper/README.md)
DEFAULT_SCRAPER_DIR = BASE_DIR / "vendor" / "google_maps_scraper"

class Settings:
    PROJECT_NAME: str = "LeadFinder"
    PROJECT_VERSION: str = "1.0.0"
    API_V1_STR: str = "/api"

    # Database
    DATABASE_URL: str = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR}/leadfinder.db")

    # Scraper Integration
    SCRAPER_DIR: Path = Path(os.getenv("SCRAPER_DIR", str(DEFAULT_SCRAPER_DIR)))
    DEFAULT_PROVIDER: str = os.getenv("DEFAULT_PROVIDER", "local_scraper")

    # Export storage directory
    EXPORTS_DIR: Path = BASE_DIR / "exports"
    
    # Enrichment settings
    MAX_CRAWL_PAGES: int = int(os.getenv("MAX_CRAWL_PAGES", "6"))
    CRAWL_TIMEOUT_SEC: float = float(os.getenv("CRAWL_TIMEOUT_SEC", "8.0"))

    # Configurable scoring defaults
    SCORING_WEIGHTS: Dict[str, int] = {
        "no_website": 40,
        "reviews_100_plus": 15,
        "reviews_50_plus": 10,
        "rating_4_plus": 10,
        "phone_available": 10,
        "social_presence": 5,
        "high_value_category": 15,
    }

    HIGH_VALUE_CATEGORIES: list = [
        "dentist", "dental", "clinic", "doctor", "plastic surgeon",
        "lawyer", "attorney", "law firm", "legal",
        "real estate", "realtor", "property",
        "gym", "fitness", "crossfit", "spa", "salon",
        "roofing", "plumber", "electrician", "hvac", "contractor",
        "restaurant", "catering", "hotel", "auto repair"
    ]

settings = Settings()
settings.EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
