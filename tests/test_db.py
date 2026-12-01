import os

import pytest
from sqlalchemy import select, text

from bot.ai import Turn
from bot.db import STATUS_ERROR, Base, Database, DiscordGuild, DiscordUser, Interaction, normalize_database_url


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("postgresql://u:p@host:5432/db", "postgresql+asyncpg://u:p@host:5432/db"),
        ("postgres://u:p@host/db", "postgresql+asyncpg://u:p@host/db"),
        ("sqlite:///bot.db", "sqlite+aiosqlite:///bot.db"),
        ("postgresql+asyncpg://host/db", "postgresql+asyncpg://host/db"),
        ("mysql+aiomysql://host/db", "mysql+aiomysql://host/db"),
        (
            "postgresql://postgres.ref:p%40ss@pooler.supabase.com:5432/postgres?sslmode=require",
            "postgresql+asyncpg://postgres.ref:p%40ss@pooler.supabase.com:5432/postgres?ssl=require",
        ),
    ],
)
def test_normalize_database_url(url, expected):
    assert normalize_database_url(url) == expected


# Set TEST_DATABASE_URL (e.g. a throwaway Postgres) to also run these tests against it.
# Its tables are dropped after each test.
BACKENDS = ["sqlite"] + (["external"] if os.getenv("TEST_DATABASE_URL") else [])


@pytest.fixture(params=BACKENDS)
async def db(request, tmp_path):
    if request.param == "sqlite":
        url = f"sqlite:///{tmp_path / 'test.db'}"
    else:
        url = os.environ["TEST_DATABASE_URL"]
    database = Database(url)
    await database.create_tables()
    yield database
    async with database.engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await database.close()


def interaction(id, user_id=1, channel_id=10, **fields):
    defaults = {"user_message": f"msg {id}", "bot_reply": f"reply {id}", "model": "m"}
    return Interaction(id=id, user_id=user_id, channel_id=channel_id, **{**defaults, **fields})


async def test_save_creates_and_updates_user(db):
    await db.save_interaction(interaction(100), "old name")
    await db.save_interaction(interaction(101), "new name")

    async with db._sessions() as session:
        users = (await session.execute(select(DiscordUser))).scalars().all()
    assert len(users) == 1
    assert users[0].username == "new name"
    assert users[0].last_seen_at >= users[0].created_at


async def test_save_creates_and_renames_guild(db):
    await db.save_interaction(interaction(100, guild_id=7), "user", "Old server name")
    await db.save_interaction(interaction(101, guild_id=7), "user", "New server name")
    await db.save_interaction(interaction(102), "user", None)  # DM: no guild

    async with db._sessions() as session:
        guilds = (await session.execute(select(DiscordGuild))).scalars().all()
    assert [(g.id, g.name) for g in guilds] == [(7, "New server name")]


async def test_recent_history_is_scoped_limited_and_chronological(db):
    for message_id in (100, 101, 102, 103):
        await db.save_interaction(interaction(message_id), "user")
    await db.save_interaction(interaction(104, status=STATUS_ERROR, bot_reply=None), "user")
    await db.save_interaction(interaction(105, user_id=2), "other user")
    await db.save_interaction(interaction(106, channel_id=20), "user")

    history = await db.recent_history(user_id=1, channel_id=10, limit=3)

    assert history == [Turn("msg 101", "reply 101"), Turn("msg 102", "reply 102"), Turn("msg 103", "reply 103")]


async def test_postgres_tables_have_row_level_security(db):
    if db.engine.dialect.name != "postgresql":
        pytest.skip("PostgreSQL only")
    async with db.engine.connect() as conn:
        rows = await conn.execute(
            text("SELECT relname, relrowsecurity FROM pg_class WHERE relname IN ('discord_users', 'discord_guilds', 'interactions')")
        )
        assert dict(rows.all()) == {"discord_users": True, "discord_guilds": True, "interactions": True}


async def test_recent_history_with_zero_limit(db):
    await db.save_interaction(interaction(100), "user")
    assert await db.recent_history(user_id=1, channel_id=10, limit=0) == []
