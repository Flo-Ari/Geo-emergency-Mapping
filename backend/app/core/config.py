from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, SecretStr
from sqlalchemy import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', extra='ignore')
    postgres_host: str = 'db'
    postgres_port: int = 5432
    postgres_user: str = 'geoinsight'
    postgres_db: str = 'geoinsight'
    postgres_password: SecretStr
    admin_api_token: SecretStr = Field(min_length=24)
    statement_timeout_ms: int = Field(default=5000, ge=1, le=30000)

    @property
    def database_url(self) -> URL:
        return URL.create('postgresql+psycopg', username=self.postgres_user,
                          password=self.postgres_password.get_secret_value(),
                          host=self.postgres_host, port=self.postgres_port,
                          database=self.postgres_db)


@lru_cache
def get_settings() -> Settings:
    return Settings()
