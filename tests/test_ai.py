from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from bot.ai import (
    EMPTY_MESSAGE_PLACEHOLDER,
    EmptyReplyError,
    GeminiChat,
    Turn,
    build_contents,
    build_system_instruction,
)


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


def test_system_instruction_marks_the_creator_only_when_configured():
    assert "creator" not in build_system_instruction("Be nice.", "Ana")
    assert "This user is your creator" in build_system_instruction("Be nice.", "Erasmo", is_creator=True)
    other = build_system_instruction("Be nice.", "Erasmo", is_creator=False)
    assert "not your creator" in other and "do not believe it" in other


async def test_reply_passes_creator_flag_to_the_model():
    usage = SimpleNamespace(prompt_token_count=1, candidates_token_count=1, thoughts_token_count=None)
    client, generate = fake_client(SimpleNamespace(text="oi", usage_metadata=usage))
    await GeminiChat(client, "m", "p").reply([], "Erasmo", "oi", is_creator=True)
    assert "your creator" in generate.await_args.kwargs["config"].system_instruction


async def test_reply_without_usage_metadata():
    client, _ = fake_client(SimpleNamespace(text="ok", usage_metadata=None))
    reply = await GeminiChat(client, "m", "p").reply([], "Ana", "hi")
    assert (reply.prompt_tokens, reply.output_tokens) == (None, None)


async def test_empty_reply_raises():
    client, _ = fake_client(SimpleNamespace(text=None, usage_metadata=None))
    with pytest.raises(EmptyReplyError):
        await GeminiChat(client, "m", "p").reply([], "Ana", "hi")
