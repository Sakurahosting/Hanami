"""Settings, read from environment variables."""

from collections.abc import Mapping
from dataclasses import dataclass, field


class ConfigError(Exception):
    """A setting is missing or invalid."""


@dataclass(frozen=True)
class Config:
    discord_token: str = field(repr=False)
    webhook_secret: str = field(repr=False)
    owner_id: int
    dev_channel_id: int
    github_username: str
    github_org: str
    host: str
    port: int
    database_path: str

    @classmethod
    def from_env(cls, env: Mapping[str, str]) -> "Config":
        def text(name: str, default: str = "") -> str:
            value = env.get(name, "").strip() or default
            if not value:
                raise ConfigError(f"{name} is not set")
            return value

        def number(name: str, default: str = "") -> int:
            try:
                return int(text(name, default))
            except ValueError:
                raise ConfigError(f"{name} must be a number") from None

        return cls(
            discord_token=text("DISCORD_TOKEN"),
            webhook_secret=text("GITHUB_WEBHOOK_SECRET"),
            owner_id=number("OWNER_ID"),
            dev_channel_id=number("DEV_CHANNEL_ID"),
            github_username=text("GITHUB_USERNAME"),
            github_org=text("GITHUB_ORG"),
            host=text("HOST", "127.0.0.1"),
            port=number("PORT", "8080"),
            database_path=text("DATABASE_PATH", "data/hanami.db"),
        )
