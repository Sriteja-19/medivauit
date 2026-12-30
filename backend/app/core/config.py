from pathlib import Path
from typing import Literal, Self
from urllib.parse import urlsplit
from uuid import UUID

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

Environment = Literal["development", "test", "production"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).parents[2] / ".env", env_file_encoding="utf-8", frozen=True
    )
    db_password: SecretStr | None = Field(default=None, repr=False)
    test_db_password: SecretStr | None = Field(default=None, repr=False)
    operator_member: UUID | None = None
    operator_factor: UUID | None = None
    app_name: str = Field("MediVault AI", min_length=1)
    app_version: str = Field("0.1.0", min_length=1)
    app_env: Environment = "development"
    debug: bool = True
    api_v1_prefix: str = Field("/api/v1", pattern=r"^(/[a-zA-Z0-9_-]+)+$")
    backend_host: Literal["127.0.0.1", "localhost", "::1"] = "127.0.0.1"
    backend_port: int = Field(8000, ge=1, le=65535)
    frontend_origin: str = "http://localhost:3000"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    @field_validator("frontend_origin")
    @classmethod
    def validate_origin(cls, value: str) -> str:
        url = urlsplit(value)
        if (
            url.scheme not in ("http", "https")
            or not url.hostname
            or url.username is not None
            or "*" in value
            or url.port == 0
            or value != f"{url.scheme}://{url.netloc}"
            or any(c.isspace() for c in value)
        ):
            raise ValueError("Expected one explicit HTTP(S) origin")
        return value

    @model_validator(mode="after")
    def validate_debug(self) -> Self:
        if self.app_env == "production" and self.debug:
            raise ValueError("Set DEBUG=false in production")
        return self
