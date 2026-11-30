"""Entry point: loads the settings and starts the Discord bot.

See README.md and .env.example for the environment variables.
"""

import logging
import sys

import discord
from dotenv import load_dotenv
from google import genai

from bot.ai import GeminiChat
from bot.config import ConfigError, load_settings
from bot.db import Database
from bot.discord_bot import ChatBot, MessageHandler


def main() -> None:
    load_dotenv()
    try:
        settings = load_settings()
    except ConfigError as exc:
        sys.exit(f"Configuration error: {exc}")

    discord.utils.setup_logging(level=logging.getLevelNamesMapping().get(settings.log_level, logging.INFO))

    db = Database(settings.database_url)
    ai = GeminiChat(
        genai.Client(api_key=settings.gemini_api_key),
        model=settings.gemini_model,
        system_prompt=settings.system_prompt,
    )
    bot = ChatBot(MessageHandler(db, ai, settings))
    try:
        bot.run(settings.discord_token, log_handler=None)  # logging is already set up above
    except discord.LoginFailure:
        sys.exit("Discord rejected the token. Check DISCORD_API_KEY.")


if __name__ == "__main__":
    main()
