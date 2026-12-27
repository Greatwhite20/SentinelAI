from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://sentinel:sentinel@localhost:5432/sentinel"
    kafka_bootstrap: str = "localhost:9092"
    kafka_topic: str = "telemetry.metrics"
    kafka_dlq_topic: str = "telemetry.metrics.dlq"
    redis_url: str = "redis://localhost:6379/0"

    ingest_api_keys: str = ""        # comma-separated; set in .env
    ingest_rate_limit: int = 120     # requests per minute, per API key
    read_rate_limit: int = 300       # requests per minute, per client IP
    log_level: str = "INFO"

    model_config = SettingsConfigDict(env_file=".env")

    @property
    def api_key_list(self) -> list[str]:
        return [k.strip() for k in self.ingest_api_keys.split(",") if k.strip()]


settings = Settings()
