"""Application configuration loaded from environment variables."""
import os

from dotenv import load_dotenv

# Reads local .env in development; on Vercel the platform injects
# environment variables directly, so load_dotenv() is a no-op there.
load_dotenv()


def _split_csv(v: str) -> list[str]:
    return [x.strip() for x in v.split(",") if x.strip()]


class Settings:
    FORTYGUARD_API_KEY: str = os.getenv("FORTYGUARD_API_KEY", "")
    FORTYGUARD_BASE_URL: str = os.getenv("FORTYGUARD_BASE_URL", "https://api.fortyguard.com/v1")

    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    OPENAI_BASE_URL: str = os.getenv("OPENAI_BASE_URL", "https://openrouter.ai/api/v1")
    OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "nvidia/nemotron-3.5-lightning:free")

    W_HEAT_INDEX: float = float(os.getenv("W_HEAT_INDEX", "0.35"))
    W_WET_BULB: float = float(os.getenv("W_WET_BULB", "0.30"))
    W_AQI: float = float(os.getenv("W_AQI", "0.20"))
    W_EXCEEDANCE: float = float(os.getenv("W_EXCEEDANCE", "0.15"))

    THRESHOLD_LOW: float = float(os.getenv("THRESHOLD_LOW", "25"))
    THRESHOLD_MODERATE: float = float(os.getenv("THRESHOLD_MODERATE", "50"))
    THRESHOLD_HIGH: float = float(os.getenv("THRESHOLD_HIGH", "75"))

    POLL_MAX_ATTEMPTS: int = int(os.getenv("POLL_MAX_ATTEMPTS", "50"))
    POLL_INTERVAL_SECONDS: float = float(os.getenv("POLL_INTERVAL_SECONDS", "2"))

    DEFAULT_INPUT_TEMPERATURE: float = float(os.getenv("DEFAULT_INPUT_TEMPERATURE", "35.0"))

    CORS_ORIGINS: list[str] = _split_csv(os.getenv("CORS_ORIGINS", "http://localhost:3000"))

    @property
    def weights_sum(self) -> float:
        return self.W_HEAT_INDEX + self.W_WET_BULB + self.W_AQI + self.W_EXCEEDANCE


settings = Settings()