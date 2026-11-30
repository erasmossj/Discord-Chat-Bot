from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from bot.ai import EMPTY_MESSAGE_PLACEHOLDER, EmptyReplyError, GeminiChat, Turn, build_contents


def fake_client(response):
    generate = AsyncMock(return_value=response)
    client = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate)))
    return client, generate


def test_build_contents_alternates_roles_and_ends_with_message():
    contents = build_contents([Turn("hi", "hello"), Turn("how are you?", "fine")], "bye")

    assert [c.role for c in contents] == ["user", "model", "user", "model", "user"]
    assert [c.parts[0].text for c in contents] == ["hi", "hello", "how are you?", "fine", "bye"]


def test_build_contents_with_empty_message():
    assert build_contents([], "")[0].parts[0].text == EMPTY_MESSAGE_PLACEHOLDER


async def test_reply_returns_text_and_usage():
    usage = SimpleNamespace(prompt_token_count=12, candidates_token_count=5, thoughts_token_count=3)
    client, generate = fake_client(SimpleNamespace(text="Hello!", usage_metadata=usage))
    chat = GeminiChat(client, model="gemini-test", system_prompt="Be nice.")

    reply = await chat.reply([Turn("a", "b")], "Ana", "hi")

    assert reply.text == "Hello!"
    assert (reply.prompt_tokens, reply.output_tokens) == (12, 8)
    assert reply.latency_ms >= 0
    kwargs = generate.await_args.kwargs
    assert kwargs["model"] == "gemini-test"
    assert len(kwargs["contents"]) == 3
    assert kwargs["config"].system_instruction.startswith("Be nice.")
    assert '"Ana"' in kwargs["config"].system_instruction


async def test_reply_without_usage_metadata():
    client, _ = fake_client(SimpleNamespace(text="ok", usage_metadata=None))
    reply = await GeminiChat(client, "m", "p").reply([], "Ana", "hi")
    assert (reply.prompt_tokens, reply.output_tokens) == (None, None)


async def test_empty_reply_raises():
    client, _ = fake_client(SimpleNamespace(text=None, usage_metadata=None))
    with pytest.raises(EmptyReplyError):
        await GeminiChat(client, "m", "p").reply([], "Ana", "hi")
