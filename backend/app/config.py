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
    yahoo_finance_api_key: str = ""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
