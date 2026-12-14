"""Settings loaded from environment variables (and the .env file, via app.py)."""

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

DEFAULT_SYSTEM_PROMPT = (
    "You are a friendly assistant chatting in a Discord server. "
    "Keep your answers short and conversational."
)
DEFAULT_ERROR_REPLY = "Sorry, I couldn't generate a reply right now. Please try again in a moment."
DEFAULT_STARTUP_MESSAGE = "I'm back online!"


class ConfigError(ValueError):
    """Raised when a required setting is missing or invalid."""


@dataclass(frozen=True)
class Settings:
    discord_token: str
    database_url: str
    gemini_api_key: str
    gemini_model: str
    system_prompt: str = DEFAULT_SYSTEM_PROMPT
    history_limit: int = 5
    error_reply: str = DEFAULT_ERROR_REPLY
    log_level: str = "INFO"
    creator_id: int | None = None
    startup_channel_id: int | None = None
    startup_message: str = DEFAULT_STARTUP_MESSAGE


def _required(env: Mapping[str, str], name: str) -> str:
    value = env.get(name, "").strip()
    if not value:
        raise ConfigError(f"{name} is not set. Check your environment variables or .env file.")
    return value


def _system_prompt(env: Mapping[str, str]) -> str:
    # A file is easier to edit than a multi-line env var, so it wins when both are set.
    path = env.get("SYSTEM_PROMPT_FILE", "").strip()
    if path:
        try:
            return Path(path).read_text(encoding="utf-8").strip()
        except OSError as exc:
            raise ConfigError(f"Could not read SYSTEM_PROMPT_FILE ({path}): {exc}") from exc
    return env.get("SYSTEM_PROMPT", "").strip() or DEFAULT_SYSTEM_PROMPT


def _history_limit(env: Mapping[str, str]) -> int:
    raw = env.get("HISTORY_LIMIT", "").strip() or "5"
    try:
        limit = int(raw)
    except ValueError:
        raise ConfigError(f"HISTORY_LIMIT must be an integer, got {raw!r}.") from None
    if limit < 0:
        raise ConfigError("HISTORY_LIMIT cannot be negative.")
    return limit


def _discord_id(env: Mapping[str, str], name: str) -> int | None:
    raw = env.get(name, "").strip()
    if not raw:
        return None
    if not raw.isdigit():
        raise ConfigError(f"{name} must be a Discord ID (digits only), got {raw!r}.")
    return int(raw)


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    env = os.environ if env is None else env
    return Settings(
        discord_token=_required(env, "DISCORD_API_KEY"),
        database_url=_required(env, "DATABASE_URL"),
        gemini_api_key=_required(env, "GEMINI_API_KEY"),
        gemini_model=_required(env, "GEMINI_MODEL"),
        system_prompt=_system_prompt(env),
        history_limit=_history_limit(env),
        error_reply=env.get("ERROR_REPLY", "").strip() or DEFAULT_ERROR_REPLY,
        log_level=env.get("LOG_LEVEL", "").strip().upper() or "INFO",
        creator_id=_discord_id(env, "CREATOR_ID"),
        startup_channel_id=_discord_id(env, "STARTUP_CHANNEL_ID"),
        startup_message=env.get("STARTUP_MESSAGE", "").strip() or DEFAULT_STARTUP_MESSAGE,
    )
