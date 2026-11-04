from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central app configuration, loaded from environment variables / .env.

    Keeping this as one typed object (rather than scattering os.getenv calls)
    means the whole app has one place that defines what config it needs -
    handy when writing the System Specification (Report 5.1) later.
    """

    database_url: str = "sqlite:///./basira_dev.db"
    secret_key: str = "dev-secret-change-me"
    access_token_expire_minutes: int = 60
    algorithm: str = "HS256"

    alpha_vantage_api_key: str = ""
    sahmk_api_key: str = ""  # Saudi (Tadawul) market data - see services/sahmk_client.py
    yahoo_finance_api_key: str = ""
    # Claude (Anthropic) - powers the AI company brief and Arabic news scoring.
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-5-5"
    # SEC EDGAR asks every client to identify itself with a contact email.
    sec_user_agent: str = "Basira graduation project basira.contact@example.com"

    # Comma-separated list in .env, e.g. FRONTEND_ORIGINS=http://localhost:5173,https://basira.example.com
    frontend_origins_raw: str = Field(default="http://localhost:5173", alias="FRONTEND_ORIGINS")

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def frontend_origins(self) -> list[str]:
        return [origin.strip() for origin in self.frontend_origins_raw.split(",") if origin.strip()]


settings = Settings()
