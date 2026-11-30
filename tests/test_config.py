import pytest

from bot.config import DEFAULT_SYSTEM_PROMPT, ConfigError, load_settings

REQUIRED = {
    "DISCORD_API_KEY": "token",
    "DATABASE_URL": "sqlite:///bot.db",
    "GEMINI_API_KEY": "key",
    "GEMINI_MODEL": "gemini-model",
}


def test_defaults():
    settings = load_settings(REQUIRED)
    assert settings.system_prompt == DEFAULT_SYSTEM_PROMPT
    assert settings.history_limit == 5
    assert settings.log_level == "INFO"


@pytest.mark.parametrize("name", sorted(REQUIRED))
def test_missing_required_setting(name):
    env = {**REQUIRED, name: "  "}
    with pytest.raises(ConfigError, match=name):
        load_settings(env)


def test_system_prompt_file_wins_over_env(tmp_path):
    prompt = tmp_path / "prompt.txt"
    prompt.write_text("From file\n", encoding="utf-8")
    settings = load_settings({**REQUIRED, "SYSTEM_PROMPT": "From env", "SYSTEM_PROMPT_FILE": str(prompt)})
    assert settings.system_prompt == "From file"


def test_missing_system_prompt_file(tmp_path):
    with pytest.raises(ConfigError, match="SYSTEM_PROMPT_FILE"):
        load_settings({**REQUIRED, "SYSTEM_PROMPT_FILE": str(tmp_path / "missing.txt")})


@pytest.mark.parametrize("value", ["abc", "-1"])
def test_invalid_history_limit(value):
    with pytest.raises(ConfigError, match="HISTORY_LIMIT"):
        load_settings({**REQUIRED, "HISTORY_LIMIT": value})
