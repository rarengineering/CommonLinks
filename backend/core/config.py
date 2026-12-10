from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings, read from environment variables and `.env`."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    data_dir: Path = Path("./data")
    jwt_secret: SecretStr = Field(min_length=32)
    jwt_expire_minutes: int = Field(default=480, gt=0)
    cookie_secure: bool = True
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    bcrypt_rounds: int = Field(default=12, ge=4, le=16)
    api_docs: bool = True

    @property
    def database_file(self) -> Path:
        return self.data_dir / "commonlinks.db"

    @property
    def links_file(self) -> Path:
        return self.data_dir / "links.json"

    @property
    def logos_dir(self) -> Path:
        return self.data_dir / "logos"
