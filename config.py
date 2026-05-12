import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    SECRET_KEY = os.environ.get("FLASK_SECRET_KEY", "dev-key-change-in-prod")
    DEBUG = os.environ.get("DEBUG", "False").lower() == "true"
    API_KEY = os.environ.get("API_KEY", "")
    SFL_API_BASE_URL = "https://api.sunflower-land.com"
    # Respect the 15s rate-limit recommended in official docs
    API_TIMEOUT = 15
    # Override the auto-fetched gem→SFL rate (from /api/v1.1/exchange).
    # Useful if you want a fixed rate regardless of SFL price fluctuations.
    # Leave unset to use the live rate (100-gem bundle).
    _gem_raw = os.environ.get("GEM_VALUE_SFL", "")
    GEM_VALUE_SFL: float | None = float(_gem_raw) if _gem_raw else None
