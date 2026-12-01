"""Database models and queries (SQLAlchemy 2.0, async).

Works with SQLite (aiosqlite) and PostgreSQL (asyncpg), including Supabase.
"""

from datetime import UTC, datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, Integer, String, Text, select, text
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from .ai import Turn

STATUS_OK = "ok"
STATUS_ERROR = "error"

_ASYNC_DRIVERS = {
    "postgres": "postgresql+asyncpg",
    "postgresql": "postgresql+asyncpg",
    "sqlite": "sqlite+aiosqlite",
}


def _now() -> datetime:
    return datetime.now(UTC)


def normalize_database_url(url: str) -> str:
    """Make a plain URL usable by the async engine.

    Adds the async driver (postgresql:// -> postgresql+asyncpg://) unless one is
    already named, and renames libpq's ``sslmode`` (found in Supabase/Heroku URLs)
    to ``ssl``, which is what asyncpg accepts.
    """
    scheme, sep, rest = url.partition("://")
    if sep and "+" not in scheme:
        url = f"{_ASYNC_DRIVERS.get(scheme, scheme)}://{rest}"

    parsed = make_url(url)
    if parsed.drivername != "postgresql+asyncpg" or "sslmode" not in parsed.query:
        return url
    query = dict(parsed.query)
    query["ssl"] = query.pop("sslmode")
    return parsed.set(query=query).render_as_string(hide_password=False)


class Base(DeclarativeBase):
    pass


class DiscordUser(Base):
    __tablename__ = "discord_users"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    username: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class DiscordGuild(Base):
    """A server the bot has answered in, so metrics can show its name instead of the id."""

    __tablename__ = "discord_guilds"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    name: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class Interaction(Base):
    """One message sent to the bot and its reply.

    Rows are never deleted: the latest ones are the model's context and all of
    them feed usage metrics.
    """

    __tablename__ = "interactions"
    __table_args__ = (Index("ix_interactions_user_channel", "user_id", "channel_id"),)

    # Discord message id. Snowflakes grow with time, so ordering by id is chronological.
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("discord_users.id"))
    guild_id: Mapped[int | None] = mapped_column(BigInteger, index=True)  # None in DMs
    channel_id: Mapped[int] = mapped_column(BigInteger)
    user_message: Mapped[str] = mapped_column(Text)
    bot_reply: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default=STATUS_OK)
    error: Mapped[str | None] = mapped_column(Text)
    model: Mapped[str] = mapped_column(String(64))
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    prompt_tokens: Mapped[int | None] = mapped_column(Integer)
    output_tokens: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, index=True)


class Database:
    def __init__(self, url: str) -> None:
        # pre_ping replaces connections the server (or Supabase's pooler) closed while the bot was idle.
        self.engine = create_async_engine(normalize_database_url(url), pool_pre_ping=True)
        self._sessions = async_sessionmaker(self.engine, expire_on_commit=False)

    async def create_tables(self) -> None:
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            if conn.dialect.name == "postgresql":
                # Supabase exposes the public schema through its REST API. RLS with no
                # policies blocks that access; the bot owns the tables, so it is unaffected.
                for table in Base.metadata.sorted_tables:
                    await conn.execute(text(f'ALTER TABLE "{table.name}" ENABLE ROW LEVEL SECURITY'))

    async def close(self) -> None:
        await self.engine.dispose()

    async def recent_history(self, user_id: int, channel_id: int, limit: int) -> list[Turn]:
        """The user's latest successful interactions in the channel, oldest first."""
        if limit <= 0:
            return []
        query = (
            select(Interaction.user_message, Interaction.bot_reply)
            .where(
                Interaction.user_id == user_id,
                Interaction.channel_id == channel_id,
                Interaction.status == STATUS_OK,
            )
            .order_by(Interaction.id.desc())
            .limit(limit)
        )
        async with self._sessions() as session:
            rows = (await session.execute(query)).all()
        return [Turn(user_message=msg, bot_reply=reply) for msg, reply in reversed(rows)]

    async def save_interaction(
        self, interaction: Interaction, username: str, guild_name: str | None = None
    ) -> None:
        """Store the interaction, creating or refreshing its user (and server, when given)."""
        now = _now()
        async with self._sessions.begin() as session:
            await self._upsert(
                session, DiscordUser, {"id": interaction.user_id, "username": username, "last_seen_at": now}
            )
            if interaction.guild_id is not None and guild_name is not None:
                await self._upsert(
                    session, DiscordGuild, {"id": interaction.guild_id, "name": guild_name, "last_seen_at": now}
                )
            session.add(interaction)

    async def _upsert(self, session: AsyncSession, model: type[Base], values: dict) -> None:
        """Insert the row, or update every given column but the id if it already exists."""
        updates = {key: value for key, value in values.items() if key != "id"}
        dialect = self.engine.dialect.name
        if dialect in ("postgresql", "sqlite"):
            insert = postgresql.insert if dialect == "postgresql" else sqlite.insert
            stmt = insert(model).values(**values)
            stmt = stmt.on_conflict_do_update(
                index_elements=[model.id], set_={key: stmt.excluded[key] for key in updates}
            )
            await session.execute(stmt)
            return

        row = await session.get(model, values["id"])
        if row is None:
            session.add(model(**values))
        else:
            for key, value in updates.items():
                setattr(row, key, value)
