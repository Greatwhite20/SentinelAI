from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://sentinel:sentinel@localhost:5432/sentinel"
    kafka_bootstrap: str = "localhost:9092"
    kafka_topic: str = "telemetry.metrics"
    model_config = SettingsConfigDict(env_file=".env")


settings = Settings()
