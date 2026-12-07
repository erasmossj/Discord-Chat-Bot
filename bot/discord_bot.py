"""Discord client: decides when to answer, asks Gemini and stores the interaction."""

import logging
import re

import discord

from .ai import GeminiChat, Turn
from .config import Settings
from .db import STATUS_ERROR, STATUS_OK, Database, Interaction

log = logging.getLogger(__name__)

DISCORD_MESSAGE_LIMIT = 2000


def split_message(text: str, limit: int = DISCORD_MESSAGE_LIMIT) -> list[str]:
    """Split text into chunks Discord accepts, preferring line breaks, then spaces."""
    chunks: list[str] = []
    while len(text) > limit:
        cut = text.rfind("\n", 0, limit + 1)
        if cut <= 0:
            cut = text.rfind(" ", 0, limit + 1)
        if cut <= 0:
            chunks.append(text[:limit])
            text = text[limit:]
            continue
        chunks.append(text[:cut])
        text = text[cut + 1 :]  # drop the separator itself
    if text:
        chunks.append(text)
    return [chunk for chunk in chunks if chunk.strip()]


def strip_bot_mention(content: str, bot_id: int) -> str:
    return re.sub(rf"<@!?{bot_id}>", "", content).strip()


async def should_reply(message: discord.Message, bot_user: discord.abc.User) -> bool:
    """True when the bot is mentioned or the message replies to one of the bot's messages."""
    if message.author.bot:
        return False
    if any(user.id == bot_user.id for user in message.mentions):
        return True

    ref = message.reference
    if ref is None or ref.message_id is None or ref.type is not discord.MessageReferenceType.default:
        return False
    original = ref.resolved
    if original is None:
        try:
            original = await message.channel.fetch_message(ref.message_id)
        except discord.HTTPException:  # deleted or no access
            return False
    if isinstance(original, discord.DeletedReferencedMessage):
        return False
    return original.author.id == bot_user.id


class MessageHandler:
    def __init__(self, db: Database, ai: GeminiChat, settings: Settings) -> None:
        self.db = db
        self.ai = ai
        self.settings = settings

    async def handle(self, message: discord.Message, bot_user: discord.abc.User) -> None:
        author = message.author
        content = strip_bot_mention(message.content, bot_user.id)
        history = await self._history(author.id, message.channel.id)
        interaction = Interaction(
            id=message.id,
            user_id=author.id,
            guild_id=message.guild.id if message.guild else None,
            channel_id=message.channel.id,
            user_message=content,
            status=STATUS_OK,
            model=self.ai.model,
        )

        creator_id = self.settings.creator_id
        is_creator = None if creator_id is None else author.id == creator_id
        try:
            async with message.channel.typing():
                reply = await self.ai.reply(history, author.display_name, content, is_creator=is_creator)
        except Exception as exc:
            log.exception("Failed to generate a reply to message %s", message.id)
            interaction.status = STATUS_ERROR
            interaction.error = f"{type(exc).__name__}: {exc}"
            await self._send(message, [self.settings.error_reply])
        else:
            interaction.bot_reply = reply.text
            interaction.latency_ms = reply.latency_ms
            interaction.prompt_tokens = reply.prompt_tokens
            interaction.output_tokens = reply.output_tokens
            if not await self._send(message, split_message(reply.text)):
                interaction.status = STATUS_ERROR
                interaction.error = "Reply generated but could not be sent to Discord."

        try:
            guild_name = message.guild.name if message.guild else None
            await self.db.save_interaction(interaction, author.display_name, guild_name)
        except Exception:
            log.exception("Failed to save interaction %s", message.id)

    async def _history(self, user_id: int, channel_id: int) -> list[Turn]:
        # Answering without context beats not answering when the database is unavailable.
        try:
            return await self.db.recent_history(user_id, channel_id, self.settings.history_limit)
        except Exception:
            log.exception("Failed to load history; replying without context")
            return []

    async def _send(self, message: discord.Message, chunks: list[str]) -> bool:
        try:
            first, *rest = chunks
            await message.reply(first)
            for chunk in rest:
                await message.channel.send(chunk)
        except (discord.HTTPException, ValueError):
            log.exception("Failed to send reply to message %s", message.id)
            return False
        return True


async def announce_startup(client: discord.Client, channel_id: int, message: str) -> None:
    """Post the "back online" message. Failures are logged, never raised: the bot keeps running."""
    try:
        channel = client.get_channel(channel_id) or await client.fetch_channel(channel_id)
        if not hasattr(channel, "send"):  # e.g. a category or forum
            log.warning("Channel %s does not accept messages; skipping the startup message", channel_id)
            return
        await channel.send(message)
    except (discord.HTTPException, discord.InvalidData):
        log.warning("Could not send the startup message to channel %s", channel_id, exc_info=True)
    else:
        log.info("Startup message sent to channel %s", channel_id)


class ChatBot(discord.Client):
    def __init__(self, handler: MessageHandler) -> None:
        intents = discord.Intents.default()
        intents.message_content = True
        super().__init__(
            intents=intents,
            # Never let model output ping @everyone, roles or users; only the replied-to author.
            allowed_mentions=discord.AllowedMentions(
                everyone=False, users=False, roles=False, replied_user=True
            ),
        )
        self.handler = handler
        self._announced = False

    async def setup_hook(self) -> None:
        await self.handler.db.create_tables()

    async def on_ready(self) -> None:
        log.info("Online as %s (id %s)", self.user, self.user.id)
        # on_ready fires again after reconnects; announce only once per process start.
        channel_id = self.handler.settings.startup_channel_id
        if channel_id is not None and not self._announced:
            self._announced = True
            await announce_startup(self, channel_id, self.handler.settings.startup_message)

    async def on_message(self, message: discord.Message) -> None:
        if await should_reply(message, self.user):
            await self.handler.handle(message, self.user)

    async def close(self) -> None:
        await super().close()
        await self.handler.db.close()
        await self.handler.ai.close()
