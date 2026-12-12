from pydantic_settings import BaseSettings, SettingsConfigDict, NoDecode
from pydantic import AnyHttpUrl, field_validator, SecretStr
from typing import Annotated
from pathlib import Path
from enum import Enum

BASE_DIR = Path(__file__).resolve().parent.parent.parent

class EnvironmentType(str, Enum):
    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"
    TESTING = "testing"

class Settings(BaseSettings):

    # ==========================================
    # 1. Project & Environment Configuration
    # ==========================================
    PROJECT_NAME: str = "Intelligent Personal Expense Tracker"
    VERSION: str = "0.0.1"
    ENVIRONMENT: EnvironmentType = EnvironmentType.DEVELOPMENT
    DEBUG: bool = False

    # CORS Origins (Decoded from a comma-separated string)
    # NoDecode stops pydantic-settings from forcing JSON parsing, so the validator below can split the comma list
    BACKEND_CORS_ORIGINS: Annotated[list[AnyHttpUrl], NoDecode] = []

    @field_validator("BACKEND_CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: str | list[str]) -> list[str] | str:
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",")]
        elif isinstance(v, (list, str)):
            return v
        return []

    # ==========================================
    # 2. Database & Checkpointer Configuration
    # ==========================================
    # Not used by the Flask app yet (it uses raw sqlite3 via DB_PATH below)
    DATABASE_URL: str = "sqlite+aiosqlite:///./sql_app.db"

    # ==========================================
    # 2b. Filesystem paths (override via env if needed)
    # ==========================================
    DB_PATH: Path = BASE_DIR / "data" / "app.db"
    UPLOAD_DIR: Path = BASE_DIR / "data" / "uploads"
    CATEGORIES_PATH: Path = BASE_DIR / "config" / "categories.json"
    
    # ==========================================
    # 3. LLM Provider API Keys & Settings
    # ==========================================
    # SecretStr masks keys in logs/exceptions to prevent accidental leakage
    OPENAI_API_KEY: SecretStr | None = None
    GOOGLE_API_KEY: SecretStr | None = None

    # Model used by the categoriser's LLM fallback
    OPENAI_MODEL: str = "gpt-4o-mini"

    DEFAULT_MODEL_NAME: str = "gpt-5-nano"
    GUARD_MODEL_NAME: str = "gpt-5-nano"
    MODEL_TEMPERATURE: float = 0.0

    # ==========================================
    # 4. Pydantic Settings Rules
    # ==========================================
    model_config = SettingsConfigDict(
        # Tells pydantic to load from a .env file if it exists
        env_file=BASE_DIR / ".env", 
        # Extra environments variables are ignored rather than raising errors
        extra="ignore",
        # Allows nested configuration parsing if needed
        case_sensitive=True
    )

    # ==========================================
    # 5. Flask session / Auth
    # ==========================================
    # Flask session signing key. Override in .env for anything beyond local dev.
    SECRET_KEY: SecretStr = SecretStr("dev-secret-change-in-prod")

    # Optional developer user, registered on startup if email and password are set
    DEV_USER_NAME: str | None = None
    DEV_USER_EMAIL: str | None = None
    DEV_USER_PASSWORD: SecretStr | None = None

    # JWT is not used by the Flask app yet
    JWT_SECRET_KEY: SecretStr | None = None
    JWT_ALGORITHM:str = 'HS256'
    JWT_EXPIRE_MINUTES:int = 30
    
    # DEV ONLY: shared password for the login stub
    DEV_LOGIN_PASSWORD: SecretStr | None = None

# Pydantic will read from the environment first, then fallback to .env, then defaults
settings = Settings()