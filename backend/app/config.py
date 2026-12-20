from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://sentinel:sentinel@localhost:5432/sentinel"
    model_config = SettingsConfigDict(env_file=".env")


settings = Settings()
