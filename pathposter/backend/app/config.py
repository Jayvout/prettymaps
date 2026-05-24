from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

# pathposter/ (monorepo root), regardless of cwd (e.g. /app/backend in Docker)
_PATHPOSTER_ROOT = Path(__file__).resolve().parents[2]
_ENV_FILE = _PATHPOSTER_ROOT / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_ENV_FILE if _ENV_FILE.is_file() else None,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql://pathposter:pathposter@localhost:5432/pathposter"
    redis_url: str = "redis://localhost:6379/0"
    storage_path: str = "./storage"
    prettymaps_path: str = "../prettymaps"

    strava_client_id: str = ""
    strava_client_secret: str = ""
    # Must match Strava app settings; use :3000 so session cookie is set on the Next.js origin
    strava_redirect_uri: str = "http://localhost:3000/api/auth/strava/callback"

    frontend_url: str = "http://localhost:3000"
    api_public_url: str = "http://localhost:8000"
    session_secret: str = "dev-secret-change-me"

    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""

    @property
    def storage_dir(self) -> Path:
        p = Path(self.storage_path)
        p.mkdir(parents=True, exist_ok=True)
        (p / "renders").mkdir(exist_ok=True)
        return p


settings = Settings()
