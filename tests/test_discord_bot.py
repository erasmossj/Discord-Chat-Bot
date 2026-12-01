from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock

import discord
import pytest

from bot.ai import Reply, Turn
from bot.config import Settings
from bot.db import STATUS_ERROR, STATUS_OK
from bot.discord_bot import MessageHandler, should_reply, split_message, strip_bot_mention

BOT = SimpleNamespace(id=999)


@asynccontextmanager
async def no_typing():
    yield


def make_message(content="hi", mentions=(), reference=None, author_bot=False, guild_id=5):
    channel = SimpleNamespace(id=10, typing=no_typing, send=AsyncMock(), fetch_message=AsyncMock())
    return SimpleNamespace(
        id=123,
        content=content,
        author=SimpleNamespace(id=1, bot=author_bot, display_name="Ana"),
        mentions=list(mentions),
        reference=reference,
        channel=channel,
        guild=SimpleNamespace(id=guild_id, name="Study group") if guild_id else None,
        reply=AsyncMock(),
    )


def reply_reference(resolved=None, type=discord.MessageReferenceType.default):
    return SimpleNamespace(message_id=50, resolved=resolved, type=type)


def http_error(cls):
    return cls(SimpleNamespace(status=404, reason="Not Found"), "gone")


# split_message / strip_bot_mention


def test_split_message_short_text_is_untouched():
    assert split_message("hello") == ["hello"]


def test_split_message_prefers_line_breaks():
    text = "a" * 15 + "\n" + "b" * 10
    assert split_message(text, limit=20) == ["a" * 15, "b" * 10]


def test_split_message_falls_back_to_spaces_then_hard_cut():
    assert split_message("aaaa bbbb", limit=6) == ["aaaa", "bbbb"]
    assert split_message("x" * 25, limit=10) == ["x" * 10, "x" * 10, "x" * 5]


def test_split_message_chunks_respect_limit():
    text = ("word " * 900).strip()
    chunks = split_message(text)
    assert all(len(chunk) <= 2000 for chunk in chunks)
    assert " ".join(chunks) == text


def test_strip_bot_mention():
    assert strip_bot_mention("<@999> hello <@!999>", 999) == "hello"
    assert strip_bot_mention("<@123> hello", 999) == "<@123> hello"


# should_reply


async def test_replies_when_mentioned():
    assert await should_reply(make_message(mentions=[SimpleNamespace(id=999)]), BOT)


async def test_ignores_bots_and_unrelated_messages():
    assert not await should_reply(make_message(mentions=[SimpleNamespace(id=999)], author_bot=True), BOT)
    assert not await should_reply(make_message(), BOT)


async def test_replies_to_reply_of_bot_message():
    original = SimpleNamespace(author=SimpleNamespace(id=999))
    assert await should_reply(make_message(reference=reply_reference(original)), BOT)


async def test_ignores_reply_to_someone_else():
    original = SimpleNamespace(author=SimpleNamespace(id=2))
    assert not await should_reply(make_message(reference=reply_reference(original)), BOT)


async def test_fetches_unresolved_reference():
    message = make_message(reference=reply_reference())
    message.channel.fetch_message.return_value = SimpleNamespace(author=SimpleNamespace(id=999))
    assert await should_reply(message, BOT)
    message.channel.fetch_message.assert_awaited_once_with(50)


async def test_ignores_deleted_or_inaccessible_reference():
    message = make_message(reference=reply_reference())
    message.channel.fetch_message.side_effect = http_error(discord.NotFound)
    assert not await should_reply(message, BOT)

    deleted = discord.DeletedReferencedMessage(SimpleNamespace(message_id=50, channel_id=10, guild_id=5))
    assert not await should_reply(make_message(reference=reply_reference(deleted)), BOT)


async def test_ignores_forwarded_bot_message():
    original = SimpleNamespace(author=SimpleNamespace(id=999))
    reference = reply_reference(original, type=discord.MessageReferenceType.forward)
    assert not await should_reply(make_message(reference=reference), BOT)


# MessageHandler


@pytest.fixture
def handler():
    settings = Settings(
        discord_token="t",
        database_url="sqlite://",
        gemini_api_key="k",
        gemini_model="gemini-test",
        history_limit=3,
        error_reply="oops",
    )
    db = SimpleNamespace(recent_history=AsyncMock(return_value=[Turn("a", "b")]), save_interaction=AsyncMock())
    ai = SimpleNamespace(model="gemini-test", reply=AsyncMock())
    return MessageHandler(db, ai, settings)


def saved(handler):
    interaction, username, _guild_name = handler.db.save_interaction.await_args.args
    return interaction, username


async def test_handle_replies_and_saves_interaction(handler):
    handler.ai.reply.return_value = Reply("x" * 2500, latency_ms=40, prompt_tokens=10, output_tokens=20)
    message = make_message(content="<@999> hello")

    await handler.handle(message, BOT)

    handler.db.recent_history.assert_awaited_once_with(1, 10, 3)
    handler.ai.reply.assert_awaited_once_with([Turn("a", "b")], "Ana", "hello")
    message.reply.assert_awaited_once_with("x" * 2000)
    message.channel.send.assert_awaited_once_with("x" * 500)

    interaction, username = saved(handler)
    assert username == "Ana"
    assert handler.db.save_interaction.await_args.args[2] == "Study group"
    assert (interaction.id, interaction.user_id, interaction.guild_id, interaction.channel_id) == (123, 1, 5, 10)
    assert interaction.user_message == "hello"
    assert interaction.bot_reply == "x" * 2500
    assert interaction.status == STATUS_OK
    assert (interaction.latency_ms, interaction.prompt_tokens, interaction.output_tokens) == (40, 10, 20)
    assert interaction.model == "gemini-test"


async def test_handle_records_dm_without_guild(handler):
    handler.ai.reply.return_value = Reply("ok", 1, None, None)
    await handler.handle(make_message(guild_id=None), BOT)
    assert saved(handler)[0].guild_id is None
    assert handler.db.save_interaction.await_args.args[2] is None


async def test_handle_ai_error_sends_fallback_and_saves_error(handler):
    handler.ai.reply.side_effect = RuntimeError("quota exceeded")
    message = make_message()

    await handler.handle(message, BOT)

    message.reply.assert_awaited_once_with("oops")
    interaction, _ = saved(handler)
    assert interaction.status == STATUS_ERROR
    assert interaction.error == "RuntimeError: quota exceeded"
    assert interaction.bot_reply is None


async def test_handle_without_history_when_database_fails(handler):
    handler.db.recent_history.side_effect = OSError("db down")
    handler.ai.reply.return_value = Reply("ok", 1, None, None)

    await handler.handle(make_message(), BOT)

    assert handler.ai.reply.await_args.args[0] == []


async def test_handle_send_failure_is_saved_as_error(handler):
    handler.ai.reply.return_value = Reply("ok", 1, None, None)
    message = make_message()
    message.reply.side_effect = http_error(discord.Forbidden)

    await handler.handle(message, BOT)

    interaction, _ = saved(handler)
    assert interaction.status == STATUS_ERROR
    assert interaction.bot_reply == "ok"


async def test_handle_survives_save_failure(handler):
    handler.ai.reply.return_value = Reply("ok", 1, None, None)
    handler.db.save_interaction.side_effect = OSError("db down")
    await handler.handle(make_message(), BOT)  # must not raise
