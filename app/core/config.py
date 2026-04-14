from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    riot_api_key: str
    riot_platform: str = "br1"
    riot_region: str = "americas"
    riot_timeout: int = 20
    data_dragon_version: str = "latest"
    app_env: str = "development"
    log_level: str = "INFO"
    database_url: str
    redis_url: str = "redis://localhost:6379/0"
    cache_ttl_seconds: int = 900
    default_match_count: int = 20
    leaguepedia_base_url: str = "https://lol.fandom.com"
    leaguepedia_timeout: int = 20
    deeplol_base_url: str = "https://www.deeplol.gg"
    deeplol_timeout: int = 20
    deeplol_enabled: bool = True
    deeplol_preferred_region: str = "KR"
    http_max_retries: int = 3
    http_retry_base_delay_ms: int = 500
    request_log_body: bool = False

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
